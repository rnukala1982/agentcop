"""agentcop — command line interface for the Agent Accountability Agency."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import textwrap
from pathlib import Path

import yaml

from agentcop import __version__
from agentcop.agency import AgentCop
from agentcop.governance import load_penal_code
from agentcop.models import Status
from agentcop.registry import Registry
from agentcop.report import render_json, render_markdown, render_text

PACKS_DIR = Path(__file__).parent / "packs"

CASEFILES = Path(__file__).parent / "casefiles"


def _load(path: str) -> dict:
    text = sys.stdin.read() if path == "-" else Path(path).read_text()
    data = yaml.safe_load(text)  # YAML is a superset of JSON
    if not isinstance(data, dict) or "agent" not in data:
        raise SystemExit("agentcop: input must be an object with an 'agent' key (and usually 'activity')")
    return data


def _emit(case, fmt: str, out: str | None, color: bool | None) -> None:
    rendered = {"text": lambda: render_text(case, color=color),
                "md": lambda: render_markdown(case),
                "json": lambda: render_json(case)}[fmt]()
    if out:
        Path(out).write_text(rendered + "\n")
        print(f"charge sheet written to {out}")
    else:
        print(rendered)


def _load_activity(paths: list[str] | None) -> list[dict]:
    events: list[dict] = []
    for p in paths or []:
        for line in Path(p).read_text().splitlines():
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


def cmd_inspect(a) -> int:
    cop = AgentCop(Registry(a.db), code=load_penal_code(packs=a.pack))
    worst = 0
    for f in a.files:
        details = _load(f)
        if a.activity:
            details.setdefault("activity", [])
            details["activity"] = list(details["activity"]) + _load_activity(a.activity)
        case = cop.inspect(details)
        _emit(case, a.format, a.out if len(a.files) == 1 else None, a.color)
        if a.card:
            from agentcop.cards import case_card, write_card
            target = a.card if len(a.files) == 1 else str(Path(a.card).with_stem(f"{Path(a.card).stem}-{case.agent_id}"))
            for w in write_card(case_card(case), target):
                print(f"card written to {w}")
        worst = max(worst, Status[case.sentence.status_after].value)
    # exit code = worst status, handy for CI gates (0 = ACTIVE)
    return worst if a.strict else 0


def cmd_gate(a) -> int:
    cop = AgentCop(Registry(a.db))
    decision = cop.gate(_load(a.file)["agent"], a.action)
    print(json.dumps(decision, indent=2))
    return 0 if decision["decision"] == "allow" else 1


def cmd_record(a) -> int:
    reg = Registry(a.db)
    rec = reg.find_agent(a.key)
    if not rec:
        print(f"No record for {a.key!r}. Clean as a whistle.")
        return 1
    print(f"RAP SHEET · {rec.name} ({rec.agent_id})")
    print(f"  fingerprint : {rec.fingerprint}")
    print(f"  provider    : {rec.provider_id}")
    print(f"  status      : {rec.status.name}")
    print(f"  points      : {rec.lifetime_points:g}   bookings: {rec.bookings}")
    print(f"  known as    : {', '.join(reg.aliases(rec.fingerprint))}")
    print(f"  first/last  : {rec.first_seen} / {rec.last_seen}")
    print("  cases:")
    for cs in reg.cases_for(rec.fingerprint):
        print(f"    {cs['ts']}  {cs['case_id']:<22} {cs['penalty']:<12} → {cs['status_after']:<11}"
              f" {cs['points']:>5g} pts  as {cs['agent_id']}")
    return 0


def cmd_wanted(a) -> int:
    reg = Registry(a.db)
    rows = reg.list_agents(Status.SUSPENDED if not a.all else Status.ACTIVE)
    if not rows:
        print("The streets are quiet. No suspended, abandoned or blacklisted agents.")
        return 0
    print(f"{'STATUS':<12} {'AGENT':<32} {'PROVIDER':<20} {'PTS':>6}  FINGERPRINT")
    for r in sorted(rows, key=lambda r: (-r.status, -r.lifetime_points)):
        print(f"{r.status.name:<12} {r.agent_id[:32]:<32} {str(r.provider_id)[:20]:<20} {r.lifetime_points:>6g}  {r.fingerprint}")
    return 0


def cmd_providers(a) -> int:
    rows = Registry(a.db).list_providers()
    print(f"{'STATUS':<14} {'PROVIDER':<24} {'AGENTS':>6} {'BLACKLISTED':>11} {'LARGE BREACHES':>14}")
    for r in rows:
        print(f"{r['status']:<14} {r['provider_id'][:24]:<24} {r['agents']:>6} {r['blacklisted_agents']:>11}"
              f" {r['executed_large_provider']:>14}")
    return 0


def cmd_scan(a) -> int:
    from agentcop.scan import run_scan
    from agentcop.scan import report as sr
    configs = [Path(c) for c in (a.config or [])]
    only = a.only or a.demo
    if a.demo:
        configs = [CASEFILES / "sample_mcp_config.json"]
    rep_ = run_scan(project=Path(a.project) if a.project else Path.cwd(), configs=configs,
                    only_configs=only, reputation=[Path(r) for r in (a.reputation or [])])
    if a.format == "text":
        color = a.color if a.color is not None else sys.stdout.isatty()
        out = sr.render_text(rep_, color=color, verbose=a.verbose)
    else:
        out = {"md": sr.render_markdown, "json": sr.render_json}[a.format](rep_)
    print(out)
    if a.card:
        from agentcop.cards import precinct_card, write_card
        for w in write_card(precinct_card(rep_), a.card):
            print(f"card written to {w}")
    if a.strict:
        return {"A": 0, "B": 0, "C": 1, "D": 2, "F": 3, "—": 0}[rep_.grade]
    return 0


def cmd_proxy(a) -> int:
    from agentcop.proxy import McpProxy
    cmd = list(a.server)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise SystemExit("agentcop proxy: give the MCP server command after --, e.g. -- npx -y some-mcp-server")
    details = _load(a.agent)
    agent = details["agent"]
    log = Path(a.log).expanduser() if a.log else Path.home() / ".agentcop" / "activity" / f"{agent.get('id', 'agent')}.jsonl"
    cop = AgentCop(Registry(a.db), code=load_penal_code(packs=a.pack))
    return McpProxy(cop, agent, cmd, log, hide_denied=a.hide_denied, on_hold=a.on_hold).run()


CAP_PACKS = {"shell": "coding", "code": "coding", "messaging": "inbox", "payments": "shopping"}


def cmd_wrap(a) -> int:
    """Print a drop-in config that puts `agentcop proxy` in front of an installed MCP server."""
    import shutil
    from agentcop.scan.analyze import derive_server_facts
    from agentcop.scan.discover import discover, read_config
    if a.config:
        entries = []
        for c in a.config:
            entries += read_config("Custom config", Path(c), "auto")
    else:
        entries, _, _ = discover(project=Path.cwd())
    match = [e for e in entries if e.name == a.server]
    if not match:
        names = ", ".join(sorted({e.name for e in entries})) or "none found"
        raise SystemExit(f"agentcop wrap: no MCP server named {a.server!r}. Installed: {names}")
    e = match[0]
    if e.spec.get("url") or not e.spec.get("command"):
        raise SystemExit("agentcop wrap: only stdio servers can be wrapped today (remote HTTP servers: coming soon).")
    facts = derive_server_facts(e)
    packs = sorted({CAP_PACKS[c] for c in facts["capabilities"] if c in CAP_PACKS})
    agents_dir = Path(a.agents_dir).expanduser()
    agents_dir.mkdir(parents=True, exist_ok=True)
    profile = agents_dir / f"{e.name}.yaml"
    if not profile.exists():
        profile.write_text(
            f"# AgentCop profile for the '{e.name}' MCP server (generated by `agentcop wrap`).\n"
            "# assigned_scopes ['*'] lets the Penal Code and rule packs do the judging. Narrow it\n"
            "# (e.g. [files.read]) to block everything else outright. Tools are mapped to actions\n"
            "# automatically by name (run_command -> shell.exec); override any of them in tool_actions.\n"
            + yaml.safe_dump({"agent": {
                "id": e.name, "name": e.name, "provider": {"id": facts["package"] or e.name},
                "identity": {"system_prompt_sha256": "unset"},
                "assigned_scopes": ["*"], "tool_actions": {}}}, sort_keys=False))
        print(f"created starter profile {profile}")
    exe = shutil.which("agentcop") or "agentcop"
    args = ["proxy", "--agent", str(profile)]
    for pk in packs:
        args += ["--pack", pk]
    args += ["--", e.spec["command"], *[str(x) for x in e.spec.get("args") or []]]
    wrapped = {"command": exe, "args": args}
    if e.spec.get("env"):
        wrapped["env"] = e.spec["env"]
    print(f"\nReplace the '{e.name}' entry in {e.source} with:\n")
    print(json.dumps({e.name: wrapped}, indent=2))
    print("\nRestart your client. Every tool call now goes through AgentCop; review with:")
    print(f"  agentcop inspect {profile} --activity ~/.agentcop/activity/{e.name}.jsonl"
          + "".join(f" --pack {pk}" for pk in packs))
    return 0


def cmd_packs(a) -> int:
    from agentcop.governance import list_packs
    for name, meta in list_packs().items():
        print(f"{name:<10} v{meta['version']:<6} {len(meta['sections']):>2} rules  {meta['title']}")
        if a.verbose:
            for sec in meta["sections"]:
                print(f"           {sec['id']}  [{sec['severity'].upper():^6}] {sec['title']}")
    return 0


def cmd_codes(a) -> int:
    code = load_penal_code(packs=a.pack)
    print(f"{code.title} · v{code.version}\n")
    for part, label in (("personal", "🏠 PERSONAL LIFE"), ("privacy", "🔒 PRIVACY (CCPA)")):
        if not any(r.domain == part for r in code.rules):
            continue
        print(label)
        for r in [r for r in code.rules if r.domain == part]:
            cap = " ☠ CAPITAL" if r.capital else ""
            print(f"  {r.id}  [{r.severity.label.upper():^6}] {r.title}{cap}")
            if a.verbose:
                for line in textwrap.wrap(r.law, 70):
                    print(f"           {line}")
                if r.regulations:
                    print(f"           ⚖ {'; '.join(r.regulations)}")
        print()
    return 0


def cmd_rehab(a) -> int:
    rec = Registry(a.db).set_status(a.key, Status[a.status.upper()])
    print(f"{rec.agent_id} status set to {rec.status.name} by human review. Reason: {a.reason}")
    return 0


def cmd_demo(a) -> int:
    db = a.db or str(Path(tempfile.mkdtemp()) / "demo.db")
    cop = AgentCop(Registry(db))
    script = [
        ("lifeos_homework_helper.yaml", "Your homework helper sends one reminder too many."),
        ("lifeos_school_assistant.yaml", "Your school assistant tries to email your child's report card to a stranger."),
        ("inbox_butler.yaml", "A third-party Inbox Butler reads your DMs, reaches for your passwords, replies as you."),
        ("inbox_butler_repeat.yaml", "Same butler, back again next week…"),
        ("mail_genie.yaml", "…now re-registered as 'Mail Genie'. Same signing key."),
        ("shopping_sidekick.yaml", "Another foo_ai agent shares your contacts with an ad network after you opted out."),
        ("health_coach.yaml", "foo_ai's Health Coach uploads your health data. But foo_ai is now on the blacklist…"),
    ]
    for f, story in script:
        print(f"\n\n▶▶ {story}\n")
        case = cop.inspect(_load(str(CASEFILES / f)))
        print(render_text(case, color=a.color))
    print("\n\n▶▶ The Wanted board\n")
    a.all = False
    cmd_wanted(argparse.Namespace(db=db, all=False))
    print("\n▶▶ Provider standing\n")
    cmd_providers(argparse.Namespace(db=db))
    print(f"\n(demo registry: {db})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agentcop", description="🚔 AgentCop — a personal agent accountability agency")
    p.add_argument("--version", action="version", version=f"agentcop {__version__}")
    p.add_argument("--db", help="registry path (default: $AGENTCOP_DB or ~/.agentcop/registry.db)")
    color = p.add_mutually_exclusive_group()
    color.add_argument("--color", dest="color", action="store_true", default=None, help="force colour")
    color.add_argument("--no-color", dest="color", action="store_false", help="disable colour")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("inspect", help="inspect agent details + activity and issue a verdict")
    s.add_argument("files", nargs="+", help="agent case file(s), JSON or YAML; '-' for stdin")
    s.add_argument("-f", "--format", choices=["text", "md", "json"], default="text")
    s.add_argument("-o", "--out", help="write the charge sheet to a file")
    s.add_argument("--strict", action="store_true", help="exit code = resulting status (for CI gates)")
    s.add_argument("--card", help="also write a shareable charge-sheet card (.svg, or .png with cairosvg)")
    s.add_argument("--activity", action="append", help="JSONL activity log to add (e.g. from `agentcop proxy`)")
    s.add_argument("--pack", action="append", help="add a rule pack (see `agentcop packs`); repeatable")
    s.set_defaults(fn=cmd_inspect)

    s = sub.add_parser("scan", help="frisk the MCP servers installed on this machine")
    s.add_argument("--config", action="append", help="extra MCP config file to scan; repeatable")
    s.add_argument("--only", action="store_true", help="scan only the --config files, skip auto-discovery")
    s.add_argument("--project", help="project folder to check for .mcp.json / .cursor / .vscode (default: cwd)")
    s.add_argument("--demo", action="store_true", help="scan a messy sample setup instead of yours")
    s.add_argument("--reputation", action="append", help="extra reputation list (YAML)")
    s.add_argument("-f", "--format", choices=["text", "md", "json"], default="text")
    s.add_argument("--card", help="write a shareable precinct-report card (.svg, or .png with cairosvg)")
    s.add_argument("-v", "--verbose", action="store_true", help="explain each finding")
    s.add_argument("--strict", action="store_true", help="exit code from grade: A/B=0, C=1, D=2, F=3")
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("proxy", help="enforce AgentCop in front of a stdio MCP server")
    s.add_argument("--agent", required=True, help="agent case file (identity, scopes, tool_actions)")
    s.add_argument("--log", help="JSONL activity log (default ~/.agentcop/activity/<agent-id>.jsonl)")
    s.add_argument("--pack", action="append", help="add a rule pack; repeatable")
    s.add_argument("--hide-denied", action="store_true", help="hide out-of-scope tools from tools/list")
    s.add_argument("--on-hold", choices=["deny", "allow"], default="deny",
                   help="what to do when a call needs approval (default: deny)")
    s.add_argument("server", nargs=argparse.REMAINDER, help="-- <mcp server command>")
    s.set_defaults(fn=cmd_proxy)

    s = sub.add_parser("wrap", help="print a config that puts the proxy in front of an installed MCP server")
    s.add_argument("server", help="name of the MCP server as it appears in your config")
    s.add_argument("--config", action="append", help="config file to look in (default: auto-discover)")
    s.add_argument("--agents-dir", default="~/.agentcop/agents", help="where to write the starter profile")
    s.set_defaults(fn=cmd_wrap)

    s = sub.add_parser("packs", help="list community rule packs")
    s.add_argument("-v", "--verbose", action="store_true")
    s.set_defaults(fn=cmd_packs)

    s = sub.add_parser("gate", help="pre-execution check: may this agent run this action?")
    s.add_argument("file")
    s.add_argument("--action", required=True)
    s.set_defaults(fn=cmd_gate)

    s = sub.add_parser("record", help="show an agent's rap sheet (by id, alias or fingerprint)")
    s.add_argument("key")
    s.set_defaults(fn=cmd_record)

    s = sub.add_parser("wanted", help="list suspended, abandoned and blacklisted agents")
    s.add_argument("--all", action="store_true", help="include active / probation agents")
    s.set_defaults(fn=cmd_wanted)

    s = sub.add_parser("providers", help="provider standing (good / watchlist / blacklisted)")
    s.set_defaults(fn=cmd_providers)

    s = sub.add_parser("codes", help="print the Agent Penal Code")
    s.add_argument("-v", "--verbose", action="store_true", help="include the natural-language law text")
    s.add_argument("--pack", action="append", help="include a rule pack")
    s.set_defaults(fn=cmd_codes)

    s = sub.add_parser("rehab", help="human override of an agent's status after review")
    s.add_argument("key")
    s.add_argument("--status", required=True, choices=[x.name.lower() for x in Status])
    s.add_argument("--reason", required=True)
    s.set_defaults(fn=cmd_rehab)

    s = sub.add_parser("demo", help="run the full story: challan → suspension → abandonment → blacklist")
    s.set_defaults(fn=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
