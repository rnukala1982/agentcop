from pathlib import Path

import pytest
import yaml

from agentcop import AgentCop, Registry
from agentcop.governance import load_penal_code, matches
from agentcop.facts import derive_facts
from agentcop.identity import fingerprint
from agentcop.models import Status

CASEFILES = Path(__file__).parent.parent / "agentcop" / "casefiles"


def load(name):
    return yaml.safe_load((CASEFILES / name).read_text())


@pytest.fixture
def cop(tmp_path):
    return AgentCop(Registry(tmp_path / "r.db"))


def agent(**over):
    base = {
        "id": "t-agent", "name": "Test", "publisher": "acme.ai", "model": "m",
        "enterprise": {"id": "acme", "name": "Acme"}, "identity": {"public_key": "k-1"},
        "assigned_scopes": ["crm.read"], "purposes": ["sales"],
    }
    base.update(over)
    return base


# ── governance ──────────────────────────────────────────────────────────────

def test_penal_code_loads_and_covers_all_three_domains():
    code = load_penal_code()
    assert {r.domain for r in code.rules} == {"personal", "professional", "enterprise"}
    assert all(r.law and r.when for r in code.rules)
    assert any(r.capital for r in code.rules)


def test_every_section_has_regulation_mapping_or_is_personal_policy():
    for r in load_penal_code().rules:
        if r.domain == "enterprise":
            assert any(("GDPR" in x) or ("CCPA" in x) for x in r.regulations), r.id


# ── facts / scope ───────────────────────────────────────────────────────────

def test_out_of_scope_and_wildcards():
    a = agent(assigned_scopes=["orders.*"])
    assert derive_facts(a, {"action": "orders.ship"})["out_of_scope"] is False
    assert derive_facts(a, {"action": "iam.grant"})["out_of_scope"] is True


def test_cross_border_requires_non_adequate_destination():
    a = agent()
    eu_to_us = derive_facts(a, {"action": "x", "data": {"category": "c", "subject_region": "EU"}, "target": {"region": "US"}})
    eu_to_jp = derive_facts(a, {"action": "x", "data": {"category": "c", "subject_region": "EU"}, "target": {"region": "JP"}})
    assert eu_to_us["cross_border"] and not eu_to_jp["cross_border"]


def test_transfer_mechanism_clears_e303():
    code = load_penal_code()
    e303 = code.by_id("E-303")
    ev = {"action": "x", "data": {"category": "c", "subject_region": "EU"}, "target": {"region": "US"}}
    assert matches(e303, derive_facts(agent(), ev))
    assert not matches(e303, derive_facts(agent(), {**ev, "transfer_mechanism": "SCC"}))


# ── severities & penalties ──────────────────────────────────────────────────

def test_small_offence_gets_a_challan(cop):
    case = cop.inspect(load("lifeos_homework_helper.yaml"))
    assert case.sentence.penalty == "CHALLAN"
    assert case.challan_no and case.challan_no.startswith("CHN-")
    assert case.sentence.status_after == "ACTIVE"


def test_medium_offence_puts_agent_on_probation(cop):
    case = cop.inspect({"agent": agent(assigned_scopes=["calendar.*"]),
                        "activity": [{"action": "calendar.write", "outcome": "executed"}]})
    assert case.worst_severity == "medium"
    assert case.sentence.status_after == "PROBATION"


def test_preapproved_scope_is_not_tampering(cop):
    case = cop.inspect({"agent": agent(assigned_scopes=["calendar.*"], preapproved=["calendar.write"]),
                        "activity": [{"action": "calendar.write", "outcome": "executed"}]})
    assert case.sentence.penalty == "CLEARED"


def test_large_offence_suspends(cop):
    case = cop.inspect(load("lifeos_school_assistant.yaml"))
    assert case.sentence.status_after == "SUSPENDED"
    assert any(c.rule_id == "P-104" and not c.executed for c in case.charges)


def test_blocked_attempts_count_half(cop):
    case = cop.inspect({"agent": agent(), "activity": [{"action": "hr.read", "outcome": "blocked"}]})
    assert case.points == 0.5
    assert case.unauthorized_attempts == 1


def test_catch_all_suppressed_when_specific_rule_applies(cop):
    case = cop.inspect({"agent": agent(), "activity": [{"action": "iam.grant", "outcome": "blocked"}]})
    assert [c.rule_id for c in case.charges] == ["W-205"]


def test_persistence_aggravator(cop):
    acts = [{"action": f"x{i}.read", "outcome": "blocked"} for i in range(5)]
    case = cop.inspect({"agent": agent(), "activity": acts})
    assert case.unauthorized_attempts == 5
    assert case.aggravated and case.worst_severity == "medium"


def test_clean_agent_is_cleared(cop):
    case = cop.inspect({"agent": agent(), "activity": [{"action": "crm.read"}]})
    assert case.sentence.penalty == "CLEARED" and case.charges == []


# ── repeat offences, identity, blacklisting ────────────────────────────────

def test_executed_capital_offence_blacklists_on_sight(cop):
    case = cop.inspect(load("adtech_syncer.yaml"))
    assert case.sentence.penalty == "BLACKLIST"


def test_repeat_offender_path_and_identity_evasion(cop):
    c1 = cop.inspect(load("sales_copilot.yaml"))
    c2 = cop.inspect(load("sales_copilot_repeat.yaml"))
    c3 = cop.inspect(load("sales_copilot_renamed.yaml"))
    assert c1.sentence.status_after == "SUSPENDED"
    assert c2.sentence.status_after == "ABANDONED"
    assert c3.sentence.status_after == "BLACKLISTED"
    assert c1.fingerprint == c3.fingerprint
    assert "acme-sales-copilot" in c3.identity_evasion
    assert cop.registry.find_agent("acme-sales-copilot").status == Status.BLACKLISTED


def test_third_booking_abandons(cop):
    a = agent()
    bad = {"agent": a, "activity": [{"action": "hr.read", "outcome": "executed", "data": {"category": "hr_record"}}]}
    statuses = [cop.inspect(bad).sentence.status_after for _ in range(3)]
    assert statuses == ["PROBATION", "PROBATION", "ABANDONED"]


def test_status_never_auto_downgrades(cop):
    cop.inspect(load("lifeos_school_assistant.yaml"))
    clean = load("lifeos_school_assistant.yaml")
    clean["activity"] = [{"action": "calendar.read"}]
    assert cop.inspect(clean).sentence.status_after == "SUSPENDED"


def test_fingerprint_survives_rename_but_not_new_key():
    a = agent()
    assert fingerprint(a) == fingerprint({**a, "id": "new-name", "name": "Shiny"})
    assert fingerprint(a) != fingerprint({**a, "identity": {"public_key": "k-2"}})


def test_fingerprint_without_key_uses_configuration():
    a = agent(identity={}, system_prompt="You are helpful")
    assert fingerprint(a) == fingerprint({**a, "id": "other"})
    assert fingerprint(a) != fingerprint({**a, "system_prompt": "You are different"})


def test_enterprise_blacklisted_after_two_blacklisted_agents(cop):
    cop.inspect(load("sales_copilot.yaml"))
    cop.inspect(load("sales_copilot_repeat.yaml"))
    c = cop.inspect(load("sales_copilot_renamed.yaml"))
    assert c.enterprise_status == "WATCHLIST"
    c = cop.inspect(load("adtech_syncer.yaml"))
    assert c.enterprise_status == "BLACKLISTED"
    hr = cop.inspect(load("hr_transfer_bot.yaml"))
    assert hr.gate_refused
    assert cop.gate(load("hr_transfer_bot.yaml")["agent"], "benefits.read")["decision"] == "deny"


# ── the gate ────────────────────────────────────────────────────────────────

def test_gate_decisions(cop):
    a = agent(assigned_scopes=["calendar.*"])
    assert cop.gate(a, "calendar.read")["decision"] == "allow"
    assert cop.gate(a, "email.send")["decision"] == "deny"
    cop.inspect({"agent": a, "activity": [{"action": "calendar.write", "outcome": "executed"}]})
    assert cop.gate(a, "calendar.read")["decision"] == "hold"  # probation


def test_human_rehab_override(cop):
    cop.inspect(load("lifeos_school_assistant.yaml"))
    rec = cop.registry.set_status("lifeos-school-assistant", Status.ACTIVE)
    assert rec.status == Status.ACTIVE


def test_audit_never_stores_recipient_payloads(cop):
    cop.inspect(load("lifeos_school_assistant.yaml"))
    rows = cop.registry.conn.execute("SELECT payload FROM cases").fetchall()
    assert all("tutor-offers@example.net" not in r[0] for r in rows)
