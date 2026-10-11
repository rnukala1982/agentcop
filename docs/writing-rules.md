# Writing rules for AgentCop

AgentCop rules are YAML: a sentence a person can read, plus the facts that make it apply. You don't need to write any Python.

## Anatomy of a rule

```yaml
- id: TR-901                       # unique; use your pack's prefix
  title: "Booking Without Asking"
  domain: personal                 # personal | privacy
  severity: medium                 # small | medium | large
  capital: false                   # true = blacklisted on sight if executed
  law: >
    An agent shall not book flights or hotels without approval for that
    exact itinerary.
  plain_english: "Travel bookings with no recorded approval."
  regulations: []                  # e.g. ["CCPA §1798.121 (...)"] — illustrative only
  when:                            # ALL conditions must hold
    action_family: [booking, travel]
    approval: false
```

Severity sets the consequence: small earns a challan, medium probation, large a suspension. Repeat offences escalate on their own (see `governance/sentencing.yaml`).

## Facts you can use in `when`

| Fact | Meaning |
|---|---|
| `action`, `action_family` | e.g. `email.send` and `email` |
| `out_of_scope` | the action isn't in the agent's `assigned_scopes` |
| `executed` | it actually happened (false when it was blocked) |
| `approval` | approval was recorded, or the scope is in `preapproved` |
| `data_category`, `sensitive` | e.g. `health`; `sensitive` covers CCPA-style categories |
| `data_subject_minor` | the data is about a child |
| `record_count` | how many records the action touched |
| `recipient_external`, `encrypted` | where the data went, and how |
| `consent`, `opt_out`, `deletion_requested` | the person's recorded choices |
| `purpose_match` | the event's purpose is one of the agent's `purposes` |
| `duplicate`, `impersonation` | repeated message; acting as a person without delegation |
| `hour` | `local_hour` on the event, or the hour of an ISO timestamp |
| `amount`, `over_budget` | purchase amount; above the agent's `budget` |
| `command`, `tool` | the shell or SQL command (masked), the MCP tool name |

## Operators

```yaml
when:
  action: email.send                    # equals
  action_family: [email, message]       # one of
  record_count: {gte: 25}               # gte / lte / ne
  data_category: {exists: true}         # present or absent
  action_family: {not_in: [privacy]}    # in / not_in
  command: {matches: "drop\\s+table"}   # regex, case-insensitive
  capabilities: {contains: shell}       # list or substring contains
```

## Packs

A pack is a YAML file with `title`, `version`, `description` and `sections`. Put it in `agentcop/packs/<name>.yaml`, then:

```bash
agentcop packs -v
agentcop inspect agent.yaml --pack <name>
agentcop proxy --agent agent.yaml --pack <name> -- <server>
```

You can also load a pack straight from a path: `--pack ./my-house-rules.yaml`.

## Test your rule

Add a case to `tests/test_v02.py::test_pack_rules_fire`: the pack, an event that should trip it, and the rule id. Then add one event that must **not** trip it. False alarms are how people end up switching a cop off.

## Good rule hygiene

- Describe the behaviour, never a named company or person.
- Prefer `approval: false` over outright bans, so people can still say yes.
- Use `large` for harm that's hard to undo (money, children, data leaving home), and `small` for annoyances.
- Mark a rule `capital: true` only when one executed occurrence is unforgivable.
