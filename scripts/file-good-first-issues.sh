#!/usr/bin/env bash
# Opens the starter issues listed in docs/good-first-issues.md. Requires `gh auth login`.
set -euo pipefail
repo="${1:-rnukala1982/agentcop}"
gh label create "good first issue" --repo "$repo" --color 7057ff --force >/dev/null
for l in rules scan proxy cards docs; do gh label create "$l" --repo "$repo" --force >/dev/null; done
issue() { gh issue create --repo "$repo" --title "$1" --label "good first issue" --label "$2" --body "$3"; }
issue "Rule pack: health" rules "Add agentcop/packs/health.yaml: sharing symptoms or prescriptions externally, booking or cancelling appointments without approval. See docs/writing-rules.md."
issue "Rule pack: finance" rules "Add agentcop/packs/finance.yaml: transfers between accounts, opening credit lines, trading — all requiring approval. See docs/writing-rules.md."
issue "Rule pack: travel" rules "Add agentcop/packs/travel.yaml: bookings without approval, passport/ID data leaving home. See docs/writing-rules.md."
issue "Rule pack: home" rules "Add agentcop/packs/home.yaml: unlocking doors, disabling alarms or cameras, changing thermostat schedules without approval."
issue "scan: Zed and JetBrains config locations" scan "Teach agentcop/scan/discover.py where Zed and JetBrains AI Assistant keep MCP server config. Add a fixture test."
issue "scan: flag unpinned Git-URL launches" scan "Flag servers launched with npx github:user/repo or git+https URLs without a commit/tag pin (new rule in scan_rules.yaml)."
issue "scan: Windows path handling" scan "Make _fs_flags in agentcop/scan/analyze.py recognise C:\\\\Users\\\\<name> and %USERPROFILE% correctly; add tests."
issue "proxy: map Slack, Notion and Linear tool names" proxy "Extend INFER in agentcop/proxy.py so common Slack/Notion/Linear MCP tool names map to message.send, docs.write, etc. Add test cases."
issue "cards: light theme" cards "Add --card-theme light for scan/inspect cards in agentcop/cards.py."
issue "docs: 2-minute screencast" docs "Record scan → wrap → a blocked tool call in Claude Desktop or Cursor, and add it to the README."
