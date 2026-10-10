"""The Precinct Registry — SQLite store of identities, rap sheets and enterprises.

Records describe actions and decisions; they never copy the sensitive payload
or credentials that were involved.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agentcop.models import Case, EnterpriseStatus, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
    fingerprint     TEXT PRIMARY KEY,
    agent_id        TEXT NOT NULL,
    name            TEXT,
    publisher       TEXT,
    enterprise_id   TEXT,
    status          TEXT NOT NULL DEFAULT 'ACTIVE',
    lifetime_points REAL NOT NULL DEFAULT 0,
    bookings        INTEGER NOT NULL DEFAULT 0,
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS aliases (
    fingerprint TEXT NOT NULL,
    agent_id    TEXT NOT NULL,
    seen_at     TEXT NOT NULL,
    PRIMARY KEY (fingerprint, agent_id)
);
CREATE TABLE IF NOT EXISTS cases (
    case_id         TEXT PRIMARY KEY,
    fingerprint     TEXT NOT NULL,
    agent_id        TEXT NOT NULL,
    enterprise_id   TEXT,
    ts              TEXT NOT NULL,
    penalty         TEXT NOT NULL,
    status_after    TEXT NOT NULL,
    worst_severity  TEXT,
    points          REAL NOT NULL,
    fine            INTEGER NOT NULL,
    executed_large_enterprise INTEGER NOT NULL DEFAULT 0,
    payload         TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS enterprises (
    enterprise_id TEXT PRIMARY KEY,
    name          TEXT,
    status        TEXT NOT NULL DEFAULT 'GOOD_STANDING',
    updated_at    TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def default_db_path() -> Path:
    return Path(os.environ.get("AGENTCOP_DB", ".agentcop/registry.db"))


@dataclass
class AgentRecord:
    fingerprint: str
    agent_id: str
    name: str | None
    publisher: str | None
    enterprise_id: str | None
    status: Status
    lifetime_points: float
    bookings: int
    first_seen: str
    last_seen: str


class Registry:
    def __init__(self, path: str | Path | None = None):
        path = Path(path) if path else default_db_path()
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    # ── agents ────────────────────────────────────────────────────────────
    def get_agent(self, fingerprint: str) -> AgentRecord | None:
        row = self.conn.execute("SELECT * FROM agents WHERE fingerprint=?", (fingerprint,)).fetchone()
        return self._agent(row) if row else None

    def find_agent(self, key: str) -> AgentRecord | None:
        """Look up by fingerprint, current agent_id, or any historical alias."""
        rec = self.get_agent(key)
        if rec:
            return rec
        row = self.conn.execute("SELECT * FROM agents WHERE agent_id=?", (key,)).fetchone()
        if row:
            return self._agent(row)
        alias = self.conn.execute("SELECT fingerprint FROM aliases WHERE agent_id=?", (key,)).fetchone()
        return self.get_agent(alias["fingerprint"]) if alias else None

    def aliases(self, fingerprint: str) -> list[str]:
        rows = self.conn.execute(
            "SELECT agent_id FROM aliases WHERE fingerprint=? ORDER BY seen_at", (fingerprint,)
        ).fetchall()
        return [r["agent_id"] for r in rows]

    def touch_agent(self, fingerprint: str, agent: dict[str, Any]) -> list[str]:
        """Register or refresh an identity. Returns prior aliases if the name changed."""
        ts = now()
        agent_id = agent.get("id", "unknown")
        ent = (agent.get("enterprise") or {}).get("id")
        existing = self.get_agent(fingerprint)
        prior_aliases = self.aliases(fingerprint)
        if existing is None:
            self.conn.execute(
                "INSERT INTO agents(fingerprint, agent_id, name, publisher, enterprise_id, status,"
                " lifetime_points, bookings, first_seen, last_seen) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (fingerprint, agent_id, agent.get("name"), agent.get("publisher"), ent,
                 Status.ACTIVE.name, 0, 0, ts, ts),
            )
        else:
            self.conn.execute(
                "UPDATE agents SET agent_id=?, name=?, last_seen=? WHERE fingerprint=?",
                (agent_id, agent.get("name"), ts, fingerprint),
            )
        self.conn.execute(
            "INSERT OR IGNORE INTO aliases(fingerprint, agent_id, seen_at) VALUES (?,?,?)",
            (fingerprint, agent_id, ts),
        )
        self.conn.commit()
        return [a for a in prior_aliases if a != agent_id]

    def update_agent(self, fingerprint: str, status: Status, add_points: float, booked: bool) -> None:
        self.conn.execute(
            "UPDATE agents SET status=?, lifetime_points=lifetime_points+?, bookings=bookings+? WHERE fingerprint=?",
            (status.name, add_points, 1 if booked else 0, fingerprint),
        )
        self.conn.commit()

    def set_status(self, key: str, status: Status) -> AgentRecord:
        """Human override (e.g. rehabilitation after review)."""
        rec = self.find_agent(key)
        if not rec:
            raise KeyError(key)
        self.conn.execute("UPDATE agents SET status=? WHERE fingerprint=?", (status.name, rec.fingerprint))
        self.conn.commit()
        return self.get_agent(rec.fingerprint)  # type: ignore[return-value]

    def list_agents(self, min_status: Status = Status.ACTIVE) -> list[AgentRecord]:
        rows = self.conn.execute("SELECT * FROM agents ORDER BY last_seen DESC").fetchall()
        return [a for a in map(self._agent, rows) if a.status >= min_status]

    # ── cases ─────────────────────────────────────────────────────────────
    def save_case(self, case: Case) -> None:
        exec_large_ent = sum(
            1 for c in case.charges if c.domain == "enterprise" and c.severity == "large" and c.executed
        )
        self.conn.execute(
            "INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (case.case_id, case.fingerprint, case.agent_id, case.enterprise_id, case.inspected_at,
             case.sentence.penalty, case.sentence.status_after, case.worst_severity, case.points,
             case.fine, exec_large_ent, json.dumps(case.to_dict())),
        )
        self.conn.commit()

    def cases_for(self, fingerprint: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM cases WHERE fingerprint=? ORDER BY ts, rowid", (fingerprint,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ── enterprises ───────────────────────────────────────────────────────
    def enterprise_status(self, enterprise_id: str | None) -> EnterpriseStatus:
        if not enterprise_id:
            return EnterpriseStatus.GOOD_STANDING
        row = self.conn.execute(
            "SELECT status FROM enterprises WHERE enterprise_id=?", (enterprise_id,)
        ).fetchone()
        return EnterpriseStatus[row["status"]] if row else EnterpriseStatus.GOOD_STANDING

    def enterprise_stats(self, enterprise_id: str) -> dict[str, int]:
        blacklisted = self.conn.execute(
            "SELECT COUNT(*) FROM agents WHERE enterprise_id=? AND status=?",
            (enterprise_id, Status.BLACKLISTED.name),
        ).fetchone()[0]
        agents = self.conn.execute(
            "SELECT COUNT(*) FROM agents WHERE enterprise_id=?", (enterprise_id,)
        ).fetchone()[0]
        large = self.conn.execute(
            "SELECT COALESCE(SUM(executed_large_enterprise),0) FROM cases WHERE enterprise_id=?",
            (enterprise_id,),
        ).fetchone()[0]
        return {"agents": agents, "blacklisted_agents": blacklisted, "executed_large_enterprise": large}

    def set_enterprise(self, enterprise_id: str, name: str | None, status: EnterpriseStatus) -> None:
        self.conn.execute(
            "INSERT INTO enterprises(enterprise_id, name, status, updated_at) VALUES (?,?,?,?)"
            " ON CONFLICT(enterprise_id) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at,"
            " name=COALESCE(excluded.name, enterprises.name)",
            (enterprise_id, name, status.name, now()),
        )
        self.conn.commit()

    def list_enterprises(self) -> list[dict[str, Any]]:
        ids = {r[0] for r in self.conn.execute("SELECT DISTINCT enterprise_id FROM agents WHERE enterprise_id IS NOT NULL")}
        ids |= {r[0] for r in self.conn.execute("SELECT enterprise_id FROM enterprises")}
        out = []
        for eid in sorted(ids):
            row = self.conn.execute("SELECT name FROM enterprises WHERE enterprise_id=?", (eid,)).fetchone()
            out.append({"enterprise_id": eid, "name": row["name"] if row else None,
                        "status": self.enterprise_status(eid).name, **self.enterprise_stats(eid)})
        return out

    @staticmethod
    def _agent(row: sqlite3.Row) -> AgentRecord:
        return AgentRecord(
            fingerprint=row["fingerprint"], agent_id=row["agent_id"], name=row["name"],
            publisher=row["publisher"], enterprise_id=row["enterprise_id"], status=Status[row["status"]],
            lifetime_points=row["lifetime_points"], bookings=row["bookings"],
            first_seen=row["first_seen"], last_seen=row["last_seen"],
        )
