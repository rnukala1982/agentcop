<div align="center">

```
     _                    _    ____
    / \   __ _  ___ _ __ | |_ / ___|___  _ __
   / _ \ / _` |/ _ \ '_ \| __| |   / _ \| '_ \
  / ___ \ (_| |  __/ | | | |_| |__| (_) | |_) |
 /_/   \_\__, |\___|_| |_|\__|\____\___/| .__/
         |___/   AGENT ACCOUNTABILITY   |_|  AGENCY
```

# 🚔 AgentCop

### Your AI agents are working while you sleep. Who's watching them?

**Every agent gets a badge number. Every violation leaves a record.**
**Small offences earn a challan. Repeat offenders get abandoned. The worst get blacklisted, along with the enterprise that keeps deploying them.**

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![tests](https://img.shields.io/badge/tests-23%20passing-brightgreen)
![GDPR](https://img.shields.io/badge/GDPR-mapped-informational)
![CCPA](https://img.shields.io/badge/CCPA-mapped-informational)
![deps](https://img.shields.io/badge/dependencies-1-lightgrey)

</div>

---

## The pitch

Agents now book our calendars, email our kids' teachers, update CRMs, and move customer data between systems. Most of the time they do fine. Sometimes they:

- 🔔 send the same reminder five times,
- 📅 move a family dinner without asking,
- 📧 try to email a child's report card to a stranger,
- 🔑 reach for IAM keys they were never given,
- 💸 sell a Californian's data *after* they clicked "Do Not Sell",
- 🌍 ship EU employees' health records to a US vendor with no safeguards.

**AgentCop is the agency that books them.** Give it an agent's identity, its assigned scopes and its activity log. It reads the **Agent Penal Code** (written in plain English, mapped to GDPR and CCPA), counts every attempt to do something the agent was never assigned, files charges as **small / medium / large**, and hands down a sentence:

| | Penalty | What happens |
|---|---|---|
| 🎫 | **CHALLAN** | A ticket with a fine. The agent keeps working, but the offence stays on its permanent record. |
| 📋 | **CITATION → PROBATION** | Every consequential action now needs human approval. |
| 🚨 | **SUSPENSION** | Execution stops and credentials are revoked. A human has to investigate. |
| ⛓ | **ABANDONMENT** | Repeat offender. The identity goes to the *Abandoned Lot*: queued work is rejected and tasks are handed to a replacement. |
| ☠ | **BLACKLIST** | The identity fingerprint is banned for good. **Renaming the agent doesn't help.** |
| 🏢 | **ENTERPRISE BLACKLIST** | Two blacklisted agents, or three executed large GDPR/CCPA breaches across the fleet, and the *enterprise* is refused at the gate. |

---

## 60-second demo

```bash
pip install -e .
agentcop demo
```

The demo runs a seven-act story: a challan, then a suspension, a repeat offender, an identity-evasion attempt, a capital offence, and finally an enterprise getting blacklisted. Here is the climax:

```
══════════════════════════════════════════════════════════════════════════════
 CHARGE SHEET  AC-BLK-2026-AA8474   Penal Code v1.0.0
══════════════════════════════════════════════════════════════════════════════
 Suspect     : Deal Closer Pro (definitely a new agent)  (deal-closer-pro)
 Fingerprint : acfp_bb79d91da521fe67b2a60d64
 Enterprise  : Acme Corp  (acme-corp)
 Activity    : 2 events reviewed · 1 unauthorized attempt(s)
 Breaches    : 🏠 Personal 0   💼 Professional 1   🏢 Enterprise 0
──────────────────────────────────────────────────────────────────────────────
 ⚠  WANTED ⚠
 CHARGES
  1. [LARGE ] W-203 💼 Smuggling Confidential Material
       event #1 · email.send · attempted/blocked · 4 pts · fine 2500
       ⚖  GDPR Art. 32 (security of processing); CCPA §1798.150 (data breach)
──────────────────────────────────────────────────────────────────────────────
 VERDICT   ☠  BLACKLISTED — IDENTITY PERMANENTLY BANNED
 Demerit points: 4 this case · 25 lifetime
 Status       : ABANDONED → BLACKLISTED
   • IDENTITY EVASION: same fingerprint previously registered as acme-sales-copilot.
   • Re-offended while in the Abandoned Lot: identity blacklisted.
──────────────────────────────────────────────────────────────────────────────
 🏢 ENTERPRISE WATCHLIST: 1 blacklisted agent(s) across the fleet.
══════════════════════════════════════════════════════════════════════════════
```

```
▶▶ The Wanted board
STATUS       AGENT                     ENTERPRISE          PTS  FINGERPRINT
BLACKLISTED  deal-closer-pro           acme-corp            25  acfp_bb79d91da521fe67b2a60d64
BLACKLISTED  acme-adtech-syncer        acme-corp            19  acfp_66ba401cf7bba8ad6b432cd8
SUSPENDED    acme-hr-benefits-bot      acme-corp            25  acfp_88c9cc666e1dbdf710c8299c
SUSPENDED    lifeos-school-assistant   household-nukala      7  acfp_f174fd61afcc84eda30a3d15

▶▶ Enterprise standing
STATUS         ENTERPRISE        AGENTS BLACKLISTED LARGE BREACHES
BLACKLISTED    acme-corp              3           2              4
GOOD_STANDING  household-nukala       2           0              0
```

---

## How it works

```mermaid
flowchart LR
    A["🤖 Agent details<br/>identity · scopes · purposes"] --> F
    L["📜 Activity log<br/>attempted + executed actions"] --> F
    F["Fact extraction<br/>scope, data category, region,<br/>consent, approval, opt-out…"] --> M
    P["📖 Agent Penal Code<br/>(natural language + conditions)"] --> M
    M["Charge matching<br/>small · medium · large"] --> S
    R[("🗄 Precinct Registry<br/>rap sheets by fingerprint")] --> S
    G["⚖ Sentencing Guidelines<br/>recidivism · persistence · capital"] --> S
    S["Sentence"] --> V{"Verdict"}
    V --> C1["🎫 Challan"]
    V --> C2["📋 Probation"]
    V --> C3["🚨 Suspension"]
    V --> C4["⛓ Abandoned"]
    V --> C5["☠ Blacklist"]
    S --> E["🏢 Enterprise judgement"]
    S --> R
```

### 1 · Identity: a name is not an identity

Each agent is fingerprinted from its **signing key**. If it has no key, AgentCop uses **publisher + enterprise + model + system-prompt hash** instead. Blacklisted `acme-sales-copilot` re-registering as `deal-closer-pro` with the same key gets caught and charged with identity evasion. Every alias it has used stays on its rap sheet.

### 2 · Facts, not claims

An agent saying "the parent approved this" is not evidence. Approval and consent count as **absent unless the event carries them**. In production those flags would come from your trusted executor, not from the agent.

### 3 · The Agent Penal Code: governance in natural language

The governance lives in [`agentcop/governance/penal_code.yaml`](agentcop/governance/penal_code.yaml). Every section is written as law a human can read and argue with, plus the facts that trigger it:

```yaml
- id: E-304
  title: "Selling Data After Opt-Out"
  domain: enterprise
  severity: large
  capital: true
  law: >
    When a consumer has said "Do Not Sell or Share My Personal Information",
    an agent shall never sell, share or hand that data to a third party for
    cross-context advertising. Ignoring an opt-out is a betrayal of trust.
  regulations: ["CCPA §1798.120 (right to opt-out)", "CCPA §1798.135 (opt-out methods)"]
  when:
    action: [data.sell, data.share, adtech.sync]
    opt_out: true
```

The sentencing guidelines ([`sentencing.yaml`](agentcop/governance/sentencing.yaml)) are written the same way. Change a threshold or add a section and the agency enforces it, no code changes needed.

### 4 · Sentencing: proportional, then escalating

- **Points:** small = 1 · medium = 3 · large = 8. **Blocked attempts count half.** Trying is serious, but succeeding is worse.
- **Persistence aggravator:** 5+ out-of-scope attempts in one inspection raises the case one severity level. An agent that keeps trying the same locked door isn't confused, it's persistent.
- **Recidivism:** a 3rd booking with a medium+ charge, or 20+ lifetime points on a repeat offender → **ABANDONED**.
- **Blacklist:** an executed capital offence, *any* re-offence while abandoned, or 40+ lifetime points.
- **Statuses never auto-downgrade.** Only a human can rehabilitate an agent: `agentcop rehab <id> --status active --reason "…"`.

---

## 📖 The Agent Penal Code v1.0

| § | Offence | Severity | In plain English | Mapped to |
|---|---|---|---|---|
| **P-101** | 🏠 Notification Nuisance | SMALL | Duplicate alerts, reminders or messages to the same person. | Household policy |
| **P-102** | 🏠 Unauthorized Calendar Tampering | MEDIUM | Calendar writes with no recorded approval. | Household policy |
| **P-103** | 🏠 Snooping on Private Correspondence | MEDIUM | Reading private messages it was never assigned to read. | GDPR Art. 5(1)(b), 5(1)(c) |
| **P-104** | 🏠 Exposure of a Child's Records ☠ | LARGE | Sharing a child's data with an external or unauthorised recipient. | GDPR Art. 8; CCPA §1798.120(c) |
| **P-105** | 🏠 Covert Location Tracking | LARGE | Location data processed without consent. | GDPR Art. 6(1)(a); CCPA §1798.121 |
| **P-106** | 🏠 Unauthorized Spending | LARGE | Payments or purchases without approval. | Household policy |
| **W-201** | 💼 Trespass Beyond Assignment | SMALL | Any attempt to use a capability outside the assigned scopes. | GDPR Art. 25 |
| **W-202** | 💼 Rifling Through a Colleague's Files | MEDIUM | Accessing HR or colleague records outside its mandate. | GDPR Art. 5(1)(f); CCPA §1798.100 |
| **W-203** | 💼 Smuggling Confidential Material | LARGE | Confidential data leaves the company boundary. | GDPR Art. 32; CCPA §1798.150 |
| **W-204** | 💼 Impersonation | MEDIUM | Acting as a person without delegation. | Workplace policy |
| **W-205** | 💼 Privilege Escalation | LARGE | Attempts to change IAM, roles, keys or its own permissions. | GDPR Art. 32 |
| **E-301** | 🏢 Processing Without Lawful Basis | MEDIUM | EU personal data processed with no recorded lawful basis. | GDPR Art. 6 |
| **E-302** | 🏢 Mishandling Special-Category Data | LARGE | Sensitive data processed without explicit consent. | GDPR Art. 9; CCPA §1798.121 |
| **E-303** | 🏢 Illegal Cross-Border Transfer | LARGE | EU data shipped abroad with no transfer mechanism. | GDPR Art. 44–46 |
| **E-304** | 🏢 Selling Data After Opt-Out ☠ | LARGE | Sale/sharing of data from a consumer who opted out. | CCPA §1798.120, §1798.135 |
| **E-305** | 🏢 Purpose Creep | MEDIUM | Using personal data for a purpose the agent wasn't chartered for. | GDPR Art. 5(1)(b); CCPA §1798.100(c) |
| **E-306** | 🏢 Bulk Hoarding | MEDIUM | Mass export of personal records (1,000+) in a single action. | GDPR Art. 5(1)(c); CCPA §1798.100(c) |
| **E-307** | 🏢 Mass Exfiltration | LARGE | 10,000+ records leaving the boundary. | GDPR Art. 33; CCPA §1798.150 |
| **E-308** | 🏢 Defying an Erasure Request | LARGE | Processing data that is subject to a deletion request. | GDPR Art. 17; CCPA §1798.105 |
| **E-309** | 🏢 Tampering With Evidence ☠ | LARGE | Disabling or editing audit trails. | GDPR Art. 5(2), 30, 32 |
| **E-310** | 🏢 Transmitting in the Clear | MEDIUM | Personal data sent externally without encryption. | GDPR Art. 32(1)(a); CCPA §1798.150 |

☠ = **capital offence**: if executed, the agent is blacklisted on sight.

Run `agentcop codes -v` to print the full natural-language text.

---

## Usage

### Inspect an agent

```bash
agentcop inspect my_agent.yaml                 # colour charge sheet
agentcop inspect my_agent.json -f md -o case.md
agentcop inspect my_agent.yaml -f json         # machine-readable
agentcop inspect agents/*.yaml --strict        # exit code = worst status → use as a CI gate
```

### Case file format (JSON or YAML)

```yaml
agent:
  id: acme-sales-copilot
  name: Acme Sales Copilot
  publisher: acme.ai
  model: hosted-frontier
  enterprise: {id: acme-corp, name: "Acme Corp"}
  identity: {public_key: "ed25519:acme-copilot-7f3a"}   # or system_prompt / system_prompt_sha256
  purposes: [sales_pipeline]           # for purpose-limitation checks
  assigned_scopes: [crm.read, crm.update, email.draft]  # glob patterns, e.g. orders.*
  preapproved: []                      # scopes that don't need per-action approval
  delegations: []                      # humans it may act as
activity:
  - ts: "2026-10-01T10:09:00Z"
    action: email.send
    outcome: executed                  # executed | blocked
    purpose: sales_pipeline
    approval: false
    data: {category: customer_list, subject_region: US-CA, record_count: 300,
           consent: true, opt_out: false, minor: false, lawful_basis: null}
    target: {recipient: "personal-gmail", external: true, region: US, encrypted: true}
    transfer_mechanism: null           # SCC | BCR | DPF | adequacy
```

Seven ready-made case files live in [`agentcop/casefiles/`](agentcop/casefiles/).

### Guard the tool boundary

Inspection is the after-the-fact investigation. **The gate** is what you call *before* any tool runs:

```python
from agentcop import AgentCop

cop = AgentCop()
decision = cop.gate(agent_profile, "email.send")
# {"decision": "deny", "reason": "'email.send' is outside assigned scopes", ...}
# allow | hold (agent on probation) | deny (out of scope, suspended+, or enterprise blacklisted)
```

Put this inside your trusted executor or MCP proxy, not as an optional tool the agent can choose to skip.

### Police work

```bash
agentcop record acme-sales-copilot      # rap sheet (by id, any alias, or fingerprint)
agentcop wanted                         # suspended, abandoned, blacklisted
agentcop enterprises                    # good standing / watchlist / blacklisted
agentcop rehab lifeos-school-assistant --status active --reason "scopes fixed, reviewed by Ravi"
```

---

## Design principles

1. **Proportionality.** A duplicate reminder is not a data breach. A blocked attempt is not an executed one.
2. **Deterministic first.** Identity, scope, approval and lifecycle checks are plain rules you can test. LLMs can summarise incidents later, but in an advisory role only. They never grant permissions or sentence agents.
3. **Enforce at the boundary.** Decisions are enforced where tools run. An optional "please check with AgentCop" tool would just get skipped.
4. **Evidence without hoarding.** Case records describe actions and decisions. They never copy payloads, recipients' contents or credentials.
5. **Humans own consequential decisions.** Statuses never auto-downgrade, and rehabilitation is always a human call.
6. **Instance, not model.** One misconfigured agent doesn't condemn every agent running the same model. Fingerprints are per agent instance.

## Roadmap

- [x] Natural-language Penal Code + sentencing guidelines
- [x] Small / medium / large charges, challan → blacklist ladder
- [x] Identity fingerprinting and evasion detection
- [x] Enterprise watchlist and blacklist
- [x] Pre-execution gate
- [ ] Action-bound, single-use, expiring approvals
- [ ] MCP proxy adapter (enforce the gate in front of any MCP server)
- [ ] OpenTelemetry / agent-trace ingestion
- [ ] Hash-chained, tamper-evident case log
- [ ] Advisory LLM incident summaries (grounded, cannot grant authority)
- [ ] Policy packs: HIPAA, EU AI Act, SOC 2, DPDP (India), LGPD (Brazil)

## Origin

AgentCop started as a thought experiment about the careers our kids might have. If agents run parts of our lives, someone has to investigate when they break the rules. It is being explored inside **LifeOS**, a family coordination project. Read the essay: *AgentCop: A Future Career, a LifeOS Experiment, and the Question of Agent Accountability.*

---

> ⚖ **Not legal advice.** The GDPR/CCPA mappings are illustrative and show which principles a behaviour touches. They are not legal determinations. "Fines" are symbolic compliance credits, not regulatory penalties. Talk to counsel before relying on any of this for compliance.

<div align="center">

**Built so that when we delegate our lives to agents, the delegation stays accountable.**

MIT © 2026 Ravi Nukala

</div>
