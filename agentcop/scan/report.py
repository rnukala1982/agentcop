"""Render a PrecinctReport as terminal text, Markdown or JSON."""
from __future__ import annotations

import json
import textwrap

from agentcop.report import COLORS
from agentcop.scan import PrecinctReport

STAMP = {
    "SUSPENSION": ("red", "SUSPENDED"),
    "CITATION": ("magenta", "CITATION "),
    "CHALLAN": ("yellow", "CHALLAN  "),
    "CLEARED": ("green", "CLEARED  "),
}
SEV_COLOR = {"small": "yellow", "medium": "magenta", "large": "red"}
GRADE_COLOR = {"A": "green", "B": "green", "C": "yellow", "D": "red", "F": "white_on_red", "—": "dim"}


def render_text(rep: PrecinctReport, color: bool = True, width: int = 78, verbose: bool = False) -> str:
    def c(t: str, *s: str) -> str:
        return "".join(COLORS[x] for x in s) + t + COLORS["reset"] if color else t

    k = rep.counts
    out = ["═" * width,
           c(" 🚔 AGENTCOP PRECINCT REPORT", "bold") + c(f"   {rep.scanned_at}", "dim"),
           "═" * width]
    if not rep.servers:
        out.append(" No MCP servers found. Checked: Claude Desktop, Claude Code, Cursor, Windsurf,")
        out.append(" VS Code, Gemini CLI, Codex CLI. Point at a file with --config PATH.")
        out.append("═" * width)
        return "\n".join(out)
    out.append(f" Grade        : {c(' ' + rep.grade + ' ', GRADE_COLOR[rep.grade], 'bold')}")
    out.append(f" Frisked      : {k['servers']} MCP servers from {len(rep.files_read)} config file(s)")
    out.append(f" Verdicts     : {c(str(k['SUSPENSION']) + ' suspended', 'red')} · "
               f"{c(str(k['CITATION']) + ' citations', 'magenta')} · "
               f"{c(str(k['CHALLAN']) + ' challans', 'yellow')} · {c(str(k['CLEARED']) + ' cleared', 'green')}")
    out.append("─" * width)
    for s in rep.servers:
        col, label = STAMP[s.penalty]
        caps = ", ".join(s.capabilities) or "—"
        out.append(f" {c('[' + label + ']', col, 'bold')} {c(s.name, 'bold')}  {c('(' + s.client + ')', 'dim')}")
        out.append(c(f"     {s.transport} · {s.launch}", "dim"))
        out.append(c(f"     can touch: {caps}", "blue"))
        for f in s.findings:
            ev = f" — {f.evidence}" if f.evidence else ""
            out.append(f"     {c('•', SEV_COLOR[f.severity])} {f.rule_id} {f.title}"
                       f" {c('[' + f.severity + ']', SEV_COLOR[f.severity])}{c(ev, 'dim')}")
            if verbose:
                for line in textwrap.wrap(f.law, width - 10):
                    out.append(c(f"         {line}", "dim"))
            out.append(c(f"         → {f.advice}", "green"))
        out.append("")
    if rep.errors:
        out.append(c(" Could not read:", "yellow"))
        out += [f"   {e}" for e in rep.errors]
    out.append("─" * width)
    out.append(c(" Share it:  agentcop scan --card precinct.svg      Fix it:  agentcop proxy …", "dim"))
    out.append("═" * width)
    return "\n".join(out)


def render_markdown(rep: PrecinctReport) -> str:
    k = rep.counts
    lines = [f"# 🚔 AgentCop Precinct Report — Grade **{rep.grade}**", "",
             f"{k['servers']} MCP servers frisked · {k['SUSPENSION']} suspended · {k['CITATION']} citations · "
             f"{k['CHALLAN']} challans · {k['CLEARED']} cleared", "",
             "| Verdict | Server | Client | Can touch | Findings |", "| --- | --- | --- | --- | --- |"]
    for s in rep.servers:
        finds = "<br>".join(f"{f.rule_id} {f.title} ({f.severity})" for f in s.findings) or "—"
        lines.append(f"| {s.penalty} | `{s.name}` | {s.client} | {', '.join(s.capabilities) or '—'} | {finds} |")
    lines += ["", "_Static scan: nothing was executed. Secrets are never printed._"]
    return "\n".join(lines)


def render_json(rep: PrecinctReport) -> str:
    return json.dumps(rep.to_dict(), indent=2)
