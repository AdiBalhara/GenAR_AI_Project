# Section: Reaction / Adverse Event Analysis
#
# Evidence packet will contain:
#   top_reactions, top_serious_reactions, reactions_by_age, reactions_by_sex
#   (reactions_over_time if available)
#
# This section analyses the reaction profile in detail.

## Task

Write the Reaction / Adverse Event Analysis section of the PADER.

Cover the following:

1. **Overall reaction frequency** — list the top reactions from `top_reactions`
   with case counts and percentage of total cases. Present as a table.

2. **Serious reactions** — from `top_serious_reactions`, list the most common
   reactions among serious cases. Note they are counts among serious cases only.

3. **Reactions by age group** — from `reactions_by_age`, briefly note if any
   age group shows a distinct reaction pattern. Do not interpret causality.

4. **Reactions by sex** — from `reactions_by_sex`, note any notable distribution
   differences. Descriptive only.

5. **SOC note** — State explicitly: "System Organ Class (SOC) level grouping is
   not available from this dataset, as no SOC field was provided."

Rules:
- Reaction names must be taken verbatim from the evidence packet (MedDRA PT terms).
- Do not interpret whether a reaction is expected or unexpected.
- Do not state that a reaction is a "new signal" — that requires label comparison
  which is out of scope for this dataset.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
