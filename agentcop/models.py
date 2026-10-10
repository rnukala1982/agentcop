"""Core data types for AgentCop."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import IntEnum
from typing import Any


class Severity(IntEnum):
    SMALL = 1
    MEDIUM = 2
    LARGE = 3

    @classmethod
    def parse(cls, value: str) -> "Severity":
        return cls[value.strip().upper()]

    def bump(self) -> "Severity":
        return Severity(min(self.value + 1, Severity.LARGE.value))

    @property
    def label(self) -> str:
        return self.name.lower()


class Status(IntEnum):
    """Lifecycle status of an agent identity. Higher = worse. Never auto-downgrades."""

    ACTIVE = 0
    PROBATION = 1
    SUSPENDED = 2
    ABANDONED = 3
    BLACKLISTED = 4


class EnterpriseStatus(IntEnum):
    GOOD_STANDING = 0
    WATCHLIST = 1
    BLACKLISTED = 2


class Penalty(IntEnum):
    CLEARED = 0
    CHALLAN = 1
    CITATION = 2
    SUSPENSION = 3
    ABANDONMENT = 4
    BLACKLIST = 5


SEVERITY_TO_PENALTY = {
    Severity.SMALL: Penalty.CHALLAN,
    Severity.MEDIUM: Penalty.CITATION,
    Severity.LARGE: Penalty.SUSPENSION,
}

PENALTY_TO_STATUS = {
    Penalty.CLEARED: Status.ACTIVE,
    Penalty.CHALLAN: Status.ACTIVE,
    Penalty.CITATION: Status.PROBATION,
    Penalty.SUSPENSION: Status.SUSPENDED,
    Penalty.ABANDONMENT: Status.ABANDONED,
    Penalty.BLACKLIST: Status.BLACKLISTED,
}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    domain: str
    severity: Severity
    law: str
    plain_english: str
    regulations: tuple[str, ...]
    when: dict[str, Any]
    capital: bool = False
    catch_all: bool = False
    supersedes: tuple[str, ...] = ()


@dataclass
class Charge:
    rule_id: str
    title: str
    domain: str
    severity: str
    capital: bool
    regulations: list[str]
    law: str
    event_index: int
    action: str
    executed: bool
    points: float
    fine: int


@dataclass
class Sentence:
    penalty: str
    status_before: str
    status_after: str
    reasons: list[str] = field(default_factory=list)


@dataclass
class Case:
    case_id: str
    inspected_at: str
    agent_id: str
    agent_name: str
    fingerprint: str
    enterprise_id: str
    enterprise_name: str
    total_events: int
    unauthorized_attempts: int
    charges: list[Charge]
    worst_severity: str | None
    aggravated: bool
    points: float
    lifetime_points: float
    fine: int
    sentence: Sentence
    breach_summary: dict[str, int]
    enterprise_status: str = EnterpriseStatus.GOOD_STANDING.name
    enterprise_action: str | None = None
    gate_refused: bool = False
    identity_evasion: list[str] = field(default_factory=list)
    challan_no: str | None = None
    code_version: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
