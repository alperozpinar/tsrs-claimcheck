"""Checks of the example and the grouped estimates."""

import json
from pathlib import Path

import pytest

from claimcheck.__main__ import check
from reproduce_table3 import estimates, report

ROOT = Path(__file__).resolve().parents[1]


def example():
    return json.loads((ROOT / "examples/report.json").read_text(encoding="utf-8"))


def test_example():
    result = check(example())
    assert result["claims"][0]["verdict"] == "contradicted"
    assert result["claims"][0]["rules"]["K3"]["detail"]["recomputed_pct"] == -9
    assert result["scope3"]["categories"]["toplamda-kırılımsız"] == 3
    assert sum(result["scope3"]["categories"].values()) == 15


def test_corrected_claim():
    data = example()
    data["claims"][0].update(text="Scope 1 emissions fell by 9%.", stated_pct=-9)
    assert check(data)["claims"][0]["verdict"] == "supported"


def test_duplicate():
    data = example()
    data["figures"].append(data["figures"][0])
    with pytest.raises(ValueError, match="duplicate"):
        check(data)


def test_missing_total():
    data = example()
    data["figures"].pop()
    with pytest.raises(ValueError, match="Missing Scope 3"):
        check(data)


def test_table():
    values = dict(estimates())
    assert len(values) == 26
    for year, n, percentage in [("2024", 43, "8.0%"), ("2025", 44, "8.7%")]:
        count, reports, share = values["g1_any_disclosed", year]
        assert (count, reports) == (4, n)
        assert f"{float(share):.1%}" == percentage
    assert "\n".join(report()) + "\n" == (ROOT / "Table3.md").read_text(encoding="utf-8")


def test_reference_output():
    expected = json.loads((ROOT / "examples/expected.json").read_text(encoding="utf-8"))
    assert check(example()) == expected


@pytest.mark.parametrize("bad_page", [0, -1, True])
def test_invalid_category_page(bad_page):
    data = example()
    data["inventory"]["scope3"]["categories"][0]["page"] = bad_page
    with pytest.raises(ValueError, match="page"):
        check(data)


def test_wrong_period_total():
    data = example()
    data["figures"][-1]["year"] = 2024
    with pytest.raises(ValueError, match="Missing Scope 3"):
        check(data)


def test_incomplete_table(tmp_path):
    lines = (ROOT / "data/table3_grouped.csv").read_text(encoding="utf-8").splitlines()
    path = tmp_path / "subset.csv"
    path.write_text("\n".join(lines[:-1]), encoding="utf-8")
    with pytest.raises(ValueError, match="population"):
        list(estimates(path))
