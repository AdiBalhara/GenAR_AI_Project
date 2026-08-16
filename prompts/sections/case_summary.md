# Section: Summary Analysis of Cases
#
# Evidence packet will contain:
#   seriousness_split, age_group_breakdown, sex_breakdown,
#   country_breakdown, outcome_breakdown
#
# This section presents demographic and case-level breakdowns in tabular form.

## Task

Write the Summary Analysis of Cases section of the PADER.

Present the following breakdowns. Use markdown tables where appropriate.

1. **Seriousness** — from `seriousness_split`: total, serious count/%, non-serious count/%.

2. **Age group distribution** — from `age_group_breakdown`: table of age groups,
   case counts, and percentages. Note if a substantial proportion have unknown age.

3. **Sex distribution** — from `sex_breakdown`: male, female, unknown counts and percentages.

4. **Country distribution** — from `country_breakdown`: top countries by case count
   (present as a table, up to 15 countries).

5. **Outcomes** — brief summary from `outcome_breakdown`.

Rules:
- Use the exact numbers from the evidence packet. Do not recompute or round differently.
- If a breakdown shows "Unknown" as a significant category, state it rather than omitting it.
- Do not add commentary beyond what the data shows.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
