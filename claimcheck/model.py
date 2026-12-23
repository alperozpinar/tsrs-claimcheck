"""Records for the reported figures, claims and results of the comparison."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RuleStatus(str, Enum):
    CONSISTENT = "consistent"
    INCONSISTENT = "inconsistent"
    UNVERIFIABLE = "unverifiable"


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NOT_COMPARABLE = "not_comparable"


@dataclass(frozen=True)
class Source:
    doc: str
    page: int
    note: str = ""


@dataclass(frozen=True)
class Figure:
    id: str
    label: str
    value: float
    unit: str
    scopes: frozenset[str]
    year: int
    boundary: str
    source: Source
    scope2_method: str | None = None
    method: str | None = None
    input_precision: float | None = None

    @property
    def has_scope2(self) -> bool:
        return "S2" in self.scopes


@dataclass(frozen=True)
class Claim:
    id: str
    text: str
    kind: str
    source: Source
    base: str | None = None
    current: str | None = None
    stated_pct: float | None = None
    target_pct: float | None = None
    total: str | None = None
    parts: tuple[str, ...] = ()
    stated_precision: float = 1.0

    unit: str | None = None
    scopes: frozenset[str] | None = None
    note: str = ""


@dataclass
class RuleResult:
    rule: str
    status: RuleStatus
    message: str
    detail: dict = field(default_factory=dict)
    version: str = ""


@dataclass(frozen=True)
class Policies:
    restate: bool = True
    target: bool = True
    exempt: bool = True
    round: bool = False
    round_infer: bool = False
    same_tol: bool = False
    same_mode: str = "relative"
    same_rel_tol: float | None = None
    same_abs_cap: float | None = None
    sum_tol: bool = False
    units: bool = False
    g3_year: bool = False
    implied: bool = False


@dataclass
class Assessment:
    claim: Claim
    verdict: Verdict
    results: list[RuleResult]
    reason: str
