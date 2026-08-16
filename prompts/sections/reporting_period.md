# Section: Reporting Period
#
# Evidence packet will contain: reporting_window
#
# Instructions for this section:
# State the reporting period start and end dates, the product name,
# and the total number of cases received in the period.
# This section is factual only — no interpretation.

## Task

Write the Reporting Period section of the PADER.

State:
1. The product name (Bisoprolol).
2. The reporting period start and end dates from `reporting_window.start`
   and `reporting_window.end`.
3. The total number of cases received during the period from
   `reporting_window.total_cases_in_period`.

Do not interpret the data. Do not add commentary. Do not state anything not
present in the evidence packet.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
