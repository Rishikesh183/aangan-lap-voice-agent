"""Push the system prompt and post-call analysis schema to Retell.

Usage:
    python scripts/retell_sync.py create   # create Retell LLM + voice agent + chat agent, writes ids to .env
    python scripts/retell_sync.py update   # update prompt, tools, defaults, analysis on existing ids
    python scripts/retell_sync.py show     # print current LLM + agent config
    python scripts/retell_sync.py voices   # list available voice ids
    python scripts/retell_sync.py vars english_male   # switch voice-call defaults (see below)

`vars <variant>` picks a variant from retell/dynamic_variables.json "test_variants"
(hindi_female, hindi_male, english_female, english_male), stores it in .env as
RETELL_TEST_VARIANT, sets the matching voice, stamps current_date/day/time with the real
local time, and pushes. Run it right before each round of dashboard voice calls.

The chat agent shares the same LLM (same prompt) and is used by scripts/smoke_test.py
to run tests/text_sims without spending voice minutes.

Only the Python standard library is used. Reads ../.env.
"""
import json
import sys
from datetime import datetime
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://api.retellai.com"

END_CALL_TOOL = {
    "type": "end_call",
    "name": "end_call",
    "description": "End the call. Call it right after speaking the closing line for the outcome "
    "(QUALIFIED, DISQUALIFIED, TRANSFER, CALLBACK, WRONG_PERSON, OPT_OUT), "
    "or immediately without speaking if a voicemail, IVR or recorded message answers.",
}


def load_env() -> dict:
    env = {}
    path = ROOT / ".env"
    if not path.exists():
        sys.exit("Missing .env. Copy .env.example to .env and fill RETELL_API_KEY.")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip().strip('"').strip("'")
    if not env.get("RETELL_API_KEY"):
        sys.exit("RETELL_API_KEY is empty in .env")
    return env


def call(env: dict, method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={
            "Authorization": f"Bearer {env['RETELL_API_KEY']}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        sys.exit(f"{method} {path} failed: HTTP {err.code}\n{err.read().decode('utf-8', 'replace')}")


def variant(env: dict) -> dict:
    """Active test variant (from RETELL_TEST_VARIANT), or {} for plain defaults."""
    name = env.get("RETELL_TEST_VARIANT")
    if not name:
        return {}
    variants = json.loads((ROOT / "retell" / "dynamic_variables.json").read_text(encoding="utf-8"))["test_variants"]
    if name not in variants:
        sys.exit(f"Unknown variant {name!r}. Choose from: {', '.join(variants)}")
    return variants[name]


def voice_defaults(env: dict) -> dict:
    """Defaults for real voice calls: variant overrides + live local date and time."""
    defaults = json.loads((ROOT / "retell" / "dynamic_variables.json").read_text(encoding="utf-8"))["defaults"]
    chosen = {k: v for k, v in variant(env).items() if not k.startswith("_")}
    if chosen:
        now = datetime.now()
        chosen |= {
            "current_date": f"{now.day} {now:%B %Y}",
            "current_day": f"{now:%A}",
            "current_time": now.strftime("%I:%M %p").lstrip("0"),
        }
    return defaults | chosen


def llm_body(env: dict) -> dict:
    body = {
        "general_prompt": (ROOT / "prompts" / "system_prompt.md").read_text(encoding="utf-8"),
        "general_tools": [END_CALL_TOOL],
        # begin_message omitted -> the LLM writes the greeting (time of day, gender, language aware)
        "default_dynamic_variables": voice_defaults(env),
    }
    if env.get("RETELL_LLM_MODEL"):
        body["model"] = env["RETELL_LLM_MODEL"]
    return body


def agent_body(env: dict) -> dict:
    analysis = json.loads((ROOT / "retell" / "post_call_analysis.json").read_text(encoding="utf-8"))
    body = {
        "agent_name": "Aangan Capital LAP Outbound",
        "language": env.get("RETELL_LANGUAGE") or "en-IN",
        "post_call_analysis_data": analysis,
    }
    voice = variant(env).get("_voice_id") or env.get("RETELL_VOICE_ID")
    if voice:
        body["voice_id"] = voice
    return body


def create(env: dict) -> None:
    if not env.get("RETELL_VOICE_ID"):
        sys.exit("Set RETELL_VOICE_ID in .env before create (Retell requires a voice).")
    llm = call(env, "POST", "/create-retell-llm", llm_body(env))
    agent = agent_body(env)
    agent["response_engine"] = {"type": "retell-llm", "llm_id": llm["llm_id"]}
    created = call(env, "POST", "/create-agent", agent)
    chat = call(env, "POST", "/create-chat-agent", chat_agent_body(llm["llm_id"]))
    set_env({
        "RETELL_LLM_ID": llm["llm_id"],
        "RETELL_AGENT_ID": created["agent_id"],
        "RETELL_CHAT_AGENT_ID": chat["agent_id"],
    })
    print(f"Created LLM {llm['llm_id']}, voice agent {created['agent_id']}, "
          f"chat agent {chat['agent_id']}; written to .env")


def chat_agent_body(llm_id: str) -> dict:
    analysis = json.loads((ROOT / "retell" / "post_call_analysis.json").read_text(encoding="utf-8"))
    return {
        "agent_name": "Aangan Capital LAP (chat tests)",
        "response_engine": {"type": "retell-llm", "llm_id": llm_id},
        "post_chat_analysis_data": analysis,
    }


def update(env: dict) -> None:
    if not (env.get("RETELL_LLM_ID") and env.get("RETELL_AGENT_ID")):
        sys.exit("RETELL_LLM_ID and RETELL_AGENT_ID must be set in .env (run create first).")
    call(env, "PATCH", f"/update-retell-llm/{env['RETELL_LLM_ID']}", llm_body(env))
    call(env, "PATCH", f"/update-agent/{env['RETELL_AGENT_ID']}", agent_body(env))
    if env.get("RETELL_CHAT_AGENT_ID"):
        body = chat_agent_body(env["RETELL_LLM_ID"])
        del body["response_engine"]
        call(env, "PATCH", f"/update-chat-agent/{env['RETELL_CHAT_AGENT_ID']}", body)
    print("Updated LLM prompt and agent analysis schema.")


def set_env(updates: dict) -> None:
    """Write KEY=value pairs into .env in place (only for keys given)."""
    path = ROOT / ".env"
    lines = path.read_text(encoding="utf-8").splitlines()
    seen = set()
    for i, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if key in updates and not line.lstrip().startswith("#"):
            lines[i] = f"{key}={updates[key]}"
            seen.add(key)
    lines += [f"{k}={v}" for k, v in updates.items() if k not in seen]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def voices(env: dict) -> None:
    for v in call(env, "GET", "/list-voices"):
        print(
            f"{v.get('voice_id'):<40} {v.get('provider', ''):<12} {v.get('gender', ''):<8} "
            f"{v.get('accent', '')}  {v.get('voice_name', '')}"
        )


def set_vars(env: dict, name: str) -> None:
    set_env({"RETELL_TEST_VARIANT": name})
    env["RETELL_TEST_VARIANT"] = name
    update(env)
    d = voice_defaults(env)
    print(f"Voice calls now: {d['language_to_speak']}, {d['agent_gender']} agent {d['agent_name']}, "
          f"voice {variant(env).get('_voice_id')}, {d['current_day']} {d['current_date']} {d['current_time']}")


def show(env: dict) -> None:
    llm = call(env, "GET", f"/get-retell-llm/{env['RETELL_LLM_ID']}")
    agent = call(env, "GET", f"/get-agent/{env['RETELL_AGENT_ID']}")
    llm["general_prompt"] = f"<{len(llm.get('general_prompt') or '')} chars>"
    print(json.dumps({"llm": llm, "agent": agent}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    commands = {"create": create, "update": update, "show": show, "voices": voices}
    if len(sys.argv) == 3 and sys.argv[1] == "vars":
        set_vars(load_env(), sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]](load_env())
    else:
        sys.exit(__doc__)
