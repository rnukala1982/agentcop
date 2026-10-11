"""Load the natural-language governance code and match its conditions against facts."""
from __future__ import annotations

import re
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


PACKS_DIR = GOVERNANCE_DIR.parent / "packs"


def _parse_sections(raw_sections: list[dict[str, Any]], seen: set[str], origin: str) -> list[Rule]:
    rules = []
    for s in raw_sections:
        if s["id"] in seen:
            raise ValueError(f"{origin}: duplicate section id {s['id']}")
        seen.add(s["id"])
        if s["domain"] not in {"personal", "privacy"}:
            raise ValueError(f"{origin} {s['id']}: unknown domain {s['domain']}")
        if not s.get("when"):
            raise ValueError(f"{origin} {s['id']}: a section needs at least one `when` condition")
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
    return rules


def _pack_path(name_or_path: str) -> Path:
    p = Path(name_or_path)
    if p.suffix in {".yaml", ".yml"} and p.is_file():
        return p
    candidate = PACKS_DIR / f"{name_or_path}.yaml"
    if candidate.is_file():
        return candidate
    raise SystemExit(f"agentcop: unknown rule pack {name_or_path!r} (try `agentcop packs`)")


def list_packs() -> dict[str, dict[str, Any]]:
    out = {}
    for f in sorted(PACKS_DIR.glob("*.yaml")):
        raw = yaml.safe_load(f.read_text())
        out[f.stem] = {"title": raw.get("title", f.stem), "version": str(raw.get("version", "0")),
                       "sections": raw.get("sections") or []}
    return out


def load_penal_code(path: str | Path | None = None, packs: list[str] | None = None) -> PenalCode:
    path = Path(path) if path else GOVERNANCE_DIR / "penal_code.yaml"
    raw = yaml.safe_load(path.read_text())
    seen: set[str] = set()
    rules = _parse_sections(raw["sections"], seen, path.name)
    title = raw.get("title", "Penal Code")
    for pack in packs or []:
        pp = _pack_path(pack)
        praw = yaml.safe_load(pp.read_text())
        rules += _parse_sections(praw.get("sections") or [], seen, pp.name)
        title += f" + {praw.get('title', pp.stem)}"
    return PenalCode(
        version=str(raw.get("version", "0")),
        title=title,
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
            elif op == "contains" and val not in actual:
                return False
            elif op == "matches" and not re.search(str(val), str(actual), re.IGNORECASE):
                return False
            elif op not in {"exists", "gte", "lte", "ne", "in", "not_in", "contains", "matches"}:
                raise ValueError(f"unknown operator {op!r}")
        return True
    if isinstance(expected, list):
        return actual in expected
    return actual == expected


def matches(rule: Rule, facts: dict[str, Any]) -> bool:
    """All conditions in `when` must hold."""
    return all(_match_one(facts.get(k, _MISSING), v) for k, v in rule.when.items())
