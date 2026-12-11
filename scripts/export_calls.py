"""Export finished Retell voice calls (audio + transcript + call log) for submission.

    python scripts/export_calls.py            # every ended call of the voice agent not yet exported
    python scripts/export_calls.py call_abc   # only these call ids

Writes, per call, recordings/NN_<date>_<language>_<outcome>/:
    recording.<ext>   audio from Retell's recording_url
    transcript.txt    readable transcript with call details and post-call analysis
    call_log.json     full Retell call object (dynamic variables, timings, tool calls, analysis)
and refreshes recordings/INDEX.md (fill its Scenario column, then upload the whole
recordings/ folder to Google Drive and share it as "Anyone with the link can view").
"""
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retell_sync as rs  # noqa: E402

OUT = rs.ROOT / "recordings"


# Session credentials and network details: never publish these in shared call logs.
PRIVATE_KEYS = {"access_token", "ice_servers", "gateway_ip", "opt_in_signed_url", "_vars"}


def list_calls(env: dict) -> list[dict]:
    calls, key = [], None
    while True:
        body = {"filter_criteria": {"agent": [{"agent_id": env["RETELL_AGENT_ID"]}]},
                "limit": 200, "sort_order": "ascending"}
        if key:
            body["pagination_key"] = key
        page = rs.call(env, "POST", "/v3/list-calls", body)
        calls += page.get("items", [])
        if not page.get("has_more"):
            return calls
        key = page.get("pagination_key")


def fmt_ts(ms: int | None) -> str:
    return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M") if ms else "?"


def transcript_text(call: dict) -> str:
    variables = call["_vars"]
    analysis = call.get("call_analysis") or {}
    custom = analysis.get("custom_analysis_data") or {}
    lines = [
        f"Call ID:     {call['call_id']}",
        f"Started:     {fmt_ts(call.get('start_timestamp'))}",
        f"Duration:    {round((call.get('duration_ms') or 0) / 1000)} s",
        f"Agent:       {variables.get('agent_name')} ({variables.get('agent_gender')}), "
        f"language {variables.get('language_to_speak')}",
        f"Customer:    {variables.get('customer_name')}",
        f"Ended by:    {call.get('disconnection_reason')}",
        "",
        "POST-CALL ANALYSIS",
        f"Summary:     {analysis.get('call_summary')}",
    ]
    lines += [f"{k + ':':<20} {v}" for k, v in custom.items()]
    lines += ["", "TRANSCRIPT", ""]
    for turn in call.get("transcript_with_tool_calls") or []:
        role = turn.get("role")
        if role in ("agent", "user"):
            lines.append(f"{'Agent' if role == 'agent' else 'Customer'}: {turn.get('content', '').strip()}")
        elif role == "tool_call_invocation":
            lines.append(f"[tool: {turn.get('name')}]")
    if not call.get("transcript_with_tool_calls"):
        lines.append(call.get("transcript") or "(no transcript)")
    return "\n".join(lines) + "\n"


def download(url: str, dest_stem: Path) -> str:
    ext = Path(url.split("?")[0]).suffix or ".wav"
    dest = dest_stem.with_suffix(ext)
    with urllib.request.urlopen(url, timeout=120) as resp:
        dest.write_bytes(resp.read())
    return dest.name


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", str(text or "unknown")).strip("-")


def write_index(rows: list[dict]) -> None:
    # keep Scenario text the user typed into INDEX.md on earlier runs
    index_md = OUT / "INDEX.md"
    if index_md.exists():
        for line in index_md.read_text(encoding="utf-8").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 9 and cells[7]:
                for r in rows:
                    if r["folder"] == cells[1]:
                        r["scenario"] = cells[7]
    lines = [
        "# Call recordings — Aangan Capital LAP voice agent", "",
        "Each folder: `recording` (audio), `transcript.txt`, `call_log.json` (full Retell log).", "",
        "| # | Folder | Date | Duration | Language | Agent | Outcome | Scenario | Summary |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['folder']} | {r['date']} | {r['duration']} | {r['language']} | "
                     f"{r['agent']} | {r['outcome']} | {r.get('scenario', '')} | {r['summary']} |")
    (OUT / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    env = rs.load_env()
    wanted = set(sys.argv[1:])
    OUT.mkdir(exist_ok=True)
    index_path = OUT / "index.json"
    rows = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else []
    done = {r["call_id"] for r in rows}

    calls = [c for c in list_calls(env)
             if c.get("call_status") == "ended" and (c.get("duration_ms") or 0) > 0
             and (c.get("metadata") or {}).get("source") != "smoke_test"
             and (not wanted or c["call_id"] in wanted) and c["call_id"] not in done]
    if not calls:
        print("No new ended calls to export.")
    defaults = rs.call(env, "GET", f"/get-retell-llm/{env['RETELL_LLM_ID']}").get("default_dynamic_variables") or {}
    for brief in calls:
        call = rs.call(env, "GET", f"/v2/get-call/{brief['call_id']}")
        # dashboard test calls carry no per-call variables: fall back to the agent's defaults
        call["_vars"] = call.get("retell_llm_dynamic_variables") or defaults
        if not any(t.get("role") == "user" for t in call.get("transcript_object") or []) and not wanted:
            print(f"Skipped {brief['call_id']}: customer never spoke (mic issue / test noise)")
            continue
        variables = call["_vars"]
        custom = (call.get("call_analysis") or {}).get("custom_analysis_data") or {}
        language = custom.get("language_used") or variables.get("language_to_speak")
        outcome = custom.get("outcome") or "UNKNOWN"
        started = call.get("start_timestamp")
        folder = (f"{len(rows) + 1:02d}_{datetime.fromtimestamp(started / 1000):%Y%m%d-%H%M}"
                  f"_{slug(language)}_{slug(outcome)}")
        target = OUT / folder
        target.mkdir(exist_ok=True)
        audio = "(no recording_url)"
        if call.get("recording_url"):
            audio = download(call["recording_url"], target / "recording")
        (target / "transcript.txt").write_text(transcript_text(call), encoding="utf-8")
        call.pop("_vars")
        public = {k: v for k, v in call.items() if k not in PRIVATE_KEYS}
        (target / "call_log.json").write_text(json.dumps(public, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append({
            "call_id": call["call_id"], "folder": folder, "date": fmt_ts(started),
            "duration": f"{round((call.get('duration_ms') or 0) / 1000)} s", "language": language,
            "agent": f"{variables.get('agent_name')} ({variables.get('agent_gender')})", "outcome": outcome,
            "summary": ((call.get("call_analysis") or {}).get("call_summary") or "").replace("|", "/"),
        })
        print(f"Exported {folder}  audio={audio}")
    index_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    write_index(rows)
    print(f"{len(rows)} call(s) in {OUT.relative_to(rs.ROOT)}/INDEX.md")


if __name__ == "__main__":
    main()
