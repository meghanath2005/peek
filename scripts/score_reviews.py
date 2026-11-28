"""Compare completed independent clinician reviews against the notebook rubric."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RATINGS = ["clarity_1_to_5", "realism_1_to_5"]


def score_reviews(packet, key, responses):
    packet = packet.set_index("case_id", verify_integrity=True).sort_index()
    key = key.set_index("case_id", verify_integrity=True)
    rows = []
    for path in responses:
        ratings = pd.read_csv(path, dtype=str, keep_default_na=False).set_index(
            "case_id", verify_integrity=True,
        ).sort_index()
        # Check the actual card contents, since another experiment may reuse case numbers.
        pd.testing.assert_frame_equal(ratings.drop(columns=RATINGS), packet.drop(columns=RATINGS))
        scores = ratings[RATINGS].replace("", float("nan")).apply(pd.to_numeric)
        for column in RATINGS:
            if not scores[column].dropna().isin(range(1, 6)).all():
                raise ValueError(f"{path.name}: ratings must be integers from 1 to 5.")
        if scores.loc[~scores.index.isin(key.index), RATINGS[1]].notna().any():
            raise ValueError(f"{path.name}: only rate realism when a scenario is shown.")
        paired = scores.join(key).dropna(subset=[RATINGS[1], "gas"])
        rows.append({
            "Reviewer": path.stem, "Clarity ratings": scores[RATINGS[0]].count(),
            "Mean clarity": scores[RATINGS[0]].mean(), "Paired scenarios": len(paired),
            "Mean realism": paired[RATINGS[1]].mean(),
            "Clinician and GAS agree": (paired[RATINGS[1]].ge(4) == paired.gas.eq(1)).mean(),
            "Spearman correlation": paired[RATINGS[1]].corr(paired.gas, method="spearman")
            if paired[RATINGS[1]].nunique() > 1 and paired.gas.nunique() > 1 else float("nan"),
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    folder = ROOT / "clinician_review"
    files = sorted((folder / "responses").glob("*.csv"))
    if files:
        packet = pd.read_csv(folder / "review_packet.csv", dtype=str, keep_default_na=False)
        key = pd.read_csv(ROOT / "research_outputs/rubric_key.csv")
        print(score_reviews(packet, key, files).to_string(index=False))
    else:
        print("Pending clinician review. No returned forms.")
