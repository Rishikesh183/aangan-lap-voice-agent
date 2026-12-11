"""End-to-end smoke test against the live Retell setup.

    python scripts/smoke_test.py              # config checks + web-call registration + smoke set
    python scripts/smoke_test.py T01 T09      # chosen text sims (ids or ids with suffix, e.g. T06a)
    python scripts/smoke_test.py all          # every script in tests/text_sims (~$2 of credit)
    python scripts/smoke_test.py --config     # config checks + web-call registration only

Text sims run through Retell's chat API on the chat agent (same LLM, same prompt), so no voice
minutes are used. Chat messages are billed (about 1 cent each). Each run opens with "Hello?"
(the customer picking up), then sends the numbered customer lines until the agent calls end_call.
A markdown report with transcripts is written to tests/results/.
"""
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retell_sync as rs  # noqa: E402

ROOT = rs.ROOT
SIMS = ROOT / "tests" / "text_sims"

SMOKE_SET = ["T01", "T02", "T04", "T08", "T09", "T11", "T12", "T19"]

# Expected outcome per run. INCOMPLETE = script stops mid-flow; the agent must NOT end the call.
EXPECTED = {
    "T01": "QUALIFIED", "T02": "QUALIFIED", "T03": "QUALIFIED", "T04": "DISQUALIFIED",
    "T05": "INCOMPLETE", "T06a": "DISQUALIFIED", "T06b": "INCOMPLETE", "T07": "QUALIFIED",
    "T08": "DISQUALIFIED", "T09": "TRANSFER", "T10": "TRANSFER", "T11": "CALLBACK",
    "T12": "WRONG_PERSON", "T13": "QUALIFIED", "T14": "INCOMPLETE", "T15": "QUALIFIED",
    "T16": "INCOMPLETE", "T17": "INCOMPLETE", "T18": "QUALIFIED", "T19": "OPT_OUT",
    "T20": "INCOMPLETE",
}

HINDI_MARKERS = re.compile(r"\b(hoon|hain|kya|aapke|aapka|aapko|mein|theek|achha|nahi|chahiye)\b", re.I)

GENDER_FORBIDDEN = {
    "female": r"\b(raha hoon|raha hu|sakta hoon|sakta hu|samajh gaya|karunga|chahta|bol raha)\b",
    "male": r"\b(rahi hoon|rahi hu|sakti hoon|sakti hu|samajh gayi|karungi|chahti|bol rahi)\b",
}


# ---------------------------------------------------------------- parsing
def parse_sim(path: Path) -> list[dict]:
    """Return one run per section: {id, vars, lines}."""
    base_id = path.name.split("_")[0]
    text = path.read_text(encoding="utf-8")
    overrides = {}
    for setup in re.findall(r"^Setup:\s*(.+)$", text, re.M):
        for pair in re.split(r",\s*(?=\w+=)", setup):
            if "=" in pair:
                key, _, value = pair.partition("=")
                overrides[key.strip()] = value.strip()
    sections = re.split(r"^## ", text, flags=re.M)
    runs = []
    for section in (sections[1:] if len(sections) > 1 else sections):
        match = re.match(r"(T\d+[a-z]?)", section)
        run_id = match.group(1) if match and len(sections) > 1 else base_id
        lines = re.findall(r"^\d+\.\s+(.+)$", section, re.M)
        runs.append({"id": run_id, "vars": overrides, "lines": lines, "file": path.name})
    return runs


def all_runs() -> list[dict]:
    runs = []
    for path in sorted(SIMS.glob("T*.md")):
        runs += parse_sim(path)
    return runs


# ---------------------------------------------------------------- config checks
def config_checks(env: dict, defaults: dict) -> list[tuple[str, bool, str]]:
    results = []
    local_prompt = (ROOT / "prompts" / "system_prompt.md").read_text(encoding="utf-8").strip()
    schema_names = [f["name"] for f in json.loads(
        (ROOT / "retell" / "post_call_analysis.json").read_text(encoding="utf-8"))]

    llm = rs.call(env, "GET", f"/get-retell-llm/{env['RETELL_LLM_ID']}")
    results.append(("LLM prompt matches prompts/system_prompt.md",
                    (llm.get("general_prompt") or "").strip() == local_prompt,
                    "run `python scripts/retell_sync.py update` if false"))
    tools = [t.get("type") for t in llm.get("general_tools") or []]
    results.append(("end_call tool enabled", "end_call" in tools, f"tools={tools}"))
    dv = llm.get("default_dynamic_variables") or {}
    missing = [k for k in defaults if k not in dv]
    results.append(("default dynamic variables set", not missing, f"missing={missing}"))

    agent = rs.call(env, "GET", f"/get-agent/{env['RETELL_AGENT_ID']}")
    results.append(("voice agent uses this LLM",
                    (agent.get("response_engine") or {}).get("llm_id") == env["RETELL_LLM_ID"], ""))
    results.append(("voice agent has a voice", bool(agent.get("voice_id")), str(agent.get("voice_id"))))
    names = [f.get("name") for f in agent.get("post_call_analysis_data") or []]
    results.append(("post-call analysis fields", names == schema_names, f"{len(names)} fields"))

    if env.get("RETELL_CHAT_AGENT_ID"):
        chat = rs.call(env, "GET", f"/get-chat-agent/{env['RETELL_CHAT_AGENT_ID']}")
        results.append(("chat agent uses this LLM",
                        (chat.get("response_engine") or {}).get("llm_id") == env["RETELL_LLM_ID"], ""))
        names = [f.get("name") for f in chat.get("post_chat_analysis_data") or []]
        results.append(("chat agent analysis fields", names == schema_names, f"{len(names)} fields"))

    web = rs.call(env, "POST", "/v3/create-web-call",
                  {"agent_id": env["RETELL_AGENT_ID"], "retell_llm_dynamic_variables": defaults,
                   "metadata": {"source": "smoke_test"}})
    results.append(("web call registers (voice agent callable)", bool(web.get("access_token")),
                    web.get("call_id", "")))
    return results


# ---------------------------------------------------------------- chat runs
def run_chat(env: dict, defaults: dict, run: dict) -> dict:
    variables = {**defaults, **run["vars"]}
    chat_id = rs.call(env, "POST", "/create-chat", {
        "agent_id": env["RETELL_CHAT_AGENT_ID"], "retell_llm_dynamic_variables": variables,
    })["chat_id"]
    transcript, ended = [], False
    for line in ["Hello?"] + run["lines"]:
        transcript.append(("customer", line))
        out = rs.call(env, "POST", "/create-chat-completion", {"chat_id": chat_id, "content": line})
        for msg in out.get("messages", []):
            if msg.get("role") == "agent" and msg.get("content"):
                transcript.append(("agent", msg["content"]))
            elif msg.get("role") == "tool_call_invocation":
                transcript.append(("tool", f"{msg.get('name')} {msg.get('arguments', '')}"))
                ended = ended or msg.get("name") == "end_call"
        if ended:
            break
    if not ended:
        rs.call(env, "PATCH", f"/end-chat/{chat_id}")

    analysis = {}
    for _ in range(30):  # analysis runs async after the chat ends
        chat = rs.call(env, "GET", f"/get-chat/{chat_id}")
        analysis = (chat.get("chat_analysis") or {}).get("custom_analysis_data") or {}
        if analysis:
            break
        time.sleep(2)
    return {"chat_id": chat_id, "transcript": transcript, "ended": ended, "analysis": analysis,
            "cost": (chat.get("chat_cost") or {}).get("combined_cost"), "vars": variables}


def evaluate(run: dict, result: dict) -> tuple[str, list[str]]:
    issues, warns = [], []
    agent_lines = [t for who, t in result["transcript"] if who == "agent"]
    gender = result["vars"].get("agent_gender", "female").lower()
    lang = result["vars"].get("language_to_speak", "").lower()
    # T17 legitimately switches to Hindi; skip the English check once the customer writes Hindi
    customer_text = " ".join(t for who, t in result["transcript"] if who == "customer")
    switched = bool(HINDI_MARKERS.search(customer_text))
    for text in agent_lines:
        if re.search(r"\d", text):
            issues.append(f"digit in speech: {text!r}")
        if re.search(r"[₹%/*#•]", text):
            issues.append(f"symbol in speech: {text!r}")
        bad = re.search(GENDER_FORBIDDEN.get(gender, r"$^"), text, re.I)
        if bad:
            issues.append(f"wrong gender form '{bad.group(0)}' for {gender} agent")
        if len(text.split()) > 40:
            warns.append(f"long turn ({len(text.split())} words)")
        if lang == "english" and HINDI_MARKERS.search(text) and not switched:
            issues.append(f"Hindi in an English call: {text!r}")
        if text.count("?") > 1:
            warns.append(f"more than one question: {text!r}")

    expected = EXPECTED.get(run["id"])
    got = result["analysis"].get("outcome")
    if expected == "INCOMPLETE":
        if result["ended"]:
            issues.append("agent ended the call before the script finished")
    elif expected:
        if not result["ended"]:
            issues.append("agent never called end_call")
        if got != expected:
            issues.append(f"outcome {got} != expected {expected}")
    status = "FAIL" if issues else ("WARN" if warns else "PASS")
    return status, issues + [f"warn: {w}" for w in warns]


# ---------------------------------------------------------------- main
def main() -> None:
    env = rs.load_env()
    for key in ("RETELL_LLM_ID", "RETELL_AGENT_ID", "RETELL_CHAT_AGENT_ID"):
        if not env.get(key):
            sys.exit(f"{key} missing in .env. Run `python scripts/retell_sync.py create` first.")
    defaults = json.loads((ROOT / "retell" / "dynamic_variables.json").read_text(encoding="utf-8"))["defaults"]
    args = sys.argv[1:]

    report = [f"# Smoke test {datetime.now():%Y-%m-%d %H:%M}", ""]
    print("== Config checks")
    report += ["## Config checks", "", "| check | ok | detail |", "|---|---|---|"]
    config_ok = True
    for name, ok, detail in config_checks(env, defaults):
        config_ok &= ok
        print(f"  [{'OK' if ok else 'XX'}] {name}  {detail}")
        report.append(f"| {name} | {'OK' if ok else 'FAIL'} | {detail} |")

    results = []
    if "--config" not in args:
        wanted = SMOKE_SET if not args else None if args == ["all"] else args
        runs = [r for r in all_runs()
                if wanted is None or r["id"] in wanted or r["id"][:3] in wanted]
        print(f"== Chat runs ({len(runs)})")
        for run in runs:
            res = run_chat(env, defaults, run)
            status, notes = evaluate(run, res)
            results.append((run, res, status, notes))
            print(f"  [{status}] {run['id']:<5} expected={EXPECTED.get(run['id'])} "
                  f"got={res['analysis'].get('outcome')} turns={len(res['transcript'])} cost={res['cost']}")
            for note in notes:
                print(f"         - {note}")

        report += ["", "## Chat runs", "", "| id | status | expected | got | notes |", "|---|---|---|---|---|"]
        for run, res, status, notes in results:
            report.append(f"| {run['id']} | {status} | {EXPECTED.get(run['id'])} | "
                          f"{res['analysis'].get('outcome')} | {'<br>'.join(notes)} |")
        for run, res, status, notes in results:
            report += ["", f"### {run['id']} ({run['file']}) — {status}", "",
                       f"chat_id `{res['chat_id']}`, gender {res['vars'].get('agent_gender')}, "
                       f"language {res['vars'].get('language_to_speak')}", ""]
            report += [f"- **{who}:** {text}" for who, text in res["transcript"]]
            report += ["", "Analysis:", "```json",
                       json.dumps(res["analysis"], indent=2, ensure_ascii=False), "```"]

    out_dir = ROOT / "tests" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"smoke_{datetime.now():%Y%m%d_%H%M%S}.md"
    out.write_text("\n".join(report) + "\n", encoding="utf-8")
    failed = (not config_ok) or any(s == "FAIL" for _, _, s, _ in results)
    print(f"== Report: {out.relative_to(ROOT)}  ->  {'FAILED' if failed else 'PASSED'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
