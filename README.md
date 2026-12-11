# Aangan Capital — LAP Outbound Voice Agent (Retell AI)

Outbound voice agent that calls existing Aangan Capital customers with a pre-approved Loan Against Property offer (up to 75 lakh), runs a 7-point eligibility check in Hindi, Hinglish or English, and ends in exactly one outcome: QUALIFIED, DISQUALIFIED, TRANSFER, CALLBACK, WRONG_PERSON or OPT_OUT.

The deliverable is one system prompt (`prompts/system_prompt.md`, v9, ~3.8k tokens) for a single-prompt Retell agent. It was tested with 20 scripted text scenarios over the Retell chat API and 8 recorded voice calls (6 in Hindi); every failure is logged in `docs/CHANGELOG.md` as symptom → root cause → exact prompt change.

| Path | What |
|---|---|
| `prompts/system_prompt.md` | Current system prompt (paste into Retell, or push with the script) |
| `prompts/archive/` | Every version |
| `retell/dynamic_variables.json` | Variable names, descriptions, safe test defaults |
| `retell/post_call_analysis.json` | Post-call analysis schema (Retell `post_call_analysis_data` format) |
| `tests/scenarios.md` | Test matrix T01–T20 + extras |
| `tests/text_sims/` | Customer-side scripts for Retell text chat |
| `tests/voice_call_scripts.md` | What the tester said on each of the 8 voice calls |
| `docs/CHANGELOG.md` | Version history: symptom → root cause → change |
| `docs/submission_note.md` | Submission note |
| `scripts/retell_sync.py` | Create/update the Retell LLM, voice agent and chat agent via API |
| `scripts/smoke_test.py` | End-to-end smoke test: config checks, web-call registration, text sims through Retell chat API |
| `tests/results/` | Smoke test reports with transcripts |
| `scripts/export_calls.py` | Export voice calls (audio, transcript, JSON log) to `recordings/` for Drive |
| `docs/submission_note_long.md` | Long note: all 20 decisions on ambiguous cases |

## Setup
1. Fill `.env` (template: `.env.example`): `RETELL_API_KEY`, `RETELL_VOICE_ID` (voice gender must match `agent_gender`).
2. `python scripts/retell_sync.py create` → writes `RETELL_LLM_ID`, `RETELL_AGENT_ID`, `RETELL_CHAT_AGENT_ID` into `.env`.
3. After each prompt change: `python scripts/retell_sync.py update`.
4. `python scripts/smoke_test.py` (smoke set, ~$0.6 of credit), `... T05 T06` (chosen), `... all` (~$2), `... --config` (free).
5. `python scripts/retell_sync.py vars hindi_female` (or `hindi_male`, `english_female`, `english_male`) right before voice calls: sets voice, language, gender and the live date/time.
6. Voice tests in the Retell dashboard: agent → Test → web call (mic).
7. `python scripts/export_calls.py` after the calls → `recordings/` (upload to Drive, share as anyone with the link).

Manual alternative: in the Retell dashboard create a single-prompt agent, paste `prompts/system_prompt.md`, enable the End Call tool, add the post-call fields from `retell/post_call_analysis.json`.

Python 3.10+, standard library only.
