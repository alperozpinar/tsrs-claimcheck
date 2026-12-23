"""Tests of the numerical checks with synthetic figures."""

import pytest

from claimcheck.model import Claim, Figure, RuleStatus, Source, Verdict
from claimcheck.rules import assess, normalise_unit, pct_completion, tr_num

SRC = Source("T", 1)


def fig(id, value, unit="tCO2e", scopes=("S1", "S2"), boundary="b", method="market", year=2024):
    return Figure(id, id, value, unit, frozenset(scopes), year, boundary, SRC, method)


def change(stated, base="a", current="b", unit="tCO2e", scopes=("S1", "S2")):
    return Claim("c", "", "change", SRC, base=base, current=current, stated_pct=stated,
                 unit=unit, scopes=None if scopes is None else frozenset(scopes))


@pytest.mark.parametrize("raw,norm", [("tCO₂e", "tCO2e"), ("t CO2-eq", "tCO2e"), ("tCO₂", "tCO2"),
                                      ("tCO2e/birim", "tCO2e/birim"), ("tCO₂", "tCO2"),
                                      ("ton CO₂ e.", "tCO2e"), ("tonCO2e", "tCO2e"), ("TCO2e", "tCO2e")])
def test_normalise_unit(raw, norm):
    assert normalise_unit(raw) == norm


def test_change_within_rounding_is_supported():
    figs = {"a": fig("a", 10000), "b": fig("b", 8068)}
    assert assess(change(-19), figs).verdict is Verdict.SUPPORTED


def test_change_outside_rounding_is_contradicted():
    figs = {"a": fig("a", 100), "b": fig("b", 91)}
    a = assess(change(-16), figs)
    assert a.verdict is Verdict.CONTRADICTED
    assert a.results[1].detail["recomputed_pct"] == -9.0


def test_rounding_edge():
    figs = {"a": fig("a", 1000), "b": fig("b", 1205)}
    assert assess(change(21), figs).verdict is Verdict.SUPPORTED
    assert assess(change(20), figs).verdict is Verdict.SUPPORTED
    figs["b"] = fig("b", 1206)
    assert assess(change(20), figs).verdict is Verdict.CONTRADICTED


@pytest.mark.parametrize("field,kwargs", [
    ("unit", {"unit": "tCO2"}),
    ("boundary", {"boundary": "other"}),
    ("scope", {"scopes": ("S1",)}),
    ("scope2 method", {"method": "location"}),
])
def test_k1_mismatch_makes_claim_not_comparable(field, kwargs):
    figs = {"a": fig("a", 100), "b": fig("b", 50, **kwargs)}
    a = assess(change(-50), figs)
    assert a.verdict is Verdict.NOT_COMPARABLE, field
    assert a.results[0].status is RuleStatus.INCONSISTENT


def test_disclosed_recalculation_is_not_comparable_but_sums_are_unaffected():
    old = Figure("a", "a", 100, "tCO2e", frozenset({"S3"}), 2024, "b", SRC, None, "v1")
    new = Figure("b", "b", 120, "tCO2e", frozenset({"S3"}), 2024, "b", SRC, None, "v2")
    same = Claim("c", "", "same", SRC, base="a", current="b", unit="tCO2e", scopes=frozenset({"S3"}))
    a = assess(same, {"a": old, "b": new})
    assert a.verdict is Verdict.NOT_COMPARABLE
    assert "yöntem" in a.results[0].message
    s1 = fig("s1", 10, scopes=("S1",))
    tot = Figure("t", "t", 130, "tCO2e", frozenset({"S1", "S3"}), 2024, "b", SRC, "market", None)
    total = Claim("s", "", "sum", SRC, total="t", parts=("s1", "b"))
    assert assess(total, {"t": tot, "s1": s1, "b": new}).verdict is Verdict.SUPPORTED


def test_claim_without_basis_is_not_comparable():
    figs = {"a": fig("a", 100), "b": fig("b", 70)}
    a = assess(change(-30, unit=None, scopes=None), figs)
    assert a.verdict is Verdict.NOT_COMPARABLE
    assert a.results[0].status is RuleStatus.UNVERIFIABLE


def test_missing_figure_is_insufficient_evidence():
    assert assess(change(-5), {"a": fig("a", 1)}).verdict is Verdict.INSUFFICIENT_EVIDENCE


def test_completion_uses_report_formula():
    assert pct_completion(10000, 8068, 42) == pytest.approx(46.0, abs=0.05)
    assert pct_completion(1000, 1090, 50) == pytest.approx(-18.0, abs=0.01)


def test_sum_and_scope_union():
    figs = {"t": fig("t", 30, scopes=("S1", "S2")), "p1": fig("p1", 10, scopes=("S1",)),
            "p2": fig("p2", 20, scopes=("S2",))}
    c = Claim("s", "", "sum", SRC, total="t", parts=("p1", "p2"))
    assert assess(c, figs).verdict is Verdict.SUPPORTED
    figs["p2"] = fig("p2", 25, scopes=("S2",))
    assert assess(c, figs).verdict is Verdict.CONTRADICTED
    c_missing_scope = Claim("s", "", "sum", SRC, total="t", parts=("p1",))
    figs["t"] = fig("t", 10, scopes=("S1", "S2"))
    assert assess(c_missing_scope, figs).verdict is Verdict.NOT_COMPARABLE


@pytest.mark.parametrize("x, text", [(12345678, "12.345.678"), (7654321.0, "7.654.321"), (12.34, "12,34"), (1234.56, "1.234,56")])
def test_messages_keep_decimals_of_non_whole_values(x, text):
    assert tr_num(x) == text
