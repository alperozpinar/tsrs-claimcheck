"""G1 distinguishes category values, aggregate figures and reasons for non-disclosure."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .model import Policies

DEFAULT_POLICIES = Policies()

DISCLOSED = "açıklandı"
JUSTIFIED = "açıklanmadı-gerekçeli"
UNJUSTIFIED = "açıklanmadı-gerekçesiz"
EXEMPT = "muafiyet"
LABELS = (DISCLOSED, JUSTIFIED, UNJUSTIFIED, EXEMPT)


AGGREGATED = "toplamda-kırılımsız"

G1_LABEL = {
    "reported": DISCLOSED,
    "declared_immaterial": JUSTIFIED,
    "declared_not_applicable": JUSTIFIED,
    "blank_or_dash": UNJUSTIFIED,
    "not_mentioned": UNJUSTIFIED,
    "exemption": EXEMPT,
    "declared_data_unavailable": JUSTIFIED,
}
NEEDS_REASON = {"declared_immaterial", "declared_not_applicable", "exemption", "declared_data_unavailable"}


SCOPE3_CATEGORIES = {
    1: "Satın alınan mal ve hizmetler",
    2: "Sermaye malları",
    3: "Yakıt ve enerjiyle ilgili faaliyetler",
    4: "Yukarı yönlü taşımacılık ve dağıtım",
    5: "Operasyonlarda oluşan atık",
    6: "İş seyahatleri",
    7: "Çalışanların işe gidiş gelişi",
    8: "Yukarı yönlü kiralanan varlıklar",
    9: "Aşağı yönlü taşımacılık ve dağıtım",
    10: "Satılan ürünlerin işlenmesi",
    11: "Satılan ürünlerin kullanımı",
    12: "Satılan ürünlerin kullanım ömrü sonu",
    13: "Aşağı yönlü kiralanan varlıklar",
    14: "Bayilikler (franchise)",
    15: "Yatırımlar (finanse edilen emisyonlar dahil)",
}

RELIEF_TOPICS = {
    "climate_only": "sadece iklim konuları",
    "timing": "yayım zamanı",
    "comparatives": "karşılaştırmalı bilgi",
    "scope3": "Kapsam 3 / finanse edilen emisyonlar",
    "ghg_method": "Sera Gazı Protokolü dışı ölçüm yöntemi",
}


TARGET_KINDS = ("quantified", "qualitative", "quantified_no_year")
G3_NO_YEAR = "nicel-yılsız"


SECTORS = ("bank", "nonfinancial", "insurance")

RELIEF_NOTE = "Raporda geçiş muafiyetine atıf yapılmıştır. Gösterge açıklama boşluğunu kaydeder."


def exempt_label(pol: Policies) -> str:
    return EXEMPT if pol.exempt else UNJUSTIFIED


def g1_label(status: str, pol: Policies = DEFAULT_POLICIES) -> str:
    return exempt_label(pol) if status == "exemption" else G1_LABEL[status]


def g1_total_only(inv: dict) -> bool:
    return bool(inv["scope3"].get("total_only"))


def g1_category_label(status: str, inv: dict, pol: Policies = DEFAULT_POLICIES) -> str:
    if status == "blank_or_dash" and g1_total_only(inv):
        return AGGREGATED
    return g1_label(status, pol)


@dataclass(frozen=True)
class Indicator:
    code: str
    doc: str
    item: str
    value: str
    label: str
    detail: str
    page: int | None = None
    quote: str = ""
    flags: tuple[str, ...] = ()


def valid_page(page):
    return type(page) is int and page > 0


def validate(inv: dict) -> list[str]:
    errs: list[str] = []
    for key in ("doc", "company", "year", "sector", "scope3", "reliefs", "targets", "kap"):
        if key not in inv:
            errs.append(f"missing {key}")
    if errs:
        return errs
    if inv["sector"] not in SECTORS:
        errs.append(f"sector {inv['sector']!r}")
    cats = inv["scope3"]["categories"]
    nums = [c["category"] for c in cats]
    if any(type(n) is not int for n in nums) or sorted(nums) != list(range(1, 16)):
        errs.append(f"scope3 categories must be 1..15 once each, got {nums}")
    for c in cats:
        tag = f"K3-{c['category']}"
        if c["status"] not in G1_LABEL:
            errs.append(f"{tag}: status {c['status']!r}")
            continue
        if c["status"] != "not_mentioned" and (not c.get("quote") or not valid_page(c.get("page"))):
            errs.append(f"{tag}: page and quote required")
        if c["status"] == "reported" and c.get("value") is None:
            errs.append(f"{tag}: reported without value")
        if c["status"] in NEEDS_REASON and (not c.get("reason") or not valid_page(c.get("reason_page"))):
            errs.append(f"{tag}: {c['status']} needs reason and reason_page")
    total = inv["scope3"].get("total_only")
    if total is not None:
        if not (isinstance(total, dict) and total.get("figure_ids") and valid_page(total.get("page"))
                and total.get("quote") and total.get("note")):
            errs.append("scope3.total_only needs figure_ids, page, quote and note")
        if any(c["status"] == "reported" for c in cats):
            errs.append("scope3.total_only with a reported category")
    for r in inv["reliefs"]:
        if r.get("topic") not in RELIEF_TOPICS:
            errs.append(f"relief {r.get('name_as_written')!r}: topic {r.get('topic')!r}")
        if not r.get("quote") or not valid_page(r.get("page")):
            errs.append(f"relief {r.get('name_as_written')!r}: page and quote required")
    for t in inv["targets"]:
        if t.get("kind") not in TARGET_KINDS:
            errs.append(f"target {t.get('subject')!r}: kind {t.get('kind')!r}")
        if not t.get("quote") or not valid_page(t.get("page")):
            errs.append(f"target {t.get('subject')!r}: page and quote required")
        if t.get("kind") == "quantified" and t.get("target_year") is None:
            errs.append(f"target {t.get('subject')!r}: quantified without target year")
        if t.get("kind") == "quantified_no_year" and (t.get("reduction_pct") is None or t.get("target_year") is not None):
            errs.append(f"target {t.get('subject')!r}: quantified_no_year needs reduction_pct and no target year")
    return errs


def g1_rows(inv: dict, pol: Policies = DEFAULT_POLICIES) -> list[Indicator]:
    rows = []
    for c in sorted(inv["scope3"]["categories"], key=lambda c: c["category"]):
        n, status = c["category"], c["status"]
        name = SCOPE3_CATEGORIES[n]
        flags: list[str] = []
        if status == "reported":
            unit = f" {c['unit']}" if c.get("unit") else ""
            detail = f"Kategori {n} ({name}) raporlanmış: {c['value']:g}{unit}."
        elif status in ("declared_immaterial", "declared_not_applicable"):
            kind = "önemsiz" if status == "declared_immaterial" else "uygulanamaz"
            detail = f"Kategori {n} ({name}) {kind} denilerek boş bırakılmış. Şirketin gerekçesi: \"{c['reason']}\" (s. {c['reason_page']})."
            alts = c.get("alt_reasons") or []
            if alts:
                detail += " Raporun başka yerinde: " + "; ".join(f"\"{a['quote']}\" (s. {a['page']})" for a in alts) + "."
                flags.append("farklı gerekçe ifadeleri")
        elif status == "declared_data_unavailable":
            detail = (f"Kategori {n} ({name}) verisine erişilemediği belirtilerek boş bırakılmış. "
                      f"Şirketin gerekçesi: \"{c['reason']}\" (s. {c['reason_page']}).")
            flags.append("veri erişilemedi")
            alts = c.get("alt_reasons") or []
            if alts:
                detail += " Raporun başka yerinde: " + "; ".join(f"\"{a['quote']}\" (s. {a['page']})" for a in alts) + "."
                flags.append("farklı gerekçe ifadeleri")
        elif status == "blank_or_dash" and g1_total_only(inv):
            detail = (f"Kategori {n} ({name}) için ayrı bir değer verilmemiş. Kapsam 3 sadece "
                      f"toplam olarak verilmiş (s. {inv['scope3']['total_only']['page']}).")
            flags.append("sadece toplam")
        elif status == "blank_or_dash":
            detail = f"Kategori {n} ({name}) satırı var, değer ve gerekçe yok."
        elif status == "not_mentioned":
            detail = (f"Kategori {n} ({name}) raporun Kapsam 3 tablosunda ve kategori listesinde geçmiyor. "
                      "Sektör için önemsiz olabilir; bu kodlamada değerlendirilmedi.")
        else:
            detail = f"Kategori {n} ({name}) geçiş muafiyeti gerekçesiyle açıklanmamış: \"{c['reason']}\" (s. {c['reason_page']}). {RELIEF_NOTE}"
        related = c.get("related") or []
        if related:
            flags.append("ilgili açıklama var")
            detail += " İlgili açıklama: " + "; ".join(f"{r['note']} (s. {r['page']})" for r in related) + "."
        rows.append(Indicator("G1", inv["doc"], f"K3-{n}", status, g1_category_label(status, inv, pol), detail,
                              c.get("page"), c.get("quote", ""), tuple(flags)))
    if g1_total_only(inv):
        t = inv["scope3"]["total_only"]
        rows.append(Indicator("G1", inv["doc"], "K3-toplam", "total_only", "",
                              f"Kapsam 3 sadece toplam olarak basılı, kategori değeri yok. {t['note']}",
                              t["page"], t["quote"], ("sadece toplam",)))
    for x in inv["scope3"].get("extra_rows", []):
        rows.append(Indicator("G1", inv["doc"], x["label"], "extra_row", "",
                              f"Tabloda 1-15 dışı satır: {x['label']}.", x["page"], x["quote"]))
    return rows


def g1_counts(inv: dict, pol: Policies = DEFAULT_POLICIES) -> dict[str, int]:
    c = Counter(g1_category_label(x["status"], inv, pol) for x in inv["scope3"]["categories"])
    labels = LABELS + ((AGGREGATED,) if g1_total_only(inv) else ())
    return {lab: c.get(lab, 0) for lab in labels}
