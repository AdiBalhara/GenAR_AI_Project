# Section: Trends and Important Observations
#
# Evidence packet will contain:
#   case_volume_trend, reaction_trend, seriousness_split
#
# This section surfaces time-based patterns in the data.

## Task

Write the Trends and Important Observations section of the PADER.

Cover the following:

1. **Monthly case volume** — from `case_volume_trend`, describe the pattern of
   case reporting over the period. Note the peak month and case count. If the
   trend shows a notable increase or decrease, describe it descriptively
   (e.g., "case volume increased from X cases in [month] to Y cases in [month]").
   Do NOT characterise this as a safety signal.

2. **Reaction trends** — from `reaction_trend`, briefly note whether the top
   reactions showed any temporal variation over the period. Descriptive only.

3. **Observation note** — If the data warrants it (e.g., unusually high serious
   rate, concentrated reporting in a single country), add one descriptive
   observation per notable finding. Use language like:
   "This pattern may warrant further review by a qualified assessor."
   Do NOT write conclusions.

Rules:
- If trend data is unavailable (note says "receivedate not available"), state this
  explicitly and do not attempt to describe trends.
- Do not extrapolate beyond the reporting period.
- Do not attribute causality to any trend.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
