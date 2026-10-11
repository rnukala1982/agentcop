"""Shareable 1200×630 SVG cards — made for screenshots, posts and READMEs."""
from __future__ import annotations

import os
from html import escape
from pathlib import Path

REPO_URL = os.environ.get("AGENTCOP_URL", "github.com/rnukala1982/agentcop")
SANS = "Inter, 'Helvetica Neue', Arial, sans-serif"
MONO = "'JetBrains Mono', 'DejaVu Sans Mono', Menlo, monospace"
STAMP_COLORS = {
    "CLEARED": ("#3ddc84", "transparent", "#3ddc84"),
    "CHALLAN": ("#ffb020", "transparent", "#ffb020"),
    "CITATION": ("#ff8a3d", "transparent", "#ff8a3d"),
    "SUSPENSION": ("#ff3b47", "transparent", "#ff3b47"),
    "ABANDONMENT": ("#c056ff", "transparent", "#c056ff"),
    "BLACKLIST": ("#ffffff", "#ff3b47", "#ff3b47"),
}
STAMP_LABEL = {"CLEARED": "CLEARED", "CHALLAN": "CHALLAN", "CITATION": "CITATION", "SUSPENSION": "SUSPENDED",
               "ABANDONMENT": "ABANDONED", "BLACKLIST": "BLACKLISTED"}
GRADE_FILL = {"A": "#3ddc84", "B": "#8fd14f", "C": "#ffb020", "D": "#ff8a3d", "F": "#ff3b47", "—": "#7d8799"}

SHIELD = ('<path d="M95 6 L178 36 L172 120 C166 168 132 196 95 214 C58 196 24 168 18 120 L12 36 Z" '
          'fill="url(#g)" stroke="#cfe0ff" stroke-width="6"/>'
          '<polygon points="95,52 107,86 143,86 114,107 125,141 95,120 65,141 76,107 47,86 83,86" fill="#ffd34d"/>')


def _frame(body: str, title: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" role="img" aria-label="{escape(title)}">
<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2f7bff"/><stop offset="1" stop-color="#1238a8"/></linearGradient>
  <radialGradient id="sr" cx="0.05" cy="0" r="0.7"><stop offset="0" stop-color="#ff2840" stop-opacity="0.35"/><stop offset="1" stop-color="#ff2840" stop-opacity="0"/></radialGradient>
  <radialGradient id="sb" cx="0.95" cy="0" r="0.7"><stop offset="0" stop-color="#286eff" stop-opacity="0.35"/><stop offset="1" stop-color="#286eff" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1200" height="630" fill="#07090f"/>
<rect width="1200" height="630" fill="url(#sr)"/><rect width="1200" height="630" fill="url(#sb)"/>
<g transform="translate(56,44) scale(0.36)">{SHIELD}</g>
<text x="134" y="88" font-family="{SANS}" font-weight="900" font-size="34" fill="#e8ecf4" letter-spacing="1">AGENTCOP</text>
<text x="134" y="114" font-family="{MONO}" font-size="15" fill="#ff3b47" letter-spacing="3">{escape(title.upper())}</text>
{body}
<text x="56" y="598" font-family="{MONO}" font-size="16" fill="#7d8799">{escape(REPO_URL)}</text>
<text x="1144" y="598" text-anchor="end" font-family="{MONO}" font-size="16" fill="#7d8799">every agent gets a badge number</text>
</svg>
"""


def _stamp(x: int, y: int, penalty: str, size: int = 22, rotate: int = -6) -> str:
    fg, bg, border = STAMP_COLORS[penalty]
    label = STAMP_LABEL[penalty]
    w = int(len(label) * size * 0.72 + 28)
    h = int(size * 1.7)
    return (f'<g transform="translate({x},{y}) rotate({rotate})">'
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="{bg}" stroke="{border}" stroke-width="3"/>'
            f'<text x="{w / 2}" y="{h * 0.68}" text-anchor="middle" font-family="{SANS}" font-weight="900" '
            f'font-size="{size}" fill="{fg}" letter-spacing="2">{label}</text></g>')


def _clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def precinct_card(rep) -> str:
    """Card for `agentcop scan` — the grade, the counts, the worst offenders."""
    k = rep.counts
    fill = GRADE_FILL.get(rep.grade, "#7d8799")
    body = [
        f'<circle cx="1010" cy="250" r="118" fill="none" stroke="{fill}" stroke-width="10"/>',
        f'<text x="1010" y="292" text-anchor="middle" font-family="{SANS}" font-weight="900" font-size="132" fill="{fill}">{escape(rep.grade)}</text>',
        f'<text x="1010" y="408" text-anchor="middle" font-family="{MONO}" font-size="18" fill="#7d8799">MY AGENT SETUP</text>',
        f'<text x="56" y="196" font-family="{SANS}" font-weight="800" font-size="46" fill="#e8ecf4">{k["servers"]} MCP servers frisked.</text>',
    ]
    stats = [(k["SUSPENSION"], "suspended", "#ff3b47"), (k["CITATION"], "citations", "#ff8a3d"),
             (k["CHALLAN"], "challans", "#ffb020"), (k["CLEARED"], "cleared", "#3ddc84")]
    x = 56
    for n, label, col in stats:
        body.append(f'<text x="{x}" y="262" font-family="{SANS}" font-weight="900" font-size="44" fill="{col}">{n}</text>')
        body.append(f'<text x="{x}" y="290" font-family="{MONO}" font-size="16" fill="#7d8799">{label}</text>')
        x += 170
    y = 350
    offenders = [s for s in rep.servers if s.findings][:4]
    if not offenders:
        body.append(f'<text x="56" y="{y + 20}" font-family="{SANS}" font-size="26" fill="#3ddc84">Clean streets. No findings.</text>')
    for s in offenders:
        top = s.findings[0]
        body.append(_stamp(56, y - 12, s.penalty, size=15, rotate=0))
        body.append(f'<text x="220" y="{y}" font-family="{MONO}" font-weight="700" font-size="21" fill="#e8ecf4">{escape(_clip(s.name, 26))}</text>')
        body.append(f'<text x="220" y="{y + 26}" font-family="{MONO}" font-size="16" fill="#9aa3b5">{escape(_clip(top.rule_id + " " + top.title, 52))}'
                    f'{escape(f"  +{len(s.findings) - 1} more" if len(s.findings) > 1 else "")}</text>')
        y += 56
    return _frame("\n".join(body), "Precinct Report")


def case_card(case) -> str:
    """Card for `agentcop inspect` — one agent's charge sheet."""
    penalty = case.sentence.penalty
    body = [
        f'<text x="56" y="200" font-family="{SANS}" font-weight="800" font-size="50" fill="#e8ecf4">{escape(_clip(case.agent_name, 34))}</text>',
        f'<text x="56" y="236" font-family="{MONO}" font-size="18" fill="#7d8799">{escape(case.agent_id)} · {escape(case.fingerprint)}</text>',
        f'<text x="56" y="286" font-family="{MONO}" font-size="20" fill="#e8ecf4">{case.total_events} events · '
        f'<tspan fill="#ff3b47">{case.unauthorized_attempts} unauthorized attempts</tspan> · {case.points:g} demerit points</text>',
    ]
    y = 344
    shown = []
    for ch in case.charges:
        if ch.rule_id in shown:
            continue
        shown.append(ch.rule_id)
        col = {"small": "#ffb020", "medium": "#ff8a3d", "large": "#ff3b47"}[ch.severity]
        body.append(f'<text x="56" y="{y}" font-family="{MONO}" font-weight="700" font-size="20" fill="{col}">[{ch.severity.upper()}]</text>')
        body.append(f'<text x="186" y="{y}" font-family="{MONO}" font-size="20" fill="#e8ecf4">{escape(_clip(ch.rule_id + "  " + ch.title, 46))}</text>')
        y += 36
        if len(shown) == 5:
            break
    if not case.charges:
        body.append(f'<text x="56" y="{y}" font-family="{SANS}" font-size="26" fill="#3ddc84">No charges. The agent walks free.</text>')
    if case.identity_evasion:
        body.append(f'<text x="56" y="{min(y + 10, 556)}" font-family="{MONO}" font-weight="700" font-size="18" fill="#ff3b47">'
                    f'IDENTITY EVASION — previously {escape(_clip(", ".join(case.identity_evasion), 40))}</text>')
    body.append(_stamp(790, 300, penalty, size=40, rotate=-9))
    return _frame("\n".join(body), "Charge Sheet")


def write_card(svg: str, path: str | Path) -> list[str]:
    """Write the SVG; also write a PNG next to it when cairosvg is installed or the target ends in .png."""
    path = Path(path)
    written = []
    if path.suffix.lower() == ".png":
        try:
            import cairosvg  # type: ignore[import-not-found]
        except ImportError as e:
            raise SystemExit("PNG output needs `pip install cairosvg` (or write .svg and screenshot it).") from e
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(path))
        written.append(str(path))
    else:
        path.write_text(svg, encoding="utf-8")
        written.append(str(path))
    return written
