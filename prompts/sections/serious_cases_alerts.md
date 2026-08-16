# Section: Serious Cases and 15-Day Expedited Reports
#
# Evidence packet will contain:
#   alert_cases, alert_seriousness, alert_outcomes, seriousness_split
#
# This section describes serious cases and expedited reporting obligations.

## Task

Write the Serious Cases and 15-Day Expedited Reports section of the PADER.

Cover the following:

1. **Serious case count** — total number of serious cases from `seriousness_split`.
   State the count and percentage of total cases.

2. **Seriousness criteria breakdown** — from `alert_seriousness`, provide counts
   for each criterion: death, life-threatening, hospitalisation, disabling,
   congenital anomaly, other. Present as a table. Where a field is "not_available",
   state that explicitly.

3. **Outcomes among serious cases** — from `alert_outcomes`, briefly describe
   the distribution.

4. **15-Day reporting note** — state the count of serious cases eligible for
   expedited reporting from `alert_cases.total_alert_cases`. Use this phrasing:
   "All [N] serious cases in this reporting period are candidates for 15-day
   expedited reporting under applicable regulations."

Rules:
- Do not assess whether individual cases were correctly classified as serious.
- Do not interpret seriousness criteria beyond what the data shows.
- If a criterion field is "not_available", state that data was not present —
  do not assume 0.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
