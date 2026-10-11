"""`agentcop scan` — frisk the MCP servers installed on this machine."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentcop.scan.analyze import ServerReport, frisk, grade, load_patrol_manual, load_reputation
from agentcop.scan.discover import ServerEntry, discover, read_config


@dataclass
class PrecinctReport:
    scanned_at: str
    grade: str
    servers: list[ServerReport]
    files_read: list[str]
    errors: list[str] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        out = {"servers": len(self.servers), "SUSPENSION": 0, "CITATION": 0, "CHALLAN": 0, "CLEARED": 0}
        for s in self.servers:
            out[s.penalty] += 1
        return out

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["counts"] = self.counts
        return d


def run_scan(home: Path | None = None, project: Path | None = None, configs: list[Path] | None = None,
             only_configs: bool = False, reputation: list[Path] | None = None) -> PrecinctReport:
    if only_configs and configs:
        entries: list[ServerEntry] = []
        read, errors = [], []
        for p in configs:
            try:
                entries += read_config("Custom config", Path(p), "auto")
                read.append(str(p))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{p}: {e.__class__.__name__}: {e}")
    else:
        entries, read, errors = discover(home, project, configs)
    manual = load_patrol_manual()
    rep = load_reputation(reputation)
    reports = [frisk(e, manual, rep, home) for e in entries]
    order = {"SUSPENSION": 0, "CITATION": 1, "CHALLAN": 2, "CLEARED": 3}
    reports.sort(key=lambda r: (order[r.penalty], -r.points, r.name.lower()))
    return PrecinctReport(
        scanned_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        grade=grade(reports), servers=reports, files_read=read, errors=errors,
    )


__all__ = ["PrecinctReport", "run_scan"]
