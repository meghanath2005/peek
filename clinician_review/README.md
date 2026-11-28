# Independent clinician review

Review each row in `review_packet.csv` independently. The binary model uses a probability threshold of 0.50 for a CAP-defined research outcome. SHAP contributions are in percentage points. A scenario changes BMI and/or waist while holding other raw measurements fixed. The predicted change is a simulation.

1. Rate **clarity** for each explanation. Use 1 for very difficult to understand, 3 for understandable with clarification, and 5 for immediately clear. Use 2 and 4 for intermediate judgments.
2. Rate **realism** for each supplied scenario. Use 1 for implausible, 3 for uncertain, and 5 for clinically plausible. Leave the field blank when a scenario is absent or you cannot judge it.
3. Return the CSV with only the two rating columns edited. Use a reviewer code as the filename. Reviewers receive the packet and these instructions before seeing rubric scores.

The coordinator keeps one file per reviewer in `clinician_review/responses/` and runs `python scripts/score_reviews.py`. Retain the packet and corresponding rubric key from the same full run. The analysis reports counts, mean scores and agreement between a realism rating of at least 4 and a full GAS pass. Rank correlation requires variation in both ratings. Interpret agreement alongside the rating distribution and sample size.
