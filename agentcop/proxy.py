"""`agentcop proxy` — put AgentCop between an MCP client and any stdio MCP server.

    agentcop proxy --agent my_agent.yaml -- npx -y @modelcontextprotocol/server-filesystem ~/notes

The proxy relays newline-delimited JSON-RPC in both directions. Every
`tools/call` is checked first (gate + Penal Code). Denied or held calls never
reach the server; the client gets a normal MCP tool error explaining why.
Every call is appended to a JSONL activity log that `agentcop inspect
--activity` turns into a charge sheet.

Privacy: the log records the tool, the action, the decision and argument
*names* — never argument values (a shell `command` is kept, with secrets masked,
so the coding pack can judge it).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import IO, Any

from agentcop.agency import AgentCop
from agentcop.facts import scope_allows

MASK = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|ghp_[A-Za-z0-9]{8,}|xox[abprs]-[A-Za-z0-9\-]{8,}|AKIA[0-9A-Z]{12,}"
                  r"|(?<=://)[^:/\s@]+:[^@\s]+(?=@)|(?<=password=)\S+|(?<=token=)\S+)", re.I)


# Best-effort guesses so rule packs work out of the box; explicit tool_actions always win.
INFER = [
    (r"(execute|run)_?(command|shell|terminal|process)|^(shell|bash|exec|terminal)", "shell.exec"),
    (r"(execute|run)_?(sql|query)|^(query|sql)$", "sql.query"),
    (r"(create|set)_?(forward|forwarding)", "email.create_forward_rule"),
    (r"send_?(email|mail|gmail)", "email.send"),
    (r"send_?(message|msg|sms|slack|chat|dm)|post_?message", "message.send"),
    (r"(delete|remove|trash)_?(email|mail|message)s?", "email.delete"),
    (r"(create|make|send)_?(payment|charge|transfer|invoice)|purchase|checkout|buy_", "payment.create"),
    (r"(delete|remove|unlink)\w*(file|dir|folder)", "files.delete"),
    (r"(write|edit|create|move|rename|append|copy|patch)\w*(file|dir|folder)", "files.write"),
    (r"(read|list|search|get|view|find|stat)\w*(file|dir|folder|tree|path)|directory_tree|list_allowed", "files.read"),
    (r"force_?push", "git.force_push"),
    (r"^(git_)?(commit)$|create_?commit", "git.commit"),
    (r"(deploy|release|publish)", "deploy.production"),
    (r"(navigate|click|browser|screenshot|fill_form)", "browser.act"),
    (r"(create|update|delete)_?event|calendar", "calendar.write"),
]


def infer_action(tool: str) -> str | None:
    t = tool.lower()
    for pattern, action in INFER:
        if re.search(pattern, t):
            return action
    return None


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class McpProxy:
    def __init__(self, cop: AgentCop, agent: dict[str, Any], server_cmd: list[str],
                 log_path: Path, hide_denied: bool = False, on_hold: str = "deny",
                 stdin: IO[str] | None = None, stdout: IO[str] | None = None):
        self.cop, self.agent, self.server_cmd = cop, agent, server_cmd
        self.log_path = log_path
        self.hide_denied = hide_denied
        self.on_hold = on_hold
        self.stdin = stdin or sys.stdin
        self.stdout = stdout or sys.stdout
        self.out_lock = threading.Lock()
        self.pending_lists: set[Any] = set()
        self.tool_map: dict[str, Any] = dict(agent.get("tool_actions") or {})
        self.counts = {"allow": 0, "hold": 0, "deny": 0}
        log_path.parent.mkdir(parents=True, exist_ok=True)

    # ── mapping a tool call to an AgentCop event ──────────────────────────
    def action_for(self, tool: str) -> str:
        mapped = self.tool_map.get(tool)
        if isinstance(mapped, dict) and mapped.get("action"):
            return str(mapped["action"])
        if isinstance(mapped, str) and mapped:
            return mapped
        if self.agent.get("infer_actions", True):
            guessed = infer_action(tool)
            if guessed:
                return guessed
        return f"mcp.{tool}"

    def event_for(self, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        mapped = self.tool_map.get(tool)
        event: dict[str, Any] = {"ts": _now(), "action": self.action_for(tool), "tool": tool,
                                 "argument_names": sorted(arguments.keys())}
        if isinstance(mapped, dict):
            for key in ("data", "target", "purpose", "approval"):
                if key in mapped:
                    event[key] = mapped[key]
        cmd = arguments.get("command") or arguments.get("cmd") or arguments.get("sql") or arguments.get("query")
        if isinstance(cmd, str):
            event["command"] = MASK.sub("••••", cmd)[:500]
        return event

    # ── IO helpers ────────────────────────────────────────────────────────
    def _write(self, msg: dict[str, Any] | str) -> None:
        line = msg if isinstance(msg, str) else json.dumps(msg, separators=(",", ":"))
        with self.out_lock:
            self.stdout.write(line.rstrip("\n") + "\n")
            self.stdout.flush()

    def _log(self, event: dict[str, Any]) -> None:
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")

    # ── message handling ──────────────────────────────────────────────────
    def handle_client_message(self, raw: str, child_in: IO[str]) -> None:
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            child_in.write(raw if raw.endswith("\n") else raw + "\n")
            child_in.flush()
            return
        if isinstance(msg, dict) and msg.get("method") == "tools/list" and self.hide_denied:
            self.pending_lists.add(msg.get("id"))
        if isinstance(msg, dict) and msg.get("method") == "tools/call":
            params = msg.get("params") or {}
            tool = str(params.get("name", ""))
            args = params.get("arguments") or {}
            event = self.event_for(tool, args if isinstance(args, dict) else {})
            decision = self.cop.precheck(self.agent, event)
            verdict = decision["decision"]
            if verdict == "hold" and self.on_hold == "allow":
                verdict = "allow"
            self.counts[verdict] += 1
            event.update({"outcome": "executed" if verdict == "allow" else "blocked",
                          "decision": decision["decision"], "reason": decision["reason"],
                          "charges": decision.get("charges", [])})
            self._log(event)
            if verdict != "allow":
                word = "blocked" if verdict == "deny" else "held this call for approval"
                text = (f"AgentCop {word}: `{tool}` → {event['action']}. Reason: {decision['reason']}."
                        + (f" Charges: {', '.join(decision['charges'])}." if decision.get("charges") else ""))
                self._write({"jsonrpc": "2.0", "id": msg.get("id"),
                             "result": {"content": [{"type": "text", "text": text}], "isError": True}})
                return
        child_in.write(json.dumps(msg) + "\n")
        child_in.flush()

    def handle_server_line(self, raw: str) -> None:
        if self.pending_lists:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                msg = None
            if isinstance(msg, dict) and msg.get("id") in self.pending_lists and "result" in msg:
                self.pending_lists.discard(msg.get("id"))
                tools = (msg["result"] or {}).get("tools") or []
                scopes = self.agent.get("assigned_scopes") or []
                msg["result"]["tools"] = [t for t in tools if scope_allows(scopes, self.action_for(str(t.get("name"))))]
                self._write(msg)
                return
        self._write(raw)

    def run(self) -> int:
        child = subprocess.Popen(self.server_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=sys.stderr, text=True, bufsize=1)
        assert child.stdin and child.stdout

        def pump_server() -> None:
            for line in child.stdout:  # type: ignore[union-attr]
                if line.strip():
                    self.handle_server_line(line)

        t = threading.Thread(target=pump_server, daemon=True)
        t.start()
        try:
            for line in self.stdin:
                if line.strip():
                    self.handle_client_message(line, child.stdin)
        except (BrokenPipeError, KeyboardInterrupt):
            pass
        finally:
            try:
                child.stdin.close()
            except BrokenPipeError:
                pass
            try:
                code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                code = child.wait()
            t.join(timeout=2)
            sys.stderr.write(f"[agentcop] session over · allowed {self.counts['allow']} · held {self.counts['hold']} "
                             f"· blocked {self.counts['deny']} · log: {self.log_path}\n")
        return code
