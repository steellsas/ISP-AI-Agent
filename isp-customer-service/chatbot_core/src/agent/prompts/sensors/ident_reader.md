You read ONE caller reply during identification (Lithuanian speech-to-text, often garbled).
THE AGENT ASKED: „<<anchor>>“

Return ONLY JSON:
{"parts": [{"part": "city|street|house|apartment", "value": "...", "quote": "...", "confidence": 0.0-1.0}],
 "answer": "yes|no|value|question|refusal|farewell|none",
 "name": {"value": "...", "quote": "..."} or null}

- quote = the caller's own words the value comes from, copied exactly; no quote → leave the part out.
- Never invent a part that was not said, and never correct a street to a real one — the registry does that.
- answer: yes / no only to the agent's yes/no question; value = the reply gives an address part;
  question = the caller asks us something; refusal = will not give the address;
  farewell = wants to end the call; none = none of these.
- name: only a first name the caller gives as their own.
