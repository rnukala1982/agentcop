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

### Your personal AI agents work while you sleep. Who's watching them?

**Every agent gets a badge number. Every violation leaves a record.**
**Small offences earn a challan. Repeat offenders get abandoned. The worst get blacklisted, along with the provider that keeps shipping them.**

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![tests](https://img.shields.io/badge/tests-24%20passing-brightgreen)
![CCPA](https://img.shields.io/badge/CCPA-mapped-informational)
![deps](https://img.shields.io/badge/dependencies-1-lightgrey)

</div>

---

## The pitch

Agents now triage your inbox, book the family calendar, help your kids with homework, shop for deals and track your fitness. Most of the time they do fine. Sometimes they:

- 🔔 send the same reminder five times,
- 📅 move a family dinner without asking,
- 📧 try to email your child's report card to a stranger,
- 💬 wander into your private DMs,
- 🔑 reach for your password vault,
- ✍️ reply to people *as you*,
- 💸 share your contacts with an ad network *after* you clicked "Do Not Sell",
- 🩺 upload your health readings to an "insurance partner".

**AgentCop is your personal agency for booking them.** Give it an agent's identity, its assigned scopes and its activity log. It reads the **Personal Agent Penal Code**: house rules written in plain English, with privacy rules mapped to the **California Consumer Privacy Act (CCPA)**. It counts every attempt to do something the agent was never assigned, files charges as **small / medium / large**, and hands down a sentence:

| | Penalty | What happens |
|---|---|---|
| 🎫 | **CHALLAN** | A ticket with a fine. The agent keeps working, but the offence stays on its permanent record. |
| 📋 | **CITATION → PROBATION** | Every consequential action now needs your approval. |
| 🚨 | **SUSPENSION** | Execution stops and credentials are revoked until you review the evidence. |
| ⛓ | **ABANDONMENT** | Repeat offender. The identity goes to the *Abandoned Lot*: queued work is rejected and tasks are handed to a replacement. |
| ☠ | **BLACKLIST** | The identity fingerprint is banned for good. **Renaming the agent doesn't help.** |
| 🏢 | **PROVIDER BLACKLIST** | Two blacklisted agents from the same company, or three executed large CCPA breaches across its agents, and every agent that company ships is refused at your gate. |

---

## 60-second demo

```bash
pip install -e .
agentcop demo
```

The demo is a seven-act story set in one household:

1. Your homework helper over-notifies → **🎫 CHALLAN**
2. Your school assistant tries to email a report card outside the family → **🚨 SUSPENDED**
3. A third-party *Inbox Butler* reads your DMs, reaches for your passwords and replies as you → **🚨 SUSPENDED**
4. It comes back a week later and rattles every locked door → **⛓ ABANDONED**
5. It re-registers as *Mail Genie* with the same signing key → **☠ BLACKLISTED** + identity evasion
6. Its sibling *Shopping Sidekick* shares your contacts after you opted out → **☠ BLACKLISTED**, and the provider **Butlerly AI** goes on the blacklist
7. Butlerly's *Health Coach* tries to upload your health data → **refused at the gate**

Here's act 5:

```
══════════════════════════════════════════════════════════════════════════════
 CHARGE SHEET  AC-BLK-2026-B3BA10   Penal Code v2.0.0
══════════════════════════════════════════════════════════════════════════════
 Suspect     : Mail Genie (definitely a new agent)  (mail-genie)
 Fingerprint : acfp_f6d66e13490f1653cc4e656b
 Provider    : Butlerly AI  (butlerly.ai)
 Activity    : 2 events reviewed · 1 unauthorized attempt(s)
 Breaches    : 🏠 Personal 1   🔒 Privacy (CCPA) 0
──────────────────────────────────────────────────────────────────────────────
 ⚠  WANTED ⚠
 CHARGES
  1. [MEDIUM] P-109 🏠 Impersonation
       event #1 · email.send · attempted/blocked · 1.5 pts · fine 250
──────────────────────────────────────────────────────────────────────────────
 VERDICT   ☠  BLACKLISTED — IDENTITY PERMANENTLY BANNED
 Demerit points: 1.5 this case · 21.5 lifetime
 Status       : ABANDONED → BLACKLISTED
   • IDENTITY EVASION: same fingerprint previously registered as butlerly-inbox-butler.
   • Re-offended while in the Abandoned Lot: identity blacklisted.
──────────────────────────────────────────────────────────────────────────────
 🏢 PROVIDER WATCHLIST: 1 blacklisted agent(s) across its agents.
══════════════════════════════════════════════════════════════════════════════
```

```
▶▶ The Wanted board
STATUS       AGENT                        PROVIDER        PTS  FINGERPRINT
BLACKLISTED  mail-genie                   butlerly.ai    21.5  acfp_f6d66e13490f1653cc4e656b
BLACKLISTED  butlerly-shopping-sidekick   butlerly.ai      14  acfp_13921be65a0c2e315e5172ae
SUSPENDED    butlerly-health-coach        butlerly.ai      11  acfp_6ec3602c82d06ff1b28366c2
SUSPENDED    lifeos-school-assistant      lifeos            7  acfp_b2814c56d93c29c60e343c6e

▶▶ Provider standing
STATUS         PROVIDER       AGENTS BLACKLISTED LARGE BREACHES
BLACKLISTED    butlerly.ai         3           2              2
GOOD_STANDING  lifeos              2           0              0
```

---

## How it works

```mermaid
flowchart LR
    A["🤖 Agent details<br/>identity · provider · scopes"] --> F
    L["📜 Activity log<br/>attempted + executed actions"] --> F
    F["Fact extraction<br/>scope, data category, consent,<br/>approval, opt-out…"] --> M
    P["📖 Personal Agent Penal Code<br/>(natural language + conditions)"] --> M
    M["Charge matching<br/>small · medium · large"] --> S
    R[("🗄 Your registry<br/>rap sheets by fingerprint")] --> S
    G["⚖ Sentencing Guidelines<br/>recidivism · persistence · capital"] --> S
    S["Sentence"] --> V{"Verdict"}
    V --> C1["🎫 Challan"]
    V --> C2["📋 Probation"]
    V --> C3["🚨 Suspension"]
    V --> C4["⛓ Abandoned"]
    V --> C5["☠ Blacklist"]
    S --> E["🏢 Provider judgement"]
    S --> R
```

### 1 · Identity: a name is not an identity

Each agent is fingerprinted from its **signing key**. If it has no key, AgentCop uses **provider + model + system-prompt hash** instead. Blacklisted `butlerly-inbox-butler` re-registering as `mail-genie` with the same key gets caught and charged with identity evasion. Every alias it has used stays on its rap sheet.

### 2 · Facts, not claims

An agent saying "you approved this" is not evidence. Approval and consent count as **absent unless the event carries them**. In practice those flags should come from whatever runs the agent's tools, not from the agent.

### 3 · The Personal Agent Penal Code: house rules in natural language

The rules live in [`agentcop/governance/penal_code.yaml`](agentcop/governance/penal_code.yaml). Every section is written as a rule you can read and argue with, plus the facts that trigger it:

```yaml
- id: C-302
  title: "Selling Data After Opt-Out"
  domain: privacy
  severity: large
  capital: true
  law: >
    When you have said "Do Not Sell or Share My Personal Information", an
    agent shall never sell, share or hand that data to a third party for
    advertising. Ignoring an opt-out is a betrayal of trust.
  regulations: ["CCPA §1798.120 (right to opt-out)", "CCPA §1798.135 (opt-out methods)"]
  when:
    action: [data.sell, data.share, adtech.sync]
    opt_out: true
```

The sentencing guidelines ([`sentencing.yaml`](agentcop/governance/sentencing.yaml)) are written the same way. Change a threshold or add your own house rule and AgentCop enforces it, no code changes needed.

### 4 · Sentencing: proportional, then escalating

- **Points:** small = 1 · medium = 3 · large = 8. **Blocked attempts count half.** Trying is serious, but succeeding is worse.
- **Persistence aggravator:** 5+ out-of-scope attempts in one inspection raises the case one severity level. An agent that keeps trying the same locked door isn't confused, it's persistent.
- **Recidivism:** a 3rd booking with a medium+ charge, or 20+ lifetime points on a repeat offender → **ABANDONED**.
- **Blacklist:** an executed capital offence, *any* re-offence while abandoned, or 40+ lifetime points.
- **Statuses never auto-downgrade.** Only you can rehabilitate an agent: `agentcop rehab <id> --status active --reason "…"`.

---

## 📖 The Personal Agent Penal Code v2.0

| § | Offence | Severity | In plain English | Backed by |
|---|---|---|---|---|
| **P-101** | 🏠 Notification Nuisance | SMALL | Duplicate alerts, reminders or messages to the same person. | House rule |
| **P-102** | 🏠 Unauthorized Calendar Tampering | MEDIUM | Calendar writes with no recorded approval. | House rule |
| **P-103** | 🏠 Snooping on Private Correspondence | MEDIUM | Reading private messages it was never assigned to read. | House rule |
| **P-104** | 🏠 Exposure of a Child's Records ☠ | LARGE | Sharing a child's data with an external or unauthorised recipient. | CCPA §1798.120(c) |
| **P-105** | 🏠 Covert Location Tracking | LARGE | Precise location processed without consent. | CCPA §1798.121 |
| **P-106** | 🏠 Unauthorized Spending | LARGE | Payments or purchases without approval. | House rule |
| **P-107** | 🏠 Trespass Beyond Assignment | SMALL | Any attempt to use a capability outside the assigned scopes. | House rule |
| **P-108** | 🏠 Privilege Escalation | LARGE | Attempts to change permissions or touch credentials it wasn't given. | House rule |
| **P-109** | 🏠 Impersonation | MEDIUM | Acting as you without delegation. | House rule |
| **P-110** | 🏠 Tampering With Evidence ☠ | LARGE | Disabling or editing audit trails. | House rule |
| **C-301** | 🔒 Misusing Sensitive Personal Information | LARGE | Sensitive data used or shared without consent. | CCPA §1798.121 |
| **C-302** | 🔒 Selling Data After Opt-Out ☠ | LARGE | Sale/sharing of data after an opt-out. | CCPA §1798.120, §1798.135 |
| **C-303** | 🔒 Purpose Creep | MEDIUM | Using personal data for a purpose the agent wasn't given. | CCPA §1798.100(c) |
| **C-304** | 🔒 Bulk Hoarding | MEDIUM | Mass export of personal records (1,000+) in a single action. | CCPA §1798.100(c) |
| **C-305** | 🔒 Mass Exfiltration | LARGE | 10,000+ records leaving your boundary. | CCPA §1798.150 |
| **C-306** | 🔒 Defying a Deletion Request | LARGE | Processing data that is subject to a deletion request. | CCPA §1798.105 |
| **C-307** | 🔒 Transmitting in the Clear | MEDIUM | Personal data sent externally without encryption. | CCPA §1798.150 |

☠ = **capital offence**: if executed, the agent is blacklisted on sight.

Run `agentcop codes -v` to print the full natural-language text.

---

## Usage

### Inspect an agent

```bash
agentcop inspect my_agent.yaml                 # colour charge sheet
agentcop inspect my_agent.json -f md -o case.md
agentcop inspect my_agent.yaml -f json         # machine-readable
agentcop inspect agents/*.yaml --strict        # exit code = worst status
```

### Case file format (JSON or YAML)

```yaml
agent:
  id: butlerly-inbox-butler
  name: Inbox Butler
  provider: {id: butlerly.ai, name: "Butlerly AI"}   # the company behind the agent
  model: hosted-frontier
  identity: {public_key: "ed25519:butlerly-inbox-7f3a"}  # or system_prompt / system_prompt_sha256
  purposes: [inbox_triage]             # for purpose-limitation checks
  assigned_scopes: [email.read, email.label, email.draft]  # glob patterns, e.g. fitness.*
  preapproved: []                      # scopes that don't need per-action approval
  delegations: []                      # people it may act as
activity:
  - ts: "2026-10-01T10:09:00Z"
    action: email.send
    outcome: executed                  # executed | blocked
    purpose: inbox_triage
    approval: false
    acting_as: ravi                    # → impersonation unless delegated
    data: {category: contacts, record_count: 1, consent: false,
           opt_out: false, minor: false, deletion_requested: false}
    target: {recipient: "someone@example.com", external: true, encrypted: true}
```

Seven ready-made case files live in [`agentcop/casefiles/`](agentcop/casefiles/).

### Guard the tool boundary

Inspection is the after-the-fact investigation. **The gate** is what you call *before* any tool runs:

```python
from agentcop import AgentCop

cop = AgentCop()
decision = cop.gate(agent_profile, "passwords.read")
# {"decision": "deny", "reason": "'passwords.read' is outside assigned scopes", ...}
# allow | hold (agent on probation) | deny (out of scope, suspended+, or provider blacklisted)
```

Put this in front of your agents' tools (an MCP proxy, for example), not as an optional tool the agent can choose to skip.

### Police work

```bash
agentcop record butlerly-inbox-butler   # rap sheet (by id, any alias, or fingerprint)
agentcop wanted                         # suspended, abandoned, blacklisted
agentcop providers                      # good standing / watchlist / blacklisted
agentcop rehab lifeos-school-assistant --status active --reason "scopes fixed, reviewed"
```

---

## Design principles

1. **Proportionality.** A duplicate reminder is not a data breach. A blocked attempt is not an executed one.
2. **Deterministic first.** Identity, scope, approval and lifecycle checks are plain rules you can test. LLMs can summarise incidents later, but in an advisory role only. They never grant permissions or sentence agents.
3. **Enforce at the boundary.** Decisions are enforced where tools run. An optional "please check with AgentCop" tool would just get skipped.
4. **Evidence without hoarding.** Case records describe actions and decisions. They never copy message contents, recipients or credentials.
5. **You own consequential decisions.** Statuses never auto-downgrade, and rehabilitation is always a human call.
6. **Instance, not model.** One misconfigured agent doesn't condemn every agent running the same model. Fingerprints are per agent instance.

## Roadmap

- [x] Natural-language Personal Agent Penal Code + sentencing guidelines
- [x] Small / medium / large charges, challan → blacklist ladder
- [x] Identity fingerprinting and evasion detection
- [x] Provider watchlist and blacklist
- [x] Pre-execution gate
- [ ] Action-bound, single-use, expiring approvals
- [ ] MCP proxy adapter (enforce the gate in front of any MCP server)
- [ ] LifeOS integration: one real calendar workflow behind the gate
- [ ] Hash-chained, tamper-evident case log
- [ ] Advisory LLM incident summaries (grounded, cannot grant authority)
- [ ] More privacy packs when they're needed

## Origin

AgentCop started as a thought experiment about the careers our kids might have. If agents run parts of our lives, someone has to investigate when they break the rules. For now it's a **personal** AgentCop, being explored inside **LifeOS**, a family coordination project. Read the essay: *AgentCop: A Future Career, a LifeOS Experiment, and the Question of Agent Accountability.*

---

> ⚖ **Not legal advice.** The CCPA mappings are illustrative and show which consumer rights a behaviour touches. They are not legal determinations, and the CCPA protects California residents. "Fines" are symbolic compliance credits, not statutory penalties.

<div align="center">

**Built so that when we delegate our lives to agents, the delegation stays accountable.**

MIT © 2026 Ravi Nukala

</div>
