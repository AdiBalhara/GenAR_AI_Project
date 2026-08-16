# Section: Narrative Summary and Analysis
#
# Evidence packet will contain:
#   total_cases, seriousness_split, top_reactions,
#   top_serious_reactions, outcome_breakdown
#
# This is the most important narrative section of the PADER.
# It must synthesise the key findings without drawing unsupported conclusions.

## Task

Write the Narrative Summary and Analysis section of the PADER.

Cover the following, in order:

1. **Overall case volume** — total cases received, serious vs. non-serious counts
   and percentages. Use `seriousness_split` values only.

2. **Most frequently reported reactions** — list the top reactions by case count
   from `top_reactions`. Name reactions and their case counts.

3. **Most frequently reported serious reactions** — from `top_serious_reactions`,
   name the top reactions among serious cases.

4. **Outcomes** — briefly summarise the outcome distribution from
   `outcome_breakdown` (recovered, fatal, ongoing, etc.).

5. **Observation** (optional, one sentence) — if the data shows something
   notable (e.g., a very high serious rate), you may describe it descriptively.
   Do not draw a safety conclusion. Use phrasing like "This distribution may
   warrant further review by a qualified pharmacovigilance assessor."

Rules:
- Every number must come from the evidence packet.
- Do not state "no safety concerns identified" or "product is safe."
- Do not add SOC groupings — none are available.
- Regulatory, neutral tone throughout.

---

Evidence packet:
{{ evidence_text }}

{% if reviewer_note %}
Reviewer note (from previous flagged attempt — address this):
{{ reviewer_note }}
{% endif %}
