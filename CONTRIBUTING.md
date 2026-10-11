# Contributing to AgentCop

Thanks for joining the force. AgentCop gets better through contributions in four areas: rules, client support, adapters and reputation reports.

## Quick start

```bash
git clone https://github.com/rnukala1982/agentcop && cd agentcop
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
agentcop demo && agentcop scan --demo
```

## Ways to help, from easiest

1. **Write a rule or a pack.** No Python needed: see [docs/writing-rules.md](docs/writing-rules.md). Every rule needs one test that fires and one that must *not* fire.
2. **Teach `scan` a new client or config location.** Edit `agentcop/scan/discover.py` and add a fixture test in `tests/test_v02.py::test_discover_reads_known_locations`.
3. **Improve the Patrol Manual.** Add a check to `agentcop/governance/scan_rules.yaml`. If it needs a new fact, add it in `agentcop/scan/analyze.py`.
4. **Add a tool-name mapping.** Extend `INFER` in `agentcop/proxy.py` with a test in `test_infer_action`.
5. **Report a bad MCP server or provider.** Open a "Reputation report" issue (rules below).

## Reputation reports

- **Evidence:** public, verifiable evidence is required, such as an advisory, CVE, issue or write-up.
- **Wording:** describe what the software does, not the people behind it.
- **Verdict:** `watchlist` means credible reports under review. `blacklisted` means confirmed malicious, or abandoned with a known unpatched vulnerability.
- **Process:** maintainers verify before merging. Entries can be appealed through an issue.

## Pull requests

- Keep PRs small and focused. One rule pack or one feature is ideal.
- Run `pytest -q` and `pyflakes agentcop tests` before pushing.
- Never commit real secrets, even in fixtures. Use obviously fake values like `sk-demo-NOTAREALKEY…`.
- Logs and charge sheets must never contain message contents, argument values or credentials.

## Code of conduct

By taking part you agree to our [Code of Conduct](CODE_OF_CONDUCT.md).
