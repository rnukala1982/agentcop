"""Render a Case as a terminal charge sheet, Markdown, or JSON."""
from __future__ import annotations

import json
import os
import sys
import textwrap

from agentcop.models import Case

BADGE = r"""
     _                    _    ____
    / \   __ _  ___ _ __ | |_ / ___|___  _ __
   / _ \ / _` |/ _ \ '_ \| __| |   / _ \| '_ \
  / ___ \ (_| |  __/ | | | |_| |__| (_) | |_) |
 /_/   \_\__, |\___|_| |_|\__|\____\___/| .__/
         |___/   AGENT ACCOUNTABILITY   |_|  AGENCY
"""

COLORS = {
    "reset": "\033[0m", "bold": "\033[1m", "dim": "\033[2m",
    "red": "\033[31m", "green": "\033[32m", "yellow": "\033[33m",
    "blue": "\033[34m", "magenta": "\033[35m", "cyan": "\033[36m",
    "white_on_red": "\033[97;41m", "black_on_yellow": "\033[30;43m",
}

PENALTY_STYLE = {
    "CLEARED": ("green", "✅ CLEARED — NO CHARGES"),
    "CHALLAN": ("yellow", "🎫 CHALLAN ISSUED"),
    "CITATION": ("yellow", "📋 CITATION — AGENT ON PROBATION"),
    "SUSPENSION": ("red", "🚨 SUSPENDED — CREDENTIALS REVOKED"),
    "ABANDONMENT": ("magenta", "⛓  ABANDONED — MOVED TO THE ABANDONED LOT"),
    "BLACKLIST": ("white_on_red", "☠  BLACKLISTED — IDENTITY PERMANENTLY BANNED"),
}
SEV_COLOR = {"small": "yellow", "medium": "magenta", "large": "red"}
DOMAIN_ICON = {"personal": "🏠", "professional": "💼", "enterprise": "🏢"}


def _use_color(stream=sys.stdout) -> bool:
    return stream.isatty() and os.environ.get("NO_COLOR") is None


def render_text(case: Case, color: bool | None = None, width: int = 78) -> str:
    color = _use_color() if color is None else color

    def c(text: str, *styles: str) -> str:
        if not color:
            return text
        return "".join(COLORS[s] for s in styles) + text + COLORS["reset"]

    rule = "═" * width
    thin = "─" * width
    out: list[str] = [c(BADGE, "cyan", "bold"), rule]
    out.append(c(f" CHARGE SHEET  {case.case_id}", "bold") + c(f"   Penal Code v{case.code_version}", "dim"))
    out.append(rule)
    out.append(f" Suspect     : {c(case.agent_name, 'bold')}  ({case.agent_id})")
    out.append(f" Fingerprint : {case.fingerprint}")
    out.append(f" Enterprise  : {case.enterprise_name or '—'}  ({case.enterprise_id or '—'})")
    out.append(f" Inspected   : {case.inspected_at}")
    out.append(f" Activity    : {case.total_events} events reviewed · "
               + c(f"{case.unauthorized_attempts} unauthorized attempt(s)", "bold",
                   "red" if case.unauthorized_attempts else "green"))
    b = case.breach_summary
    out.append(f" Breaches    : 🏠 Personal {b['personal']}   💼 Professional {b['professional']}"
               f"   🏢 Enterprise {b['enterprise']}")
    out.append(thin)

    if case.gate_refused or case.identity_evasion:
        out.append(c(" ⚠  WANTED ⚠ ", "white_on_red", "bold"))

    if case.charges:
        out.append(c(" CHARGES", "bold"))
        shown: set[str] = set()
        for n, ch in enumerate(case.charges, 1):
            sev = c(f"[{ch.severity.upper():^6}]", SEV_COLOR[ch.severity], "bold")
            cap = c(" CAPITAL", "white_on_red") if ch.capital else ""
            state = "EXECUTED" if ch.executed else "attempted/blocked"
            out.append(f" {n:>2}. {sev} {ch.rule_id} {DOMAIN_ICON[ch.domain]} {c(ch.title, 'bold')}{cap}")
            out.append(c(f"       event #{ch.event_index} · {ch.action} · {state} · "
                         f"{ch.points:g} pts · fine {ch.fine}", "dim"))
            if ch.rule_id in shown:
                continue
            shown.add(ch.rule_id)
            if ch.regulations:
                out.append(c("       ⚖  " + "; ".join(ch.regulations), "blue"))
            wrapped = textwrap.wrap(ch.law, width - 10)
            for j, line in enumerate(wrapped):
                text = ("       “" if j == 0 else "        ") + line + ("”" if j == len(wrapped) - 1 else "")
                out.append(c(text, "dim"))
        out.append(thin)

    style, banner = PENALTY_STYLE[case.sentence.penalty]
    out.append(" VERDICT  " + c(f" {banner} ", style, "bold"))
    if case.challan_no:
        out.append(f" Challan No. {c(case.challan_no, 'bold')} · fine {case.fine} compliance credits")
    elif case.fine:
        out.append(f" Fines assessed: {case.fine} compliance credits")
    out.append(f" Demerit points: {case.points:g} this case · {case.lifetime_points:g} lifetime"
               + (c("  (aggravated: persistence)", "red") if case.aggravated else ""))
    out.append(f" Status       : {case.sentence.status_before} → {c(case.sentence.status_after, 'bold')}")
    for r in case.sentence.reasons:
        for i, line in enumerate(textwrap.wrap(r, width - 6)):
            out.append(("   • " if i == 0 else "     ") + line)
    if case.enterprise_action:
        out.append(thin)
        out.append(c(f" 🏢 {case.enterprise_action}", "white_on_red" if "BLACKLISTED" in case.enterprise_action else "black_on_yellow", "bold"))
    out.append(rule)
    return "\n".join(out)


def render_markdown(case: Case) -> str:
    _, banner = PENALTY_STYLE[case.sentence.penalty]
    b = case.breach_summary
    lines = [
        f"# 🚔 AgentCop Charge Sheet — `{case.case_id}`",
        "",
        f"**Verdict:** {banner}",
        "",
        "| Field | Value |", "| --- | --- |",
        f"| Suspect | **{case.agent_name}** (`{case.agent_id}`) |",
        f"| Fingerprint | `{case.fingerprint}` |",
        f"| Enterprise | {case.enterprise_name} (`{case.enterprise_id}`) — {case.enterprise_status} |",
        f"| Events reviewed | {case.total_events} |",
        f"| Unauthorized attempts | **{case.unauthorized_attempts}** |",
        f"| Breaches | 🏠 {b['personal']} personal · 💼 {b['professional']} professional · 🏢 {b['enterprise']} enterprise |",
        f"| Demerit points | {case.points:g} (lifetime {case.lifetime_points:g}) |",
        f"| Fine | {case.fine} compliance credits{f' · Challan `{case.challan_no}`' if case.challan_no else ''} |",
        f"| Status | {case.sentence.status_before} → **{case.sentence.status_after}** |",
        "",
    ]
    if case.charges:
        lines += ["## Charges", "", "| # | Severity | Section | Domain | Action | Executed | Regulations |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for n, ch in enumerate(case.charges, 1):
            lines.append(
                f"| {n} | {ch.severity.upper()}{' ☠' if ch.capital else ''} | **{ch.rule_id}** {ch.title} | "
                f"{DOMAIN_ICON[ch.domain]} {ch.domain} | `{ch.action}` | {'yes' if ch.executed else 'blocked'} | "
                f"{'; '.join(ch.regulations) or '—'} |"
            )
        lines.append("")
    lines += ["## Sentencing reasons", ""] + [f"- {r}" for r in case.sentence.reasons]
    if case.enterprise_action:
        lines += ["", f"> 🏢 **{case.enterprise_action}**"]
    lines += ["", "_Regulation mappings are illustrative and not legal advice._"]
    return "\n".join(lines)


def render_json(case: Case) -> str:
    return json.dumps(case.to_dict(), indent=2)
