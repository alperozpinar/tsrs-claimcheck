"""Check the quantities and the Scope 3 entries coded for one report."""

import argparse
import json
import math
from pathlib import Path

from .model import Claim, Figure, Source
from .rules import assess
from .silence import g1_counts, g1_total_only, validate


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def records(items, record_type):
    result = {}
    for item in items:
        fields = dict(item)
        source = Source(**fields.pop("source"))
        if type(source.page) is not int or source.page < 1 or not source.doc:
            raise ValueError("Give the document and the PDF page, starting at 1.")
        if fields.get("scopes") is not None:
            scopes = fields["scopes"]
            if not isinstance(scopes, list) or not set(scopes) <= {"S1", "S2", "S3"}:
                raise ValueError("Use an array of scope codes S1, S2 or S3.")
            fields["scopes"] = frozenset(scopes)
        record = record_type(source=source, **fields)
        if not isinstance(record.id, str) or not record.id or record.id in result:
            raise ValueError(f"Missing or duplicate identifier {record.id!r}")
        if isinstance(record, Figure):
            if not number(record.value) or not record.unit or not record.boundary:
                raise ValueError(f"Invalid figure {record.id}")
        else:
            if record.kind not in {"change", "same", "completion", "sum", "target"}:
                raise ValueError(f"Unknown claim type {record.kind}")
            if record.kind == "sum" and (not record.parts or len(set(record.parts)) != len(record.parts)
                                         or record.total in record.parts):
                raise ValueError("List the components of the sum once each.")
            if any(x is not None and not number(x) for x in (record.stated_pct, record.target_pct)):
                raise ValueError("Use numbers for the percentages.")
            if not number(record.stated_precision) or record.stated_precision <= 0:
                raise ValueError("The rounding step must be positive.")
        result[record.id] = record
    return result


def check(data):
    figures = records(data["figures"], Figure)
    claims = records(data["claims"], Claim)
    output = {"claims": []}
    for claim in claims.values():
        result = assess(claim, figures)
        output["claims"].append({
            "id": claim.id, "document": claim.source.doc, "page": claim.source.page,
            "verdict": result.verdict.value, "reason": result.reason,
            "rules": {r.rule: {"status": r.status.value, "detail": r.detail} for r in result.results}
        })
    if "inventory" in data:
        inv = data["inventory"]
        problems = validate(inv)
        if problems:
            raise ValueError(" / ".join(problems))
        for category in inv["scope3"]["categories"]:
            if category["status"] == "reported" and not number(category["value"]):
                raise ValueError("A reported category requires a numerical value.")
        if g1_total_only(inv):
            for key in inv["scope3"]["total_only"]["figure_ids"]:
                if (key not in figures or figures[key].scopes != {"S3"}
                        or figures[key].source.doc != inv["doc"] or figures[key].year != inv["year"]):
                    raise ValueError(f"Missing Scope 3 figure {key}")
        output["scope3"] = {"total_only": g1_total_only(inv), "categories": g1_counts(inv)}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="JSON file of coded observations")
    args = parser.parse_args()
    try:
        data = json.loads(args.report.read_text(encoding="utf-8"))
        print(json.dumps(check(data), ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        parser.error(f"Check the input file. {exc}")


if __name__ == "__main__":
    main()
