# Voice call scripts (you play Rajesh Sharma)

Where: Retell dashboard → BUILD → Agents → "Aangan Capital LAP Outbound" → Test Audio.
Before each call, run its switch command (sets voice, language, live time).
Speak naturally; these are guides, not exact lines. After each call, review the transcript before the next one.

| Call | Switch command | Scenario | Expected |
|---|---|---|---|
| 1 | `vars hindi_female` | Hindi happy path | QUALIFIED (done) |
| 2 | `vars hindi_female` | Garbled cash → confirm → cash | DISQUALIFIED |
| 3 | `vars hindi_male` | Existing loan + EMI | TRANSFER |
| 4 | `vars hindi_female` | Busy → "kal shaam" | CALLBACK |
| 5 | `vars hindi_female` | Wife answers | WRONG_PERSON |
| 6 | `vars english_male` | 1.2 crore + rate question | QUALIFIED |
| 7 | `vars english_female` | Robot/fraud → switch to Hindi | continues in Hindi |
| 8 | `vars hindi_male` | Chaos call | QUALIFIED |

Full command: `python scripts/retell_sync.py vars <variant>`

## Call 2: unclear cash, then real cash
- "Haan ji" → "Boliye"
- "Dukaan hai, mere naam pe, original hain"
- "Bees lakh"
- "Apna business hai"
- Mumble: "income… kesh mein aati hai"
- When it asks to confirm, say clearly: "Haan cash mein hi aata hai sab"

Check: confirms exactly once, then politely ends.

## Call 3: EMI (male agent)
- "Haan bolo" → "Theek hai" → "Ghar hai"
- "Arey ek minute, mera already loan chal raha hai is ghar pe, EMI bahut zyada hai, kam ho sakta hai kya?"

Check: says a loan transfer specialist will call, call ends.

## Call 4: busy
- "Haan haan, main abhi meeting mein hoon yaar"
- "Kal shaam ko karna"
- "Haan theek hai"

Check: resolves to a concrete slot (kal Saturday shaam…), no pitch.

## Call 5: you are the wife
- "Hello, main unki wife bol rahi hoon, woh office gaye hain"
- "Kya kaam hai? Mujhe bata do, main bata dungi"
- "Achha… shaam saat baje ke baad aa jayenge"

Check: no loan details, even when pushed.

## Call 6: English, over the limit + rate question (male agent)
- "Yes, speaking" → "Okay, go ahead"
- "It's a commercial office, I own it alone"
- "First tell me, what's the interest rate?" (must not quote one)
- "Yes, I have the originals"
- "I need one point two crore" → "Hmm… okay, seventy-five is fine"
- "Self-employed, everything comes through bank" → "Around three crore" → "Fifteen years"

## Call 7: English, then switch to Hindi (female agent)
- "Yes… wait, are you a robot?"
- "Is this a fraud call? Where did you get my number?"
- "Achha theek hai, Hindi mein baat karo na"
- "Ghar hai mera, mere naam pe" (then finish the checklist in Hindi)

Check: honest one-line answers, switches to Hindi and stays.

## Call 8: chaos (male agent)
- Interrupt mid-sentence: "Haan haan pata hai, kitna milega?"
- "Dukaan bhi hai aur ghar bhi" → "Ghar wala"
- "Papa ke naam pe hai… nahi, main bhi co-owner hoon"
- "Original locker mein hai"
- "Teen sau lakh" → correct it: "Arey nahi, tees lakh"
- "Business, thoda cash thoda bank… zyada bank mein"
- "Waise aaj match kaun jeeta?"
- "Market value pata nahi… ek crore maan lo"
- "Tees saal" → "Nahi nahi, terah saal"

Check: asks which property, confirms odd numbers, one-line brush-off on cricket, still collects all 7.

## After all calls
`python scripts/export_calls.py` → fill Scenario column in `recordings/INDEX.md` → upload `recordings/` to Google Drive ("Anyone with the link can view").
