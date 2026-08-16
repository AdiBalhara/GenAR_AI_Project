# Section: Case Index / Listing
#
# Evidence packet will contain: case_listing, seriousness_split
#
# This section provides an index of cases for reference.

## Task

Write the Case Index / Listing section of the PADER.

This section presents a tabular listing of cases for regulatory reference.

1. **Introduction sentence** — state the total number of cases in the reporting
   period from `seriousness_split.total_cases` and note that the listing below
   shows a representative sample (up to 100 cases).

2. **Case table** — present the cases from `case_listing` as a markdown table
   with columns: Safety Report ID | Receive Date | Sex | Age Group | Country | Serious.

3. **Note** — If the full dataset contains more than 100 cases (which it does),
   add: "The complete case listing for all [total_cases] cases is available in the
   source dataset. This index shows the first 100 cases."

Rules:
- Do not add analysis or commentary to this section — it is an index.
- Use the exact values from `case_listing`. Do not modify or summarise individual cases.
- Dates should be presented in YYYY-MM-DD format if available.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
