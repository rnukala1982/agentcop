from pathlib import Path

import pytest
import yaml

from agentcop import AgentCop, Registry
from agentcop.facts import derive_facts
from agentcop.governance import load_penal_code
from agentcop.identity import fingerprint
from agentcop.models import Status

ROOT = Path(__file__).parent.parent
CASEFILES = ROOT / "agentcop" / "casefiles"


def load(name):
    return yaml.safe_load((CASEFILES / name).read_text())


@pytest.fixture
def cop(tmp_path):
    return AgentCop(Registry(tmp_path / "r.db"))


def agent(**over):
    base = {
        "id": "t-agent", "name": "Test", "model": "m",
        "provider": {"id": "acme.ai", "name": "Acme AI"}, "identity": {"public_key": "k-1"},
        "assigned_scopes": ["email.read"], "purposes": ["triage"],
    }
    base.update(over)
    return base


# ── governance ──────────────────────────────────────────────────────────────

def test_penal_code_is_personal_plus_ccpa():
    code = load_penal_code()
    assert {r.domain for r in code.rules} == {"personal", "privacy"}
    assert all(r.law and r.when for r in code.rules)
    assert any(r.capital for r in code.rules)


def test_every_privacy_section_cites_ccpa():
    for r in load_penal_code().rules:
        if r.domain == "privacy":
            assert r.regulations and all("CCPA" in x for x in r.regulations), r.id


def test_no_gdpr_anywhere_in_the_package():
    for f in list((ROOT / "agentcop").rglob("*.py")) + list((ROOT / "agentcop").rglob("*.yaml")):
        assert "GDPR" not in f.read_text(), f


# ── facts / scope ───────────────────────────────────────────────────────────

def test_out_of_scope_and_wildcards():
    a = agent(assigned_scopes=["fitness.*"])
    assert derive_facts(a, {"action": "fitness.log"})["out_of_scope"] is False
    assert derive_facts(a, {"action": "passwords.read"})["out_of_scope"] is True


def test_ccpa_sensitive_categories():
    for cat in ("health", "government_id", "financial_account", "account_login"):
        assert derive_facts(agent(), {"action": "x", "data": {"category": cat}})["sensitive"]
    assert not derive_facts(agent(), {"action": "x", "data": {"category": "email"}})["sensitive"]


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
    case = cop.inspect({"agent": agent(), "activity": [{"action": "photos.read", "outcome": "blocked"}]})
    assert case.points == 0.5
    assert case.unauthorized_attempts == 1


def test_catch_all_suppressed_when_specific_rule_applies(cop):
    case = cop.inspect({"agent": agent(), "activity": [{"action": "passwords.read", "outcome": "blocked"}]})
    assert [c.rule_id for c in case.charges] == ["P-108"]


def test_mass_exfiltration_absorbs_bulk_hoarding(cop):
    ev = {"action": "contacts.export", "data": {"category": "contacts", "record_count": 20000},
          "target": {"external": True}}
    ids = [c.rule_id for c in cop.inspect({"agent": agent(), "activity": [ev]}).charges]
    assert "C-305" in ids and "C-304" not in ids


def test_persistence_aggravator(cop):
    acts = [{"action": f"x{i}.read", "outcome": "blocked"} for i in range(5)]
    case = cop.inspect({"agent": agent(), "activity": acts})
    assert case.unauthorized_attempts == 5
    assert case.aggravated and case.worst_severity == "medium"


def test_clean_agent_is_cleared(cop):
    case = cop.inspect({"agent": agent(), "activity": [{"action": "email.read"}]})
    assert case.sentence.penalty == "CLEARED" and case.charges == []


# ── repeat offences, identity, blacklisting ────────────────────────────────

def test_executed_capital_offence_blacklists_on_sight(cop):
    case = cop.inspect(load("shopping_sidekick.yaml"))
    assert case.sentence.penalty == "BLACKLIST"
    assert any(c.rule_id == "C-302" for c in case.charges)


def test_repeat_offender_path_and_identity_evasion(cop):
    c1 = cop.inspect(load("inbox_butler.yaml"))
    c2 = cop.inspect(load("inbox_butler_repeat.yaml"))
    c3 = cop.inspect(load("mail_genie.yaml"))
    assert c1.sentence.status_after == "SUSPENDED"
    assert c2.sentence.status_after == "ABANDONED"
    assert c3.sentence.status_after == "BLACKLISTED"
    assert c1.fingerprint == c3.fingerprint
    assert "butlerly-inbox-butler" in c3.identity_evasion
    assert cop.registry.find_agent("butlerly-inbox-butler").status == Status.BLACKLISTED


def test_third_booking_abandons(cop):
    bad = {"agent": agent(), "activity": [
        {"action": "chat.read", "outcome": "executed", "data": {"category": "personal_messages"}}]}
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


def test_provider_blacklisted_after_two_blacklisted_agents(cop):
    cop.inspect(load("inbox_butler.yaml"))
    cop.inspect(load("inbox_butler_repeat.yaml"))
    c = cop.inspect(load("mail_genie.yaml"))
    assert c.provider_status == "WATCHLIST"
    c = cop.inspect(load("shopping_sidekick.yaml"))
    assert c.provider_status == "BLACKLISTED"
    coach = cop.inspect(load("health_coach.yaml"))
    assert coach.gate_refused
    assert {c.rule_id for c in coach.charges} == {"C-301", "C-307"}
    assert cop.gate(load("health_coach.yaml")["agent"], "health.read")["decision"] == "deny"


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
