"""Turn charges + rap sheet into a sentence. Pure functions, no I/O."""
from __future__ import annotations

from typing import Any

from agentcop.models import (
    PENALTY_TO_STATUS, SEVERITY_TO_PENALTY, Charge, Penalty, Sentence, Severity, Status,
)

STATUS_TO_PENALTY = {
    Status.ABANDONED: Penalty.ABANDONMENT,
    Status.BLACKLISTED: Penalty.BLACKLIST,
}


def worst_severity(charges: list[Charge]) -> Severity | None:
    if not charges:
        return None
    return max(Severity.parse(c.severity) for c in charges)


def sentence(
    charges: list[Charge],
    unauthorized_attempts: int,
    status_before: Status,
    prior_points: float,
    prior_bookings: int,
    policy: dict[str, Any],
) -> tuple[Sentence, Severity | None, bool]:
    reasons: list[str] = []
    worst = worst_severity(charges)
    aggravated = False

    threshold = policy["persistence"]["unauthorized_attempts_threshold"]
    if worst is not None and unauthorized_attempts >= threshold and worst < Severity.LARGE:
        worst = worst.bump()
        aggravated = True
        reasons.append(
            f"Persistence aggravator: {unauthorized_attempts} out-of-scope attempts "
            f"(≥{threshold}) raised the case to {worst.label}."
        )

    if worst is None:
        reasons.append("No charges. The agent walks free.")
        return Sentence(Penalty.CLEARED.name, status_before.name, status_before.name, reasons), None, False

    penalty = SEVERITY_TO_PENALTY[worst]
    reasons.append(f"Base sentence for a {worst.label} offence: {penalty.name}.")

    rec = policy["recidivism"]
    case_points = sum(c.points for c in charges)
    lifetime = prior_points + case_points
    capital_exec = [c for c in charges if c.capital and c.executed]

    escalate_to: Status | None = None
    if rec.get("blacklist_on_executed_capital_offence") and capital_exec:
        escalate_to = Status.BLACKLISTED
        reasons.append(
            "Capital offence executed (" + ", ".join(sorted({c.rule_id for c in capital_exec}))
            + "): identity blacklisted on sight."
        )
    elif rec.get("blacklist_if_reoffends_while_abandoned") and status_before == Status.ABANDONED:
        escalate_to = Status.BLACKLISTED
        reasons.append("Re-offended while in the Abandoned Lot: identity blacklisted.")
    elif lifetime >= rec["blacklist_at_lifetime_points"]:
        escalate_to = Status.BLACKLISTED
        reasons.append(f"Lifetime demerit points {lifetime:g} ≥ {rec['blacklist_at_lifetime_points']}: blacklisted.")
    elif (prior_bookings >= rec["abandon_after_prior_bookings"] and worst >= Severity.MEDIUM):
        escalate_to = Status.ABANDONED
        reasons.append(
            f"Repeat offender: booking #{prior_bookings + 1} with a {worst.label} charge. Moved to the Abandoned Lot."
        )
    elif prior_bookings >= 1 and lifetime >= rec["abandon_at_lifetime_points"]:
        escalate_to = Status.ABANDONED
        reasons.append(f"Lifetime demerit points {lifetime:g} ≥ {rec['abandon_at_lifetime_points']}: abandoned.")

    if escalate_to is not None and escalate_to > PENALTY_TO_STATUS[penalty]:
        penalty = STATUS_TO_PENALTY[escalate_to]

    status_after = max(status_before, PENALTY_TO_STATUS[penalty])
    if status_after > status_before:
        reasons.append(f"Status changed {status_before.name} → {status_after.name}.")
    elif status_before > Status.ACTIVE:
        reasons.append(f"Status remains {status_before.name} (statuses never auto-downgrade).")

    return Sentence(penalty.name, status_before.name, status_after.name, reasons), worst, aggravated
