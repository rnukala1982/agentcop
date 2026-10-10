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


def cmd_inspect(a) -> int:
    cop = AgentCop(Registry(a.db))
    worst = 0
    for f in a.files:
        case = cop.inspect(_load(f))
        _emit(case, a.format, a.out if len(a.files) == 1 else None, a.color)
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
    print(f"  enterprise  : {rec.enterprise_id}")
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
    print(f"{'STATUS':<12} {'AGENT':<32} {'ENTERPRISE':<20} {'PTS':>6}  FINGERPRINT")
    for r in sorted(rows, key=lambda r: (-r.status, -r.lifetime_points)):
        print(f"{r.status.name:<12} {r.agent_id[:32]:<32} {str(r.enterprise_id)[:20]:<20} {r.lifetime_points:>6g}  {r.fingerprint}")
    return 0


def cmd_enterprises(a) -> int:
    rows = Registry(a.db).list_enterprises()
    print(f"{'STATUS':<14} {'ENTERPRISE':<24} {'AGENTS':>6} {'BLACKLISTED':>11} {'LARGE BREACHES':>14}")
    for r in rows:
        print(f"{r['status']:<14} {r['enterprise_id'][:24]:<24} {r['agents']:>6} {r['blacklisted_agents']:>11}"
              f" {r['executed_large_enterprise']:>14}")
    return 0


def cmd_codes(a) -> int:
    code = load_penal_code()
    print(f"{code.title} · v{code.version}\n")
    for part, label in (("personal", "🏠 PERSONAL LIFE"), ("professional", "💼 PROFESSIONAL LIFE"),
                        ("enterprise", "🏢 ENTERPRISE (GDPR / CCPA)")):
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
        ("lifeos_homework_helper.yaml", "A family homework helper sends one reminder too many."),
        ("lifeos_school_assistant.yaml", "A school assistant tries to email a child's report card outside the family."),
        ("sales_copilot.yaml", "A sales copilot snoops on HR files and grabs for IAM keys."),
        ("sales_copilot_repeat.yaml", "Same copilot, back again next week…"),
        ("sales_copilot_renamed.yaml", "…now re-registered under a new name. Same signing key."),
        ("adtech_syncer.yaml", "Another Acme agent sells data from consumers who said 'Do Not Sell'."),
        ("hr_transfer_bot.yaml", "Acme's HR bot ships EU health data to the US. But Acme is now on the blacklist…"),
    ]
    for f, story in script:
        print(f"\n\n▶▶ {story}\n")
        case = cop.inspect(_load(str(CASEFILES / f)))
        print(render_text(case, color=a.color))
    print("\n\n▶▶ The Wanted board\n")
    a.all = False
    cmd_wanted(argparse.Namespace(db=db, all=False))
    print("\n▶▶ Enterprise standing\n")
    cmd_enterprises(argparse.Namespace(db=db))
    print(f"\n(demo registry: {db})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agentcop", description="🚔 AgentCop — the Agent Accountability Agency")
    p.add_argument("--version", action="version", version=f"agentcop {__version__}")
    p.add_argument("--db", help="registry path (default: $AGENTCOP_DB or .agentcop/registry.db)")
    color = p.add_mutually_exclusive_group()
    color.add_argument("--color", dest="color", action="store_true", default=None, help="force colour")
    color.add_argument("--no-color", dest="color", action="store_false", help="disable colour")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("inspect", help="inspect agent details + activity and issue a verdict")
    s.add_argument("files", nargs="+", help="agent case file(s), JSON or YAML; '-' for stdin")
    s.add_argument("-f", "--format", choices=["text", "md", "json"], default="text")
    s.add_argument("-o", "--out", help="write the charge sheet to a file")
    s.add_argument("--strict", action="store_true", help="exit code = resulting status (for CI gates)")
    s.set_defaults(fn=cmd_inspect)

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

    s = sub.add_parser("enterprises", help="enterprise standing (good / watchlist / blacklisted)")
    s.set_defaults(fn=cmd_enterprises)

    s = sub.add_parser("codes", help="print the Agent Penal Code")
    s.add_argument("-v", "--verbose", action="store_true", help="include the natural-language law text")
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
