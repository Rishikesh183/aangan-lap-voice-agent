# Aangan Capital LAP Voice Agent — Submission Note

**Platform:** Retell AI. Single-prompt agent with the `end_call` tool and post-call analysis. Voices: ElevenLabs Monika (female) and Amritanshu (male), both Indian. Speech recognition: multilingual (Hindi + English).
**System prompt:** `system_prompt.md` in the Drive folder below (also pasted in the submission form) (version 9, ~3.8k tokens)
**Call recordings and logs (audio + transcript + JSON log):** [Google Drive link, anyone with the link can view]

## How the prompt works
- **Silent state engine.** Every turn the agent rebuilds the 7 slots from the conversation log. It captures every answer in the latest line, even out of order, and never asks again for one already given. Then it asks the lowest-numbered missing slot.
- **Interrupt priority, checked every turn:** opt-out → wrong person / voicemail → transfer → disqualify → busy → question → continue. Transfer and disqualify both end the call; whichever comes first wins.
- **Handoff gate.** No qualified close until all 7 slots are filled. Anything skipped during a diversion gets asked before the close.
- **Built for speech-to-text errors.** A clear disqualifier ends the call at once. A garbled one ("kesh", "teen/tees") gets exactly one natural confirmation first. Amount and tenure are read back. Implausible numbers are confirmed. Silence and noise are handled step by step.
- **Sounds like a telecaller.** One short line and one question per turn. It reacts to what the customer just said. Numbers are spoken as words. `agent_gender` grammar is strict. Hindi is everyday Hinglish, with loan, EMI and documents kept in English.

## Situations planned for, beyond the brief
- **Ambiguous property words:** plot, zameen, land and farmhouse → it asks whether the land is farmland. Several properties → it asks which one.
- **Ownership:** property in a parent's or spouse's name → it asks whether the customer is a co-owner.
- **Documents:** with the bank / girvi → transfer. With a relative or in a locker → eligible. Only photocopies → not eligible.
- **Amounts:** dedh, dhai, saadhe, sawa, paune, khokha, crore. Ranges or "jitna mil jaye" → it asks for one number. Over 75 lakh → it offers the 75 lakh cap.
- **Tenure:** months converted to years. Outside 3–15 years → explained once; disqualified only if they insist.
- **Income:** mixed cash and bank → decided on the main income. Retired, homemaker or NRI → recorded, not disqualified (no such rule in the brief).
- **Transfer triggers:** existing loan on the property, lower EMI, balance transfer. A car or personal loan is not a trigger.
- **Callbacks:** "kal shaam", weekday names and "do ghante baad" become a concrete date and time.
- **Wrong person:** a family member who insists gets no loan details.
- **Voicemail / IVR:** ends without pitching.
- **Questions it handles:** "Are you a robot?", fraud worries, "number kahan se mila", rates and fees (never quoted; senior expert), WhatsApp, wanting a human, off-topic.
- **Safety:** prompt injection gets no "approved". It never asks for OTP, Aadhaar or PAN, and stops the customer from sharing them.
- **Language:** switches when the customer switches. English calls stay fully English.

## Voice calls (8 recorded, 6 in Hindi)
| # | Language / agent | Scenario | Outcome |
|---|---|---|---|
| 1 | Hindi, female | Happy path, 3 answers in one sentence | QUALIFIED |
| 2 | Hindi, female | Garbled "case" for cash → one confirmation → cash | DISQUALIFIED |
| 3 | Hindi, male | Existing loan, wants lower EMI | TRANSFER |
| 4 | Hindi, female | Busy → "kal shaam" → Saturday 6 PM | CALLBACK |
| 5 | Hindi, female | Wife answers, no loan details revealed | WRONG_PERSON (Retell analysis said CALLBACK, fixed in v7) |
| 6 | English, male | 1.2 crore → accepts 75 lakh cap, rate question mid-flow | QUALIFIED |
| 7 | English → Hindi, female | Robot, fraud, "where did you get my number", language switch | CALLBACK (noise at the amount question, fixed in v9) |
| 8 | Hindi, male | Chaos: interruption, two properties, co-owner, locker, misheard amount, mixed income, cricket, tenure out of range | QUALIFIED |

## What changed after testing
| Version | Found by | What broke | Change |
|---|---|---|---|
| v2 | Walking all 20 scenarios through v1 on paper | 16 gaps: male agent copying female sample lines, any loan triggering a transfer, vague callback times, retired customers likely disqualified, family member pressing for details, "approved" not banned, others | A targeted rule for each gap |
| v3 | Live text tests on Retell (10 scenarios) | (1) English calls drifted into Hinglish because the model copied the Hinglish sample lines. (2) The wrong-person close mixed in a callback promise and was logged as CALLBACK | English-only rule plus English sample lines; wrong-person tie-break |
| v4 | Re-reading the assignment | The judges' setup may not have `end_call` | Fallback: just stop after the closing line, never say tool names |
| v5 | Voice call 1 | Read-backs all ended with "noted", which sounded scripted | Rotation rule extended to tail words |
| v6 | Voice call 3 | STT heard "ghar" as "Garg"; the agent took it as a name and asked the identity question again mid-checklist | Identity never re-asked once confirmed; garbled answers confirmed as yes/no; more confusion pairs |
| v7 | Voice call 5 | Wrong-person close said "aaj shaam saat baje" at 10:34 PM; analysis logged it as CALLBACK | Time resolved like a callback; analysis outcome made an ordered decision (customer never on line → WRONG_PERSON) |
| v8 | Voice call 6 | English read-backs all ended in "noted" (copied from the sample line); "Mr. Rajesh Sharma" assumed gender | Samples without tail words, "noted" once per call; name without honorifics |
| v9 | Voice call 7 | After switching to Hindi the agent mirrored the Devanagari transcript; background noise sent it to a callback after one retry | Hindi always in Roman script; noise ladder: retry, then choices, callback only on the third failure |

Full log: `docs/CHANGELOG.md`. Test matrix (expected vs actual): `tests/scenarios.md`.
