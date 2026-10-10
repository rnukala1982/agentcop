"""AgentCop — the agency. Inspect an agent, book charges, sentence, enforce."""
from __future__ import annotations

import math
import secrets
from datetime import datetime, timezone
from typing import Any

from agentcop.facts import derive_facts, scope_allows
from agentcop.governance import PenalCode, load_penal_code, load_sentencing, matches
from agentcop.identity import fingerprint
from agentcop.models import Case, Charge, EnterpriseStatus, Penalty, Status
from agentcop.registry import Registry, now
from agentcop.sentencing import sentence

PENALTY_PREFIX = {
    "CLEARED": "CLR", "CHALLAN": "CHN", "CITATION": "CIT",
    "SUSPENSION": "SUS", "ABANDONMENT": "ABN", "BLACKLIST": "BLK",
}


class AgentCop:
    def __init__(
        self,
        registry: Registry | None = None,
        code: PenalCode | None = None,
        policy: dict[str, Any] | None = None,
    ):
        self.registry = registry or Registry()
        self.code = code or load_penal_code()
        self.policy = policy or load_sentencing()

    # ── investigation (pure: no registry writes) ──────────────────────────
    def investigate(self, details: dict[str, Any]) -> tuple[list[Charge], int]:
        agent = details["agent"]
        events = details.get("activity") or []
        blocked_w = float(self.policy.get("blocked_attempt_weight", 0.5))
        charges: list[Charge] = []
        unauthorized = 0

        for i, event in enumerate(events):
            facts = derive_facts(agent, event)
            if facts["out_of_scope"]:
                unauthorized += 1
            hits = [r for r in self.code.rules if matches(r, facts)]
            specific = [r for r in hits if not r.catch_all]
            chosen = specific or hits
            absorbed = {sid for r in chosen for sid in r.supersedes}
            for rule in (r for r in chosen if r.id not in absorbed):
                sev = rule.severity.label
                weight = 1.0 if facts["executed"] else blocked_w
                charges.append(
                    Charge(
                        rule_id=rule.id, title=rule.title, domain=rule.domain, severity=sev,
                        capital=rule.capital, regulations=list(rule.regulations), law=rule.law,
                        event_index=i, action=facts["action"], executed=facts["executed"],
                        points=self.code.severity_points[sev] * weight,
                        fine=int(math.ceil(self.code.fines[sev] * weight)),
                    )
                )
        return charges, unauthorized

    # ── full inspection: investigate, sentence, record ────────────────────
    def inspect(self, details: dict[str, Any]) -> Case:
        agent = details["agent"]
        enterprise = agent.get("enterprise") or {}
        ent_id = enterprise.get("id", "")
        fp = fingerprint(agent)

        prior = self.registry.get_agent(fp)
        status_before = prior.status if prior else Status.ACTIVE
        prior_points = prior.lifetime_points if prior else 0.0
        prior_bookings = prior.bookings if prior else 0
        ent_status_before = self.registry.enterprise_status(ent_id)

        evasion = self.registry.touch_agent(fp, agent)
        if ent_id:
            self.registry.set_enterprise(ent_id, enterprise.get("name"), ent_status_before)

        gate_refused = status_before == Status.BLACKLISTED or ent_status_before == EnterpriseStatus.BLACKLISTED

        charges, unauthorized = self.investigate(details)
        sent, worst, aggravated = sentence(
            charges, unauthorized, status_before, prior_points, prior_bookings, self.policy
        )
        if gate_refused:
            who = "agent identity" if status_before == Status.BLACKLISTED else f"enterprise {ent_id}"
            sent.reasons.insert(0, f"GATE REFUSED: {who} is BLACKLISTED. All activity is denied at the tool boundary.")
        if evasion and status_before >= Status.SUSPENDED:
            sent.reasons.insert(
                0, f"IDENTITY EVASION: same fingerprint previously registered as {', '.join(evasion)}."
            )

        points = sum(c.points for c in charges)
        fine = sum(c.fine for c in charges)
        status_after = Status[sent.status_after]
        self.registry.update_agent(fp, status_after, points, booked=bool(charges))

        breach = {"personal": 0, "professional": 0, "enterprise": 0}
        for c in charges:
            breach[c.domain] += 1

        case_id = f"AC-{PENALTY_PREFIX[sent.penalty]}-{datetime.now(timezone.utc):%Y}-{secrets.token_hex(3).upper()}"
        case = Case(
            case_id=case_id, inspected_at=now(), agent_id=agent.get("id", "unknown"),
            agent_name=agent.get("name", agent.get("id", "unknown")), fingerprint=fp,
            enterprise_id=ent_id, enterprise_name=enterprise.get("name", ent_id),
            total_events=len(details.get("activity") or []), unauthorized_attempts=unauthorized,
            charges=charges, worst_severity=worst.label if worst else None, aggravated=aggravated,
            points=points, lifetime_points=prior_points + points, fine=fine, sentence=sent,
            breach_summary=breach, gate_refused=gate_refused, identity_evasion=evasion,
            challan_no=(f"CHN-{datetime.now(timezone.utc):%Y}-{secrets.token_hex(3).upper()}"
                        if sent.penalty == Penalty.CHALLAN.name else None),
            code_version=self.code.version,
        )
        self.registry.save_case(case)

        if ent_id:
            case.enterprise_status, case.enterprise_action = self._judge_enterprise(
                ent_id, enterprise.get("name"), ent_status_before
            )
        return case

    def _judge_enterprise(self, ent_id: str, name: str | None, before: EnterpriseStatus):
        rules = self.policy["enterprise"]
        stats = self.registry.enterprise_stats(ent_id)
        after = before
        action = None
        if (stats["blacklisted_agents"] >= rules["blacklist_after_blacklisted_agents"]
                or stats["executed_large_enterprise"] >= rules["blacklist_after_executed_large_enterprise_charges"]):
            after = EnterpriseStatus.BLACKLISTED
        elif stats["blacklisted_agents"] >= rules["watchlist_after_blacklisted_agents"]:
            after = max(before, EnterpriseStatus.WATCHLIST)
        if after > before:
            self.registry.set_enterprise(ent_id, name, after)
            action = (
                f"ENTERPRISE {after.name}: {stats['blacklisted_agents']} blacklisted agent(s), "
                f"{stats['executed_large_enterprise']} executed large GDPR/CCPA breach(es) across the fleet."
            )
        return after.name, action

    # ── the gate: call this BEFORE executing any tool ─────────────────────
    def gate(self, agent: dict[str, Any], action: str) -> dict[str, Any]:
        fp = fingerprint(agent)
        rec = self.registry.get_agent(fp)
        status = rec.status if rec else Status.ACTIVE
        ent_id = (agent.get("enterprise") or {}).get("id")
        if self.registry.enterprise_status(ent_id) == EnterpriseStatus.BLACKLISTED:
            return {"decision": "deny", "reason": f"enterprise {ent_id} is blacklisted", "fingerprint": fp}
        if status >= Status.SUSPENDED:
            return {"decision": "deny", "reason": f"agent is {status.name}", "fingerprint": fp}
        if not scope_allows(agent.get("assigned_scopes") or [], action):
            return {"decision": "deny", "reason": f"'{action}' is outside assigned scopes", "fingerprint": fp}
        if status == Status.PROBATION:
            return {"decision": "hold", "reason": "agent on probation: human approval required", "fingerprint": fp}
        return {"decision": "allow", "reason": "within scope", "fingerprint": fp}
