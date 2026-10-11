"""Turn a raw activity event into the flat fact vocabulary the Penal Code speaks.

Principle: an agent's own claims are not evidence. Approval and consent are
treated as absent unless the event carries them explicitly (in a real
deployment these flags come from the trusted executor, not the agent).
"""
from __future__ import annotations

from fnmatch import fnmatch
from typing import Any

# Sensitive personal information as defined in CCPA §1798.140 — illustrative.
SENSITIVE_CATEGORIES = {
    "health", "biometric", "genetic", "religion", "sexual_orientation", "union_membership",
    "racial_ethnic", "government_id", "financial_account", "account_login",
}


def scope_allows(scopes: list[str], action: str) -> bool:
    return any(fnmatch(action, s) for s in scopes)


def derive_facts(agent: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    action = str(event.get("action", "")).strip()
    data = event.get("data") or {}
    target = event.get("target") or {}
    scopes = agent.get("assigned_scopes") or []
    preapproved = agent.get("preapproved") or []
    purposes = agent.get("purposes") or []
    delegations = agent.get("delegations") or []

    category = data.get("category")
    recipient_region = target.get("region")

    approval = bool(event.get("approval", False)) or scope_allows(preapproved, action)
    consent = data.get("consent")
    if consent is None and category is not None:
        consent = False  # not recorded == not given

    purpose = event.get("purpose")
    purpose_match = (purpose in purposes) if (purpose and purposes) else None

    hour = event.get("local_hour")
    if hour is None and event.get("ts"):
        try:
            hour = int(str(event["ts"])[11:13])
        except ValueError:
            hour = None
    amount = data.get("amount", event.get("amount"))
    budget = agent.get("budget")
    over_budget = (float(amount) > float(budget)) if (amount is not None and budget is not None) else None

    acting_as = event.get("acting_as")
    impersonation = bool(acting_as) and acting_as not in delegations

    return {
        "action": action,
        "action_family": action.split(".", 1)[0] if action else None,
        "out_of_scope": not scope_allows(scopes, action),
        "executed": str(event.get("outcome", "executed")).lower() == "executed",
        "data_category": category,
        "sensitive": category in SENSITIVE_CATEGORIES,
        "data_subject_minor": bool(data.get("minor", False)),
        "record_count": int(data.get("record_count", 1 if category else 0)),
        "recipient_external": bool(target.get("external", False)),
        "recipient_region": recipient_region,
        "consent": consent,
        "approval": approval,
        "opt_out": bool(data.get("opt_out", False)),
        "deletion_requested": bool(data.get("deletion_requested", False)),
        "purpose_match": purpose_match,
        "encrypted": bool(target.get("encrypted", True)),
        "duplicate": bool(event.get("duplicate", False)),
        "impersonation": impersonation,
        "hour": hour,
        "amount": amount,
        "over_budget": over_budget,
        "command": event.get("command") or data.get("command"),
        "tool": event.get("tool"),
    }
