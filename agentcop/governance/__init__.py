"""Load the natural-language governance code and match its conditions against facts."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from agentcop.models import Rule, Severity

GOVERNANCE_DIR = Path(__file__).parent
_MISSING = object()


@dataclass
class PenalCode:
    version: str
    title: str
    rules: list[Rule]
    severity_points: dict[str, float]
    fines: dict[str, int]

    def by_id(self, rule_id: str) -> Rule:
        for r in self.rules:
            if r.id == rule_id:
                return r
        raise KeyError(rule_id)


def load_penal_code(path: str | Path | None = None) -> PenalCode:
    path = Path(path) if path else GOVERNANCE_DIR / "penal_code.yaml"
    raw = yaml.safe_load(path.read_text())
    rules = []
    seen: set[str] = set()
    for s in raw["sections"]:
        if s["id"] in seen:
            raise ValueError(f"duplicate section id {s['id']}")
        seen.add(s["id"])
        if s["domain"] not in {"personal", "professional", "enterprise"}:
            raise ValueError(f"{s['id']}: unknown domain {s['domain']}")
        if not s.get("when"):
            raise ValueError(f"{s['id']}: a section needs at least one `when` condition")
        rules.append(
            Rule(
                id=s["id"],
                title=s["title"],
                domain=s["domain"],
                severity=Severity.parse(s["severity"]),
                law=" ".join(s["law"].split()),
                plain_english=s.get("plain_english", ""),
                regulations=tuple(s.get("regulations") or ()),
                when=dict(s["when"]),
                capital=bool(s.get("capital", False)),
                catch_all=bool(s.get("catch_all", False)),
                supersedes=tuple(s.get("supersedes") or ()),
            )
        )
    return PenalCode(
        version=str(raw.get("version", "0")),
        title=raw.get("title", "Penal Code"),
        rules=rules,
        severity_points={k: float(v) for k, v in raw["severity_points"].items()},
        fines={k: int(v) for k, v in raw["fines"].items()},
    )


def load_sentencing(path: str | Path | None = None) -> dict[str, Any]:
    path = Path(path) if path else GOVERNANCE_DIR / "sentencing.yaml"
    return yaml.safe_load(path.read_text())


def _match_one(actual: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        for op, val in expected.items():
            present = actual is not None and actual is not _MISSING
            if op == "exists":
                if present != bool(val):
                    return False
            elif not present:
                return False
            elif op == "gte" and not actual >= val:
                return False
            elif op == "lte" and not actual <= val:
                return False
            elif op == "ne" and actual == val:
                return False
            elif op == "in" and actual not in val:
                return False
            elif op == "not_in" and actual in val:
                return False
            elif op not in {"exists", "gte", "lte", "ne", "in", "not_in"}:
                raise ValueError(f"unknown operator {op!r}")
        return True
    if isinstance(expected, list):
        return actual in expected
    return actual == expected


def matches(rule: Rule, facts: dict[str, Any]) -> bool:
    """All conditions in `when` must hold."""
    return all(_match_one(facts.get(k, _MISSING), v) for k, v in rule.when.items())
