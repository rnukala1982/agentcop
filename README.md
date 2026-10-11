<div align="center">

<img src="docs/assets/teaser.gif" alt="AgentCop teaser: rogue agents get challans, suspensions and blacklists" width="760">

# 🚔 AgentCop

### Tickets, suspensions and blacklists for AI agents.

**Scan your MCP setup in 10 seconds. Put a cop in front of every tool call. Keep a rap sheet on every agent.**

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![tests](https://img.shields.io/badge/tests-62%20passing-brightgreen)
![deps](https://img.shields.io/badge/dependencies-1-lightgrey)
![CCPA](https://img.shields.io/badge/privacy-CCPA%20mapped-informational)

</div>

```bash
pipx run agentcop scan          # grade the MCP servers on your machine
```

> Before the first PyPI release: `pipx install git+https://github.com/rnukala1982/agentcop` then `agentcop scan`.

---

## Why

Your agents can read your inbox, run shell commands, move money and talk to strangers on your behalf. Most of the time they're fine. Sometimes they:

- send the same reminder five times,
- read DMs they were never asked to read,
- run `rm -rf` because a web page told them to,
- create a mail-forwarding rule nobody asked for,
- share your contacts after you said "Do Not Sell".

A duplicate reminder and an exfiltrated inbox are not the same problem. **AgentCop treats them proportionally**: small offences get a 🎫 challan, medium ones put the agent on 📋 probation, large ones get it 🚨 suspended, repeat offenders are ⛓ abandoned, and the worst are ☠ blacklisted by identity, along with the provider that keeps shipping them.

---

## 1 · Scan: frisk the MCP servers on your machine

```bash
agentcop scan                     # auto-discovers your configs
agentcop scan --card me.svg       # + a shareable precinct-report card
agentcop scan --demo              # try it on a deliberately messy setup
```

It reads the configs of **Claude Desktop, Claude Code, Cursor, Windsurf, VS Code, Gemini CLI and Codex CLI** (plus project `.mcp.json`, `.cursor/`, `.vscode/`). Nothing is executed, and secrets are never printed.

<img src="docs/assets/precinct-card.png" alt="AgentCop precinct report card with grade F" width="640">

What it looks for ([the Patrol Manual](agentcop/governance/scan_rules.yaml)):

| | Finding | Severity |
|---|---|---|
| M-401 | API keys written in plain text in the config | large |
| M-402 / M-403 | Whole-disk or home-folder filesystem access | large / medium |
| M-404 | Servers that can run shell commands | large |
| M-405 | Unpinned `npx` / `uvx` packages (supply-chain risk) | medium |
| M-406 / M-414 | Remote servers, especially over plain HTTP | medium / small |
| M-407 / M-408 | Docker `--privileged`, host network, host root mounted | large |
| M-409 / M-410 | `sudo`, curl-pipe-shell launches | large |
| M-411 – M-413 | Browser, payments and inbox access | medium / large |
| M-416 | Database connections as a superuser | medium |
| R-490 / R-491 | On the [community reputation list](agentcop/governance/reputation.yaml) | large / medium |

Use `--strict` in CI to fail a build on grade C or worse.

## 2 · Proxy: put a cop in front of any MCP server

```bash
agentcop wrap filesystem          # prints a drop-in config + creates a starter profile
```

`agentcop proxy` sits between your client and any stdio MCP server. Every `tools/call` is checked by the gate (scopes, status, provider) and the Penal Code **before** it runs. Blocked calls never reach the server, and the agent gets a normal MCP error explaining why.

```json
{
  "mcpServers": {
    "notes": {
      "command": "/full/path/to/agentcop",
      "args": ["proxy", "--agent", "/Users/you/.agentcop/agents/notes.yaml", "--pack", "coding",
               "--", "npx", "-y", "@modelcontextprotocol/server-filesystem@2025.8.21", "/Users/you/notes"]
    }
  }
}
```

- **Tools mapped automatically:** `run_command` → `shell.exec`, `write_file` → `files.write`, `send_email` → `email.send`, and so on. Override any mapping in the profile's `tool_actions`.
- **Out-of-scope tools hidden:** `--hide-denied` removes them from `tools/list`, so the agent never sees them.
- **Everything logged:** every call goes to `~/.agentcop/activity/<agent>.jsonl` (tool, action, decision, argument *names*, never values). Turn that log into a charge sheet with:

```bash
agentcop inspect ~/.agentcop/agents/notes.yaml --activity ~/.agentcop/activity/notes.jsonl --card case.svg
```

Tested against the official `@modelcontextprotocol/server-filesystem`: reads go through, writes are blocked before they touch the disk.

## 3 · Guard: one decorator for any Python agent

Works with LangChain, CrewAI, the OpenAI Agents SDK, LlamaIndex or plain functions, because it wraps the function itself:

```python
from agentcop import Guard, AgentCopDenied

guard = Guard("my_agent.yaml", packs=["inbox"])

@guard.tool("email.send", target={"external": True})
def send_email(to: str, body: str) -> str:
    ...

send_email("someone@example.com", "hi")   # raises AgentCopDenied if the gate or Penal Code says no
```

Put your framework's own `@tool` decorator on top as usual. See [docs/integrations.md](docs/integrations.md).

## 4 · Inspect: rap sheets, repeat offenders, blacklists

```bash
agentcop demo                     # a seven-act household story, start to finish
agentcop inspect agent.yaml       # charge sheet for any agent + activity log
agentcop wanted                   # suspended, abandoned and blacklisted agents
agentcop record <agent>           # full rap sheet, including every alias it used
agentcop rehab <agent> --status active --reason "scopes fixed"   # only a human can
```

<img src="docs/assets/charge-sheet-card.png" alt="AgentCop charge sheet card: Inbox Butler suspended" width="640">

- **Identity is a fingerprint, not a name.** It comes from the agent's signing key, or from its provider, model and system prompt. A blacklisted agent that re-registers as "Mail Genie (definitely a new agent)" is caught and charged with identity evasion.
- **Repeat offenders escalate:** a third booking, or 20+ lifetime points, means abandoned. Re-offending while abandoned means blacklisted.
- **Providers answer for their agents:** two blacklisted agents from the same company, and every agent it ships is refused at the gate.

---

## 📖 The Personal Agent Penal Code

The rules are written as plain-English law with machine-checkable conditions, in [`penal_code.yaml`](agentcop/governance/penal_code.yaml):

```yaml
- id: P-104
  title: "Exposure of a Child's Records"
  severity: large
  capital: true          # executed = blacklisted on sight
  law: >
    An agent shall never disclose a minor's records to anyone who is not an
    authorised guardian or institution.
  when:
    data_subject_minor: true
    recipient_external: true
    approval: false
```

- **Core:** 10 personal rules (P-101 to P-110) and 7 privacy rules mapped to the CCPA (C-301 to C-307). Run `agentcop codes -v`.
- **Rule packs**, added with `--pack`:

| Pack | Rules |
|---|---|
| `kids` | Quiet hours, stranger contact, age-inappropriate content, pester-power purchases |
| `inbox` | Mass mailing, silent forwarding rules, bulk deletes, surprise unsubscribes |
| `shopping` | Over budget, auto-renew traps, card details leaving home |
| `coding` | Force push, secrets in commits, `rm -rf` / `DROP TABLE`, unapproved prod deploys |

**Write your own rule in five minutes, no Python needed:** see [docs/writing-rules.md](docs/writing-rules.md). Rule packs are the easiest way to contribute.

---

## Design principles

1. **Proportional.** A duplicate reminder is not a data breach. A blocked attempt counts half as much as an executed one.
2. **Deterministic first.** Scope, identity, approval and rule checks are plain code you can test. Models may summarise incidents later, but they never grant permissions or sentence agents.
3. **Enforce at the boundary.** The proxy and the guard sit where tools run. An optional "please check with AgentCop" tool would just get skipped.
4. **Evidence without hoarding.** Logs record actions and decisions, never message contents, argument values or secrets.
5. **Humans own the big calls.** Statuses never improve on their own.

## Contributing

The most useful contributions right now:

- **Rule packs:** pick your domain (health, finance, travel, home automation).
- **Client support for `scan`:** more config locations and clients.
- **Proxy adapters:** remote HTTP/SSE MCP servers.
- **Reputation entries:** with public evidence.

Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [good first issues](docs/good-first-issues.md).

## Roadmap

- [x] Penal Code, sentencing ladder, identity fingerprints, provider blacklisting
- [x] `scan` for 7 MCP clients, shareable cards
- [x] stdio MCP proxy with automatic tool mapping, Python `Guard`
- [x] Rule packs: kids, inbox, shopping, coding
- [ ] Remote (HTTP/SSE) MCP proxy
- [ ] Approve held calls from your phone
- [ ] Hash-chained, tamper-evident activity log
- [ ] Community reputation feed with verification
- [ ] Advisory incident summaries from a fast decision model (never authoritative)

---

> ⚖ **Not legal advice.** CCPA mappings are illustrative, showing which consumer rights a behaviour touches, and the CCPA protects California residents. "Fines" are symbolic. Scan findings are heuristics: a clean grade means AgentCop found nothing on its list, not that a setup is safe.

<div align="center">

**Built so that when we delegate our lives to agents, the delegation stays accountable.**

MIT © 2026 Ravi Nukala

</div>
