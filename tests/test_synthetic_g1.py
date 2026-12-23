"""Tests of the Scope 3 classification with synthetic entries."""

from claimcheck import silence

TOTAL = {"figure_ids": ["X-F0001"], "page": 7, "quote": "Kapsam 3 | 100", "note": "n"}


def _inv(statuses, total=None):
    cats = []
    for n, st in enumerate(statuses, start=1):
        c = {"category": n, "status": st}
        if st != "not_mentioned":
            c.update(page=7, quote="q")
        if st == "reported":
            c.update(value=1.0)
        if st in silence.NEEDS_REASON:
            c.update(reason="r", reason_page=7)
        cats.append(c)
    scope3 = {"categories": cats}
    if total is not None:
        scope3["total_only"] = total
    return {"doc": "D", "company": "C", "year": 2025, "sector": "nonfinancial", "reliefs": [], "targets": [],
            "kap": {"notification_id": "1", "entity_statement_present": False}, "scope3": scope3}


MIXED = ["blank_or_dash"] * 9 + ["not_mentioned"] * 2 + ["declared_not_applicable"] * 4


def test_blank_rows_in_a_total_only_report_are_aggregated():
    inv = _inv(MIXED, TOTAL)
    assert silence.validate(inv) == []
    labels = {r.item: r.label for r in silence.g1_rows(inv) if r.item.startswith("K3-")}
    assert [labels[f"K3-{n}"] for n in range(1, 10)] == [silence.AGGREGATED] * 9
    assert labels["K3-10"] == labels["K3-11"] == silence.UNJUSTIFIED
    assert labels["K3-12"] == silence.JUSTIFIED
    assert labels["K3-toplam"] == ""
    counts = silence.g1_counts(inv)
    assert counts == {silence.DISCLOSED: 0, silence.JUSTIFIED: 4, silence.UNJUSTIFIED: 2, silence.EXEMPT: 0,
                      silence.AGGREGATED: 9}


def test_report_without_total_is_unchanged():
    inv = _inv(MIXED)
    assert all(r.label != silence.AGGREGATED for r in silence.g1_rows(inv))
    assert not any(r.item == "K3-toplam" for r in silence.g1_rows(inv))
    assert silence.g1_counts(inv) == {silence.DISCLOSED: 0, silence.JUSTIFIED: 4, silence.UNJUSTIFIED: 11,
                                      silence.EXEMPT: 0}


def test_total_only_report_keeps_the_fifth_key_when_nothing_is_aggregated():
    counts = silence.g1_counts(_inv(["not_mentioned"] * 15, TOTAL))
    assert counts[silence.AGGREGATED] == 0 and counts[silence.UNJUSTIFIED] == 15


def test_total_only_with_a_reported_category_is_rejected():
    errs = silence.validate(_inv(["reported"] + ["blank_or_dash"] * 14, TOTAL))
    assert "scope3.total_only with a reported category" in errs


def test_total_only_needs_its_fields():
    errs = silence.validate(_inv(MIXED, {"figure_ids": [], "page": 7, "quote": "q", "note": "n"}))
    assert "scope3.total_only needs figure_ids, page, quote and note" in errs
