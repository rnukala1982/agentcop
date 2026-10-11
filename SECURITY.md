# Security policy

AgentCop is a security tool, so bypasses matter.

**Please report privately**, not in a public issue:

- a way for an agent or MCP server to get past `agentcop proxy` or `Guard`
- a way to make `scan` print a secret
- a way to tamper with the registry or activity logs undetected

Email nukala.ravi@gmail.com with the subject "AgentCop security". You'll get an acknowledgement within 72 hours. Fixed issues are credited in the changelog unless you'd rather stay anonymous.

Known limits (not vulnerabilities): `scan` is heuristic, the proxy covers stdio MCP servers only, and tool-name inference is best-effort. Map critical tools explicitly.
