# Section: History of Actions Taken for Safety Reasons
#
# Evidence packet will contain: history_of_actions
#
# CRITICAL: This section must NEVER invent content.
# If no actions data is supplied, it must say so plainly.

## Task

Write the History of Actions Taken for Safety Reasons section of the PADER.

The evidence packet contains the `history_of_actions` value.

If the value states that no data was supplied (which is expected for this dataset),
write EXACTLY this:

---
No history of actions taken for safety reasons was provided for this reporting
period. No regulatory actions, label changes, or risk management measures were
supplied with the source dataset.
---

Do not invent, speculate about, or imply any past actions. Do not write
"no known actions" — that implies knowledge this system does not have.
Write only what the evidence packet supports.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
