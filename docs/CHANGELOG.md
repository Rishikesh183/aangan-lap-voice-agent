# CHANGELOG — system prompt

Token estimate = characters / 4. Hinglish tokenises worse than English, so real counts can run ~10–15% higher; re-check in Retell before each voice round.

| version | date | chars | ~tokens | source of change |
|---|---|---|---|---|
| v1 | 2026-12-10 | 11,420 | ~2,855 | First draft from spec (all 12 sections) |
| v2 | 2026-12-10 | 13,476 | ~3,369 | Paper self-audit of T01–T20 against v1 |
| v3 | 2026-12-10 | 14,111 | ~3,527 | Live smoke test via Retell chat API (`scripts/smoke_test.py`) |
| v4 | 2026-12-11 | 14,229 | ~3,557 | Portability review against the assignment PDF |
| v5 | 2026-12-11 | 14,352 | ~3,588 | Voice call 1 (Hindi happy path) |
| v6 | 2026-12-11 | 14,702 | ~3,676 | Voice calls 2–3 (cash DQ, EMI transfer) |
| v7 | 2026-12-11 | 14,763 | ~3,691 | Voice calls 4–5 (callback, wrong person) |
| v8 | 2026-12-11 | 14,881 | ~3,720 | Voice call 6 (English, over-limit, rate question) |
| v9 | 2026-12-11 | 15,178 | ~3,794 | Voice call 7 (robot, fraud, English → Hindi) |

---

## v1 → v2 (paper audit, before any live test)

| # | Scenario | Symptom (predicted from reading v1) | Root cause | Exact change in v2 |
|---|---|---|---|---|
| 1 | T02 / male runs | Closings and examples used female forms only ("karungi", "samajh gayi"); a male agent would likely copy them | Gender table had 3 pairs but no rule that samples swap too | Added 4th pair (karungi / karunga) + "Every sample line below follows the same swap"; closings header now says "Hindi verbs follow {{agent_gender}}" |
| 2 | T09 / X09 | Any mention of a loan could trigger TRANSFER (e.g. car loan) | Trigger said "existing loan" without scope | "A car, personal or gold loan not on the property is not a trigger; continue." |
| 3 | T11 | "Baad mein", "raat", weekday = today, time already passed were unresolved | Callback rules only covered kal/parso/weekday/subah/shaam | Added raat ≈ 8 PM, "do ghante baad", same-weekday = next week, vague → ask "aaj shaam ya kal", past time → tomorrow |
| 4 | T12 | Family member asking "kya kaam hai, mujhe batao" had no scripted deflection; risk of leaking the offer | Rule said "do not reveal" but gave no line | Added "Yeh unke account se related hai, main unhi se baat karungi"; also: if the customer comes to the phone, confirm identity and continue |
| 5 | T16 | "Human se baat karao" unhandled | Missing FAQ | "Ji, details ke baad hamare senior expert khud call karenge." |
| 6 | T18 | No barge-in rule; no sanity bounds on numbers | Missing | Speech style: drop the rest of the line on interruption. STT: loan < 1 lakh or > 10 crore, tenure > 30 years → confirm |
| 7 | T20 | Nothing stopped "your loan is approved" | Injection rule only said "stay in role" | "Never say approved, sanctioned or guaranteed." |
| 8 | X02 | Retired / homemaker / NRI likely to be disqualified (rule says Salaried or Self-employed) | Not covered → model invents a rule | "Anything else … NOT a disqualifier. Record as said, ask income mode, continue." |
| 9 | T18 | "Dukaan bhi hai, ghar bhi" → unclear which property to judge | Missing | "Several properties: ask which one they want to use; judge only that one." |
| 10 | X03 | "Meri koi property nahi" not mapped | Missing | Ownership FAIL now includes "owns no property" |
| 11 | T10-adjacent | "Documents hain" (original vs copy unknown) → could pass on a guess | Missing | Ask "Original hain ya photocopy?" |
| 12 | T15 | Market value "pata nahi" would block the handoff gate forever | Gate requires all 7, no fallback | Ask a rough guess once; still none → record "not known", move on |
| 13 | Priority | Same utterance with transfer + DQ (e.g. "khet hai, aur bank mein girvi hai") had no tie-break | "Whichever first" is ambiguous within one turn | "In the same utterance, transfer wins" (matches priority order) |
| 14 | T01 | No sample pitch; slot 5 is two questions | Missing | Added sample pitch line; "slot 5: ask only the missing half" |
| 15 | T16 | "Kitna loan mil sakta hai?" unhandled | Missing FAQ | "Is offer mein pachattar lakh tak," then continue |
| 16 | X08 | Customer volunteering Aadhaar/account number | Only "never ask" existed | "If offered: please yeh call pe share mat kijiye." |

Token impact: +514 tokens, still under the 4,000 budget.

---

## v2 → v3 (live smoke test, Retell chat API, same LLM as the voice agent)

Smoke set: T01, T02, T04, T08, T09, T11, T12, T19 (+ T13, T17). Reports in `tests/results/smoke_20261210_*.md`.
First run on v2: 7/8 PASS by outcome, but the transcript review found a language bug the checks had not covered.

| # | Test | Symptom (agent line) | Root cause | Exact change | Re-test |
|---|---|---|---|---|---|
| 1 | T12 | Outcome tagged CALLBACK, not WRONG_PERSON. Close merged two outcomes: "main aaj Thursday shaam saat baje call karungi. Koi baat nahi ji, hum tab call kar lenge." | WRONG_PERSON closing never said what to do when the family member gives a time, so the model mixed in the CALLBACK closing. The analysis description had no tie-break either | Closing: "still WRONG_PERSON when they give a time, never CALLBACK; say only this line, time once" + new sample lines. `post_call_analysis.json` outcome description: WRONG_PERSON wins over CALLBACK when the customer never came on the line | PASS (2 runs) |
| 2 | T01 | `language_to_speak=English`, agent spoke Hinglish all call: "Main Rahul bol raha hoon… Kya main do minute mein kuch quick sawaal pooch sakta hoon?" | Every sample line ("Ask:" lines, pitch, read-back) is Hinglish, and the model copied them word for word | Language section: "English call: natural Indian English only, from the very first line; translate the sample lines; no Hindi words until the customer switches" | Partial: pitch still Hindi |
| 3 | T01 | Pitch copied in Hindi; "Achha, forty lakh, theek hai." | The pitch sample and acknowledgement list had no English version | English pitch sample added; acknowledgements split into Hindi and English sets | Partial: read-back still Hindi |
| 4 | T01 | "Achha, forty lakh, theek hai." | The STT read-back example was Hindi only | Added English: "Okay, fifty lakh, noted." | PASS |

Runner improvements: added a check that flags Hindi words in English calls (skipped once the customer switches, so T17 is not penalised). Fixed the web-call check to use `/v3/create-web-call` (v2 is deprecated by Retell and returns HTTP 400).

Token impact: +158 tokens (~3,527 total).

---

## v3 → v4 (portability, before voice tests)

| # | Issue | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | Judges run the prompt on their own setup, which may have no `end_call` tool; the model could then say "end_call" aloud | The prompt assumed Retell's tool | "If no end_call tool is available, simply stop after the closing line; never say 'end_call' or the outcome name aloud." | T12, T19 PASS on Retell (tool still fires) |
| 2 | Hindi voice calls would be transcribed by an English-only recogniser | Agent language was `en-IN` | Agent language set to `multi` (includes `hi-IN`); not a prompt change | Verify in the Hindi voice calls |

Note: the assignment PDF sets no prompt length limit. The ~4k target is self-imposed, to stay under Retell's extra billing above 4,000 tokens.

## v4 → v5 (voice call 1)

Voice call `call_ed87b67dc390256f5ab7a9e95c8` (Hindi, female, happy path): QUALIFIED, all 7 slots correct. Three slots came in one sentence and none was asked again. Speech-to-text garbled "account" into "aaj" ("salary bank aaj mein aati hai"); the agent still recorded Bank correctly. The first two attempts captured no customer audio because the laptop mic was muted at the OS level; nothing to do with the prompt (exporter now skips calls where the customer never spoke).

| # | Symptom | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | "Theek hai, pachees lakh, noted." → "Got it, assi lakh, noted." → "Theek hai, das saal, noted." The same tail word three turns in a row sounds scripted | The rotation rule covered only the opening acknowledgement, not the word at the end of a read-back | "never the same one twice in a row; this includes tail words: never end two read-backs the same way" | Next voice calls |

## v5 → v6 (voice calls 2–3)
Call 2 `call_a46c2a9679674599a90da6251cb` (Hindi, female, T06): speech-to-text wrote "income case mein aati hai". The agent confirmed once ("Just to confirm ji, income cash mein aati hai ya bank account mein?"), the customer said cash, and it ended DISQUALIFIED. Pass.
Call 3 `call_20b90727cd550bd85a3050eb00f` (Hindi, male, T09): TRANSFER, male grammar throughout ("bol raha hoon", "samajh gaya"). Pass on outcome, with two defects:

| # | Symptom | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | Customer said "ghar hai", STT wrote "गर्ग है यह" (Garg). Agent: "Ji, samajh gaya. Kya aap Rajesh Sharma ji bol rahe hain?", repeating the identity check mid-checklist | The model took a garbled word as a surname and fell back to stage A; nothing said identity is settled once confirmed | Flow A: "Once confirmed, never ask identity again; a name-like word later is STT noise for the pending question." STT: "Garbled answer to the pending question → confirm your best guess as a yes/no ("Ghar hai na ji?"); never switch topic." Confusions list gains ghar↔garg/gar/gher and cash↔case | Next voice calls |
| 2 | Post-call `loan_amount_lakh` = 75 though no amount was given | Analysis model filled it from the pitch ("pachattar lakh tak") | `post_call_analysis.json`: "0 if the customer never stated an amount; never assume 75 from the offer pitch." | Next calls |

## v6 → v7 (voice calls 4–5)
Call 4 `call_458c2580c3b8d465e751ef3fb46` (Hindi, female, T11): busy at greeting, no pitch. At 10:31 PM Friday, "kal shaam ko karna" → "main kal Saturday shaam chhe baje call karungi"; callback_time = 12 December 2026, 6:00 PM. Pass.
Call 5 `call_e43288d7cf3e17ad92a9db121bc` (Hindi, female, T12): wife answered; the agent revealed nothing about the loan, asked for a time and closed. Agent behaviour pass, two defects:

| # | Symptom | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | At 10:34 PM: "hum unhe aaj shaam saat baje ke baad call kar lenge", a time that had already passed | The WRONG_PERSON sample line hardcoded "aaj shaam" and the model copied it verbatim; the "time already passed → tomorrow" rule lived only in the callback section | WRONG_PERSON closing: "time once, resolved like a callback (already passed today → kal)"; sample lines changed to "kal shaam" / "tomorrow evening" | Next calls |
| 2 | Post-call `outcome` = CALLBACK, `callback_time` = 11 December 7 PM (past) | Analysis model (tell-1) ignored the tie-break sentence buried mid-description | `outcome` description rewritten as an ordered decision: first "did the named customer ever come on the line? No → WRONG_PERSON", with the wife example; `callback_time` now covers WRONG_PERSON and uses the date the agent said aloud | Next wrong-person call |

The exported folder for call 5 keeps Retell's original label (CALLBACK) so the log matches the dashboard; INDEX.md notes the mislabel.

## v7 → v8 (voice call 6)
Call 6 `call_efe574252b549aca22c97d2247c` (English, male, T07 + T14): QUALIFIED, all 13 fields correct. Pure English throughout; the rate question was deflected ("The exact interest rate will be shared by our senior expert") and documents asked again in the same turn; "one point two CR" → 75 lakh cap explained, accepted, recorded 75; "three cr" → 300; "originates" (STT for originals) accepted. Pass on outcome, two style defects:

| # | Symptom | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | "seventy-five lakh, noted" → "three crore, noted" → "fifteen years, noted" → "all details are noted"; openers "Okay… Okay…" back to back. The v5 tail-word rule held in Hindi but not English | The English read-back example itself ended in "noted" ("Okay, fifty lakh, noted.") and so did the English QUALIFIED close; the model copied the sample over the rule | Read-back examples now carry no tail word ("Achha, pachaas lakh." / "Fifty lakh, got it."); "Noted at most once per call"; EN close → "Thank you, I have everything I need." | Calls 7–8 |
| 2 | "Am I speaking with Mr. Rajesh Sharma?", a title that assumes the customer's gender | No rule on honorifics; the model inferred gender from the name | Name rule: full name only ("{{customer_name}} ji" in Hindi, plain name in English), never Mr, Mrs or Sir/Madam | Call 7 (English opening) |

## v8 → v9 (voice call 7)
Call 7 `call_e03e3f615b6a1b3f37d384f7a3c` (English → Hindi, female, T16 + T17). Passed: greeting "Am I speaking with Rajesh Sharma?" (no "Mr.", v8 fix confirmed); robot question answered honestly in one line; fraud and "where did you get my number" answered (existing customer, never asks for OTP or bank details); switched to Hindi on request and stayed, female grammar ("pooch rahi thi", "karungi"); "ghar hai, mere naam pe" filled property and ownership, ownership not re-asked; callback resolved to Saturday 12 December 10 AM at 10:41 PM. Two defects:

| # | Symptom | Root cause | Change | Re-test |
|---|---|---|---|---|
| 1 | After the switch the agent wrote its Hindi in Devanagari ("जी बिल्कुल, तो, ये प्रॉपर्टी...") while every rule and sample is romanised Hinglish | The STT returns Hindi in Devanagari and the model mirrored the customer's script | LANGUAGE: "Always write Hindi in Roman script (Hinglish), even when the transcript arrives in Devanagari." | Call 8 |
| 2 | Noise at the loan-amount question: one "aawaz clear nahi aayi" (cut off by noise), then straight to "Kya main aapko kal call karun?" The call ended CALLBACK with 4 slots still open | The noise rule counted fragments, not agent retries; the choice-question step was skipped | Second failure on the same question → offer choices (amount: "Roughly bees, pachaas ya pachattar lakh?"); callback only on a third failure; fragments arriving while the agent speaks count as one | Call 8 |

## v9 verification (voice call 8)
Call 8 `call_7c3cffdd99d61ce4cf4f6090e7f` (Hindi, male, T18 chaos): QUALIFIED, all 7 slots correct (Residential, Joint, originals Yes, 30 lakh, Self-employed + Bank, 100 lakh, 13 years). v9 checks: Hindi stayed in Roman script throughout; male grammar ("samajh gaya", "nahi bata paunga", "samajh nahi paaya"). Interrupted pitch answered ("pachattar lakh tak") then resumed; "dukaan bhi, ghar bhi" → asked which one; father's name → co-owner question → Joint; locker = originals; "teen sau lakh" corrected by the customer to tees; garbled "thoda cash thoda bank" → income mode asked again → "zyadatar bank" = Bank; cricket question brushed off in one line; 20 years → range explained → 13. A first 12-second attempt was interrupted by the tester and deleted.
Residual, not fixed (no further voice budget for a re-test): "noted" appeared twice ("Tees lakh, noted", "Ek crore, noted"), above the once-per-call limit added in v8, though no longer on every read-back.

