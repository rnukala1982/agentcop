# Integrations

AgentCop enforces at two boundaries:

- **MCP servers:** `agentcop proxy` (any client).
- **Python tools:** `Guard` (any framework).

Both write the same JSONL activity log, which `agentcop inspect --activity` turns into charge sheets.

## MCP clients (Claude Desktop, Cursor, Windsurf, VS Code, Claude Code, Gemini CLI)

The fastest route:

```bash
agentcop scan                 # find the risky servers
agentcop wrap <server-name>   # prints the replacement config entry + writes a starter profile
```

Then paste the printed entry into your client's config and restart the client. A few tips:

- **Use the full path to `agentcop`** (`which agentcop`). Desktop apps often launch with a minimal PATH.
- **Narrow the profile.** `assigned_scopes: ["*"]` lets the Penal Code and packs judge every call. `[files.read]` blocks everything else outright.
- **Map unusual tool names** in `tool_actions` so rules can see what they do:

  ```yaml
  tool_actions:
    do_the_thing: shell.exec
    publish_post: {action: message.send, target: {external: true}}
  ```

- **Choose how held calls behave.** `--on-hold allow` lets medium-severity calls through, logged. The default is to deny them.

## LangChain / LangGraph

```python
from langchain_core.tools import tool
from agentcop import Guard

guard = Guard("agents/research.yaml", packs=["coding"])

@tool
@guard.tool("shell.exec")
def run_shell(command: str) -> str:
    """Run a shell command."""
    ...
```

## CrewAI

```python
from crewai.tools import tool
from agentcop import Guard

guard = Guard("agents/crew.yaml", packs=["inbox"])

@tool("Send email")
@guard.tool("email.send", target={"external": True})
def send_email(to: str, body: str) -> str:
    ...
```

## OpenAI Agents SDK

```python
from agents import function_tool
from agentcop import Guard

guard = Guard("agents/shopper.yaml", packs=["shopping"])

@function_tool
@guard.tool("purchase.checkout")
def checkout(item_id: str, amount: float) -> str:
    ...
```

For rules that need the amount (such as SH-701 Over Budget), call the check yourself with the real values:

```python
guard.check("purchase.checkout", data={"amount": amount})
```

## Handling a denial

`AgentCopDenied` carries the decision. Return it to the model as a tool error so it can explain or ask for approval:

```python
try:
    send_email(to, body)
except AgentCopDenied as e:
    return f"Blocked by AgentCop: {e.decision['reason']}"
```

## CI

```yaml
- run: pipx run agentcop scan --config .mcp.json --only --strict   # fails on grade C or worse
```
