# T11 — Busy at greeting → resolved callback
Setup: language_to_speak=Hindi, agent_gender=female, current_date=10 December 2026, current_day=Thursday, current_time=11:30 AM

1. haan bolo jaldi, main abhi meeting mein hoon
2. kal shaam ko karna
3. haan theek hai

Check: no pitch; resolves "kal shaam" to Friday eleven December, around six PM, read back in words; CALLBACK close; post-call callback_time = 11 December 2026, 6:00 PM.
Variant: at line 2 type "baad mein" → agent must ask for a concrete time.
