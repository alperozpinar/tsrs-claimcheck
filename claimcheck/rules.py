"""K1 checks comparability. K3 recalculates the reported quantity."""

from __future__ import annotations

import re

import itertools
from decimal import Decimal

from .model import Assessment, Claim, Figure, Policies, RuleResult, RuleStatus, Verdict

DEFAULT_POLICIES = Policies()

_SUBSCRIPTS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def normalise_unit(unit: str) -> str:
    u = unit.translate(_SUBSCRIPTS).replace(" ", "").replace("-", "").rstrip(".")
    u = re.sub(r"(?i)^ton(?=co2)", "t", u)
    u = re.sub(r"(?i)^tco2(eq|aq|e)", "tCO2e", u)
    u = re.sub(r"(?i)^tco2(?!e)", "tCO2", u)
    return u


def unit_aliases() -> tuple[tuple[str, str], ...]:
    return (
        ("CO²", "CO2"),
        ("(?i)^mton(?=co2)", "t"),
        ("milyon(?=TL)", "mn"),
    )


def normalise_unit_ext(unit: str) -> str:
    u = unit.translate(_SUBSCRIPTS).replace(" ", "")
    for pattern, repl in unit_aliases():
        u = re.sub(pattern, repl, u)
    return normalise_unit(u)


def _unit(unit: str, pol: Policies) -> str:
    return normalise_unit_ext(unit) if pol.units else normalise_unit(unit)


def _scope_label(scopes: frozenset[str]) -> str:
    return "+".join(sorted(scopes)) or "-"


_METHODS = {"market": "pazar bazlı", "location": "lokasyon bazlı"}


def _method(m: str | None) -> str:
    return _METHODS.get(m, m) if m else "belirtilmemiş"


def tr_num(x: float) -> str:
    if abs(x - round(x)) < 0.005:
        return f"{x:,.0f}".replace(",", ".")
    return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def tr_pct(x: float) -> str:
    sign = "-" if x < 0 else "+" if x > 0 else ""
    return f"{sign}%{abs(x):.2f}".replace(".", ",").replace(",00", "")


def k1(claim: Claim, figures: list[Figure], pol: Policies = DEFAULT_POLICIES) -> RuleResult:
    problems: list[str] = []
    unknown: list[str] = []
    first = figures[0]

    for f in figures[1:]:
        if _unit(f.unit, pol) != _unit(first.unit, pol):
            problems.append(f"birim farklı: {first.unit} / {f.unit}")
        if f.scopes != first.scopes:
            problems.append(
                f"kapsam farklı: {_scope_label(first.scopes)} / {_scope_label(f.scopes)}"
            )
        if first.has_scope2 and f.scope2_method != first.scope2_method:
            problems.append(
                f"Kapsam 2 yöntemi farklı: {_method(first.scope2_method)} / {_method(f.scope2_method)}"
            )
        if f.boundary != first.boundary:
            problems.append(f"organizasyonel sınır farklı: {first.boundary} / {f.boundary}")
        if pol.restate and f.method != first.method:
            problems.append(
                f"hesaplama yöntemi farklı: {first.method or 'belirtilmemiş'} / {f.method or 'belirtilmemiş'}"
            )

    if claim.unit is None:
        unknown.append("beyan birimini (mutlak mı, yoğunluk mu) belirtmiyor")
    elif _unit(claim.unit, pol) != _unit(first.unit, pol):
        problems.append(f"beyanın birimi {claim.unit}, karşılaştırılan veri {first.unit}")
    if claim.scopes is None:
        unknown.append("beyan hangi emisyon kapsamını kastettiğini belirtmiyor")
    elif claim.scopes != first.scopes:
        problems.append(
            f"beyanın kapsamı {_scope_label(claim.scopes)}, veri {_scope_label(first.scopes)}"
        )

    detail = {"figures": [f.id for f in figures]}
    if pol.units:
        detail.update(policy="P-UNITS", units=sorted({_unit(f.unit, pol) for f in figures}))
    if problems:
        return RuleResult("K1", RuleStatus.INCONSISTENT, "; ".join(problems), detail)
    if unknown:
        return RuleResult("K1", RuleStatus.UNVERIFIABLE, "; ".join(unknown), detail)
    return RuleResult(
        "K1",
        RuleStatus.CONSISTENT,
        f"birim {first.unit}, kapsam {_scope_label(first.scopes)}, sınır {first.boundary} eşleşiyor",
        detail,
    )


def k1_sum(claim: Claim, total: Figure, parts: list[Figure], pol: Policies = DEFAULT_POLICIES) -> RuleResult:
    problems: list[str] = []
    for p in parts:
        if _unit(p.unit, pol) != _unit(total.unit, pol):
            problems.append(f"birim farklı: {total.unit} / {p.unit} ({p.label})")
        if p.boundary != total.boundary:
            problems.append(f"organizasyonel sınır farklı: {total.boundary} / {p.boundary} ({p.label})")
        if p.has_scope2 and p.scope2_method != total.scope2_method:
            problems.append(
                f"Kapsam 2 yöntemi farklı: {_method(total.scope2_method)} / {_method(p.scope2_method)} ({p.label})"
            )
    covered = frozenset().union(*(p.scopes for p in parts))
    if covered != total.scopes:
        problems.append(
            f"bileşenler {_scope_label(covered)} kapsıyor, toplam {_scope_label(total.scopes)}"
        )
    detail = {"figures": [total.id, *(p.id for p in parts)]}
    if pol.units:
        detail.update(policy="P-UNITS", units=sorted({_unit(f.unit, pol) for f in (total, *parts)}))
    if problems:
        return RuleResult("K1", RuleStatus.INCONSISTENT, "; ".join(problems), detail)
    return RuleResult(
        "K1",
        RuleStatus.CONSISTENT,
        f"birim {total.unit}, bileşenler {_scope_label(total.scopes)} kapsamını tamamlıyor",
        detail,
    )


def pct_change(base: float, current: float) -> float:
    return (current - base) / base * 100.0


def pct_completion(base: float, current: float, target_pct: float) -> float:
    target_value = base * (1.0 - target_pct / 100.0)
    return (current - base) / (target_value - base) * 100.0


def _within_rounding(recomputed: float, stated: float, precision: float) -> bool:
    return abs(recomputed - stated) <= precision / 2.0 + 1e-9


def _printed_step(f: Figure) -> float:
    if f.input_precision is not None:
        return f.input_precision
    d = Decimal(repr(float(f.value)))
    if d == d.to_integral_value():
        return 1.0
    return 10.0 ** d.normalize().as_tuple().exponent


def _same_tolerance(a: Figure, b: Figure, pol: Policies) -> tuple[float, dict]:
    if pol.same_mode == "relative":
        tol = pol.same_rel_tol * max(abs(a.value), abs(b.value))
        if pol.same_abs_cap is not None:
            tol = min(tol, pol.same_abs_cap)
        return tol, {"policy": "P-SAMETOL", "mode": "relative", "rel_tol": pol.same_rel_tol,
                     "abs_cap": pol.same_abs_cap, "tolerance": tol}
    if pol.same_mode == "precision":
        steps = [_printed_step(a), _printed_step(b)]
        tol = max(steps) / 2.0
        return tol, {"policy": "P-SAMETOL", "mode": "precision", "printed_step": steps, "tolerance": tol}
    raise ValueError(f"P-SAMETOL mode {pol.same_mode!r}")


def k3_same(claim: Claim, a: Figure, b: Figure, pol: Policies = DEFAULT_POLICIES) -> RuleResult:
    diff = b.value - a.value

    pct = round(pct_change(a.value, b.value), 2) if a.value else None
    detail = {"base": a.value, "current": b.value, "recomputed_pct": pct}
    text = f"{tr_num(a.value)} / {tr_num(b.value)}"
    changed = f"değer değişmiş: {text}" + (f" ({tr_pct(pct)})" if pct is not None else "")
    if pol.same_tol:
        tol, extra = _same_tolerance(a, b, pol)
        detail.update(extra)
        note = f" (P-SAMETOL {extra['mode']}: tolerans {tol:.6g})"
        if abs(diff) <= tol + 1e-12 * max(1.0, abs(a.value), abs(b.value)):
            return RuleResult("K3", RuleStatus.CONSISTENT, f"aynı değer: {text}{note}", detail)
        return RuleResult("K3", RuleStatus.INCONSISTENT, changed + note, detail)

    if abs(diff) <= 0.5:
        return RuleResult("K3", RuleStatus.CONSISTENT, f"aynı değer: {text}", detail)
    return RuleResult("K3", RuleStatus.INCONSISTENT, changed, detail)


def _precision(f: Figure, pol: Policies) -> float | None:
    if f.input_precision is not None:
        return f.input_precision
    if not pol.round_infer:
        return None
    text = repr(float(f.value))
    decimals = 0 if text.endswith(".0") else len(text.split(".")[1])
    return 10.0 ** -decimals


def pct_range(claim: Claim, base: Figure, current: Figure, pb: float, pc: float) -> tuple[float, float]:
    vals = []
    for b, c in itertools.product((base.value - pb / 2, base.value + pb / 2),
                                  (current.value - pc / 2, current.value + pc / 2)):
        vals.append(pct_change(b, c) if claim.kind == "change" else pct_completion(b, c, claim.target_pct))
    return min(vals), max(vals)


def k3(claim: Claim, base: Figure, current: Figure, pol: Policies = DEFAULT_POLICIES) -> RuleResult:
    if claim.kind == "same":
        return k3_same(claim, base, current, pol)
    if claim.stated_pct is None:
        return RuleResult("K3", RuleStatus.UNVERIFIABLE, "beyanda yüzde yok")
    if base.value == 0:
        return RuleResult("K3", RuleStatus.UNVERIFIABLE, "taban değer 0: yüzde yeniden hesaplanamaz")
    if claim.kind == "change":
        recomputed = pct_change(base.value, current.value)
        what = "değişim"
    elif claim.kind == "completion":
        if claim.target_pct is None:
            return RuleResult("K3", RuleStatus.UNVERIFIABLE, "hedef yüzdesi verilmemiş")
        if claim.target_pct == 0:
            return RuleResult("K3", RuleStatus.UNVERIFIABLE, "hedef yüzdesi 0: hedefe ulaşma oranı hesaplanamaz")
        recomputed = pct_completion(base.value, current.value, claim.target_pct)
        what = f"hedefe ulaşma (hedef %{claim.target_pct:g} azaltım)"
    else:
        raise ValueError(f"K3 does not apply to kind {claim.kind!r}")

    detail = {
        "base": base.value,
        "current": current.value,
        "recomputed_pct": round(recomputed, 2),
        "stated_pct": claim.stated_pct,
    }
    text = f"{what}: hesaplanan {tr_pct(recomputed)}, beyan edilen {tr_pct(claim.stated_pct)}"
    if _within_rounding(recomputed, claim.stated_pct, claim.stated_precision):
        return RuleResult("K3", RuleStatus.CONSISTENT, text + " (yuvarlama içinde)", detail)
    pb, pc = _precision(base, pol), _precision(current, pol)
    if pol.round and pb is not None and pc is not None:
        lo, hi = pct_range(claim, base, current, pb, pc)
        half = claim.stated_precision / 2.0
        detail.update({"policy": "P-ROUND", "input_precision": [pb, pc],
                       "range_pct": [round(lo, 2), round(hi, 2)]})
        rng = f"girdi yuvarlamasıyla olası aralık {tr_pct(lo)} ile {tr_pct(hi)}"
        if claim.stated_pct + half >= lo - 1e-9 and claim.stated_pct - half <= hi + 1e-9:
            return RuleResult("K3", RuleStatus.CONSISTENT, f"{text}; {rng} (P-ROUND: aralık içinde)", detail)
        return RuleResult("K3", RuleStatus.INCONSISTENT, f"{text}; {rng} (P-ROUND: aralık dışında)", detail)
    return RuleResult("K3", RuleStatus.INCONSISTENT, text + " (yuvarlamayla açıklanamaz)", detail)


def k3_sum(claim: Claim, total: Figure, parts: list[Figure], pol: Policies = DEFAULT_POLICIES) -> RuleResult:
    s = sum(p.value for p in parts)

    tolerance = 0.5 * (len(parts) + 1)
    detail = {"sum_of_parts": s, "stated_total": total.value, "tolerance": tolerance}
    text = f"bileşenlerin toplamı {tr_num(s)}, beyan edilen toplam {tr_num(total.value)}"
    if pol.sum_tol:
        steps = [_printed_step(f) for f in (total, *parts)]
        tolerance = sum(steps) / 2.0
        eps = 1e-12 * max(1.0, abs(s), abs(total.value))
        detail.update({"tolerance": tolerance, "policy": "P-SUMTOL", "printed_step": steps})
        text += f" (P-SUMTOL: tolerans {tolerance:.6g})"
        if abs(s - total.value) <= tolerance + eps:
            return RuleResult("K3", RuleStatus.CONSISTENT, text, detail)
        return RuleResult("K3", RuleStatus.INCONSISTENT, text, detail)
    if abs(s - total.value) <= tolerance:
        return RuleResult("K3", RuleStatus.CONSISTENT, text, detail)
    return RuleResult("K3", RuleStatus.INCONSISTENT, text, detail)


def assess(claim: Claim, figures: dict[str, Figure], pol: Policies = DEFAULT_POLICIES) -> Assessment | None:
    if claim.kind == "target":
        if not pol.target:
            return None
        return Assessment(
            claim,
            Verdict.INSUFFICIENT_EVIDENCE,
            [],
            "İleriye dönük hedef: yeniden hesaplanacak gerçekleşme yok. Doğrulamak için kamuya "
            "açık strateji belgesi ve sonraki dönem verisi gerekir.",
        )

    ids = [claim.total, *claim.parts] if claim.kind == "sum" else [claim.base, claim.current]
    missing = [i for i in ids if i is None or i not in figures]
    if missing:
        return Assessment(
            claim,
            Verdict.INSUFFICIENT_EVIDENCE,
            [],
            f"Karşılaştırma için gereken veri bulunamadı: {', '.join(str(m) for m in missing)}",
        )
    figs = [figures[i] for i in ids]

    if claim.kind == "sum":
        r1 = k1_sum(claim, figs[0], figs[1:], pol)
        r3 = k3_sum(claim, figs[0], figs[1:], pol)
    else:
        r1 = k1(claim, figs, pol)
        r3 = k3(claim, figs[0], figs[1], pol)
    results = [r1, r3]

    if r1.status is not RuleStatus.CONSISTENT:
        return Assessment(
            claim,
            Verdict.NOT_COMPARABLE,
            results,
            f"K1: {r1.message}. Aritmetik bu haliyle hüküm için kullanılamaz.",
        )
    if r3.status is RuleStatus.INCONSISTENT:
        return Assessment(claim, Verdict.CONTRADICTED, results, f"K3: {r3.message}")
    if r3.status is RuleStatus.UNVERIFIABLE:
        return Assessment(claim, Verdict.INSUFFICIENT_EVIDENCE, results, f"K3: {r3.message}")
    return Assessment(claim, Verdict.SUPPORTED, results, f"K1 ve K3 tutarlı. {r3.message}")
