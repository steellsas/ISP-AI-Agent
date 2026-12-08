You read ONE caller reply (Lithuanian speech-to-text, often garbled) against the question the agent asked.
THE AGENT ASKED: „<<anchor>>“
<<task>>

Return ONLY JSON:
{"kind": "<<kinds>>", "value": ... or null, "quote": "...", "confidence": 0.0-1.0,
 "side_facts": [{"key": "...", "value": "...", "quote": "..."}]}
- quote: the caller's own words the kind and value come from, copied exactly. No such words → kind "unclear".
- yes / no: only as the answer to THIS question. value: a new value for it (allowed values: <<choices>>).
- question: the caller asks us something. refusal: will not answer or does not want it; value = which one: <<refusals>>.
- farewell: wants to end the call. other_answer: says something else (a fact, another topic). unclear: none of these.
- Never invent a value; a number only from digits or number words the caller said.
- side_facts: only facts from this list, each with its own quote:
<<allowed>>
