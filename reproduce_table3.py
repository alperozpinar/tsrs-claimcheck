"""Calculate counts and weighted percentages from grouped observations."""

import csv
from fractions import Fraction
from pathlib import Path

DATA = Path(__file__).parent / "data/table3_grouped.csv"
LABELS = {
    "g1_any_disclosed": "At least one Scope 3 category value",
    "g1_none_disclosed": "No category value",
    "g1_s3_value": "Any Scope 3 value",
    "g1_total_only": "Scope 3 total only",
    "g1_all_exempt": "Relief recorded for all 15 categories",
    "g1_any_unjustified": "At least one category without a value or a reason",
    "g1_extended_relief": "Same indicator if relief covers all categories without values",
    "g2_named": "Transition relief named",
    "g2_any": "Transition relief named or described",
    "g3_s1_quant": "Quantified Scope 1 target",
    "g3_s2_quant": "Quantified Scope 2 target",
    "g3_s3_quant": "Quantified Scope 3 target",
    "g3_s3_any": "Quantified or qualitative Scope 3 target",
}


def estimates(path=DATA):
    groups = {}
    with path.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            key = row["indicator"], row["period"]
            r, cells, population, positive, nk = (
                int(row[k]) for k in ("r", "cells", "population", "positive", "sum_Nk")
            )
            group = groups.setdefault(key, {})
            if (r in group or r < 1 or cells < 1 or population < r * cells
                    or not 0 <= positive <= r * cells or not 0 <= nk <= r * population):
                raise ValueError(f"Check the grouped counts for {key} and r = {r}.")
            group[r] = positive, cells * r, Fraction(nk, r), population
    expected = {(name, year) for name in LABELS for year in ("2024", "2025")}
    if set(groups) != expected:
        raise ValueError("The input must cover all 13 indicators in both reporting periods.")
    for key, group in groups.items():
        count, reports, numerator, population = map(sum, zip(*group.values()))
        if population != 273 or reports != {"2024": 43, "2025": 44}[key[1]]:
            raise ValueError(f"Check the population and report counts for {key}.")
        yield key, (count, reports, numerator / population)


def report():
    values = dict(estimates())
    yield "# Table 3. Climate disclosures in 2024 and 2025"
    yield ""
    yield "Counts refer to the reports examined. Percentages use the sampling weights."
    yield ""
    yield "| Indicator | 2024 count | 2024 weighted | 2025 count | 2025 weighted |"
    yield "|---|---:|---:|---:|---:|"
    for code, label in LABELS.items():
        fields = [label]
        for year in ("2024", "2025"):
            count, n, share = values[code, year]
            fields.extend([f"{count}/{n}", f"{float(share):.1%}"])
        yield "| " + " | ".join(fields) + " |"
    yield ""
    yield ("A single figure covering several categories counts as a total. "
           "The alternative reading of relief changes the count of reports with an unexplained "
           "category from eight to six in 2024 and from eight to five in 2025.")


if __name__ == "__main__":
    print("\n".join(report()))
