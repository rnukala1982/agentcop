# Changelog

## 0.2.0 — 2026-10-11

- **`agentcop scan`:** frisks MCP servers from Claude Desktop, Claude Code, Cursor, Windsurf, VS Code, Gemini CLI and Codex CLI against 16 Patrol Manual checks, plus a community reputation list. Gives a grade from A to F. Secrets are never printed.
- **Shareable cards:** `scan --card` and `inspect --card` write 1200×630 SVG cards (PNG with `cairosvg`).
- **`agentcop proxy`:** enforces the gate and Penal Code in front of any stdio MCP server. It maps tools to actions automatically, hides out-of-scope tools, and writes a JSONL activity log. Tested against `@modelcontextprotocol/server-filesystem`.
- **`agentcop wrap`:** prints a drop-in proxied config entry and writes a starter profile.
- **`Guard`:** a decorator for Python tools in any framework.
- **Rule packs:** kids, inbox, shopping and coding, loaded with `--pack`. New rule operators `matches` and `contains`, and new facts `hour`, `amount`, `over_budget`, `command` and `tool`.
- **Defaults:** the registry and logs now live in `~/.agentcop/`.

## 0.1.0 — 2026-10-10

- Personal Agent Penal Code (personal + CCPA privacy), sentencing ladder from challan to blacklist, identity fingerprints, provider blacklisting, gate, demo.
