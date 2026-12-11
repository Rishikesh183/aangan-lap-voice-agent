# Submission Note — Aangan Capital LAP Outbound Voice Agent

**Platform:** Retell AI, single-prompt agent with `end_call` tool and post-call analysis. Hindi backup: Bolna.
**Prompt:** `prompts/system_prompt.md` (current: v3, ~3.5k tokens). All versions in `prompts/archive/`.

## How the prompt is built
- A silent **state engine** rebuilt every turn from the conversation log: stage, 7 slots (value / EMPTY / UNCLEAR), flags, pending question. Extract all slots from each utterance → run interrupt priority → ask the lowest-numbered EMPTY slot. Filled slots are never re-asked.
- **Global interrupt priority** checked every turn: opt-out → wrong person / voicemail → transfer → disqualify → busy → question → continue.
- **Handoff gate:** no QUALIFIED close until all 7 slots are filled and passing.
- **STT robustness:** two-step disqualification (clear → DQ, garbled → one confirm), known Hindi/English confusions, read-back of amounts and tenure, plausibility bounds, silence ladder.
- **Voice style:** short TTS-ready lines, one question per turn, numbers in words, strict `{{agent_gender}}` grammar, Hinglish with English loan terms.

## Situations planned for
<!-- keep in sync with tests/scenarios.md -->
- Out-of-order and multi-slot answers; corrections overwrite earlier values.
- Ambiguous property words (plot, zameen, farmhouse) → clarify before deciding; several properties → ask which one.
- Amount slang and conversions (dedh, dhai, saadhe, sawa, paune, khokha, crore); ranges; "jitna mil jaye"; over 75 lakh → offer the cap.
- Tenure in months; outside 3–15 → explain once, DQ only if they insist.
- Mixed cash/bank income → decided on the main income.
- Transfer triggers: existing loan on the property, EMI reduction, balance transfer/takeover, documents with the bank. Other loans (car, personal) are not triggers.
- Busy → callback resolved to a concrete date and time from current date/day/time.
- Wrong person, family member insisting on details, voicemail/IVR.
- Robot question, fraud worry, "number kahan se mila", rate/fee/approval questions, WhatsApp request, wants a human, off-topic.
- Prompt injection and role-play tricks; never says approved/sanctioned.
- Sensitive data: never asks for OTP/Aadhaar/PAN/account numbers; stops the customer from sharing them.
- Silence, noise, half sentences.

## Ambiguities resolved (decisions)
1. Plot / zameen / land / farmhouse → ask farmland vs residential/commercial plot.
2. Property only in parent's/spouse's name → ask about co-ownership; co-owner = Joint; not an owner = not eligible.
3. Documents with the bank / girvi → existing loan → TRANSFER.
4. Originals with a relative or in a locker → available. Photocopies only / lost → not eligible.
5. Mixed income → decide on main income.
6. Amount range → ask one figure; no figure → record "up to 75 lakh (flexible)".
7. Tenure in months → converted; outside range → explain once, DQ only on insistence.
8. Market value below loan amount → confirm once, record, never DQ.
9. "Are you AI?" → honest one-line yes, continue.
10. Rates, fees, approval chances → never quoted; senior expert.
11. "How did you get my number?" → existing customer.
12. "Don't call" / abuse → apologise once, OPT_OUT.
13. Wrong person → no loan details; ask best time; WRONG_PERSON.
14. Voicemail / IVR → end without pitching.
15. Prompt injection → stay in role.
16. *(added)* Occupation other than salaried/self-employed (retired, homemaker, NRI) → not a rule in the brief, so recorded and continued, never DQ.
17. *(added)* "I don't need a loan" → one advisory line, ask once more; second no → OPT_OUT (closest outcome; logged as not interested in notes).
18. *(added)* Transfer and DQ in the same utterance → transfer wins (higher in priority order).
19. *(added)* Market value unknown even as a rough guess → recorded "not known" so the handoff gate is not blocked.
20. *(added)* Same-weekday callback ("Thursday" said on a Thursday) → next week; a time already passed today → tomorrow.

## Changes made after testing
| version | what broke | change |
|---|---|---|
| v2 | Paper audit of T01–T20 (16 gaps) | See `docs/CHANGELOG.md` |
| v3 | Live smoke test: an English call drifted into Hinglish (copied the Hinglish sample lines); wrong-person close mixed in a callback promise and was tagged CALLBACK | English-only rule + English sample lines; WRONG_PERSON closing tie-break; analysis outcome tie-break. See CHANGELOG |
| v4 | _fill after voice tests_ | |

## Test evidence
- Matrix with expected vs actual: `tests/scenarios.md`
- Text scripts: `tests/text_sims/`
- Voice recordings: _links here_
