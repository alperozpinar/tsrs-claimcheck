# TSRS ClaimCheck

TSRS ClaimCheck examines numerical claims and Scope 3 disclosures in reports prepared under the Turkish Sustainability Reporting Standards (TSRS). The input consists of figures and statements already coded from the source pages. The checks run locally without a language model or a network connection.

## Worked example

In the fictitious [report](examples/report.json), a reduction of 16% is reported for Scope 1 emissions. The figures on page 4 of the example are 100 and 91 tonnes of CO₂ equivalent for 2024 and 2025, respectively. The decrease is 9%. The difference requires a check of the source pages.

Before the change is recalculated (K3), the two figures are compared in terms of their units, emission scopes, reporting boundaries and calculation methods (K1). A separate rule (G1) records how the report presents the 15 Scope 3 categories.

## Check a report

Run the following command from this directory with Python 3.10 or later. The calculation uses the standard library and runs locally.

```sh
python3 -m claimcheck examples/report.json
```

The [expected output](examples/expected.json) gives `contradicted` for the percentage change on page 3. The result refers to the arithmetic of this claim. It gives no company score and establishes neither intent nor compliance. Explanations and category labels are given in Turkish.

On page 7, one figure covers three categories. The three blank rows listed under the total are coded as `toplamda-kırılımsız`. The other 12 categories are absent. Where the coded material gives no reason for the omission, these categories are recorded as `açıklanmadı-gerekçesiz`.

## Enter the observations

The program reads JSON. The figures and claims are entered after the source passages have been located and interpreted. A working copy of the example can be kept under `local/`, which is excluded from Git.

- Give each figure an identifier, unit, scope, year and organisational boundary. Record the document and PDF page, starting at page 1. For Scope 2, enter `location` or `market` in `scope2_method` where available.
- For a change, link the two figure identifiers in `base` and `current`. Enter a reduction as a negative percentage in `stated_pct` and the rounding step in `stated_precision`. The rounding step is 1 for a whole percentage point and 0.1 for one decimal place.
- Include `inventory` when checking Scope 3. Give each category once. A reported value requires its source page and passage. A stated reason requires its wording and page. Use `total_only` when the report gives a total without separate category values.

The input fields are defined in [model.py](claimcheck/model.py). The category codes are listed in [silence.py](claimcheck/silence.py). Check each flagged item against the source before drawing a conclusion.

## Recalculate Table 3

```sh
python3 reproduce_table3.py
```

The [Table 3 estimates](Table3.md) in the study *AI-Assisted Analysis of Climate Claims and Regulator-Sanctioned Silence in Sustainability Reporting* were calculated from 43 reports for 2024 and 44 reports for 2025. The accompanying script repeats the calculation using [grouped counts](data/table3_grouped.csv) from which company and sector identifiers have been omitted.

For each indicator and reporting year, cells with the same number of reports `r` are grouped together. In a cell with population size N, k reports meet the criterion. The column `sum_Nk` gives the sum of the products N × k within the group. The weighted proportion is the sum of `sum_Nk / r` across groups divided by the total population of 273. The observed proportion is calculated by dividing the sum of `positive` by the number of reports, obtained by summing `cells × r` over the same groups.

For example, the four reports with category values in each year account for 8.0% of the weighted total in 2024 and 8.7% in 2025 because the weights of the contributing cells differ. Estimating confidence intervals requires additional information on the sampling cells. The source reports and company records are excluded.

## Tests

Only the tests require an additional package, `pytest`. Run the following command in an environment where it is installed.

```sh
python3 -m pytest -q
```

## Citation and reuse

The [citation file](CITATION.cff) identifies the software. For reproducibility, record the commit used for the analysis.

The [MIT License](LICENSE) applies to the software, tests, instructions and fictitious example. The grouped data in [table3_grouped.csv](data/table3_grouped.csv) and the corresponding [table](Table3.md) are provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). For these two files, credit Alper Ozpinar and Saha Burcu Baygul Ozpinar, link to [TSRS ClaimCheck](https://github.com/alperozpinar/tsrs-claimcheck) and indicate any changes.
