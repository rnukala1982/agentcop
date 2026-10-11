"""Guard any Python tool with AgentCop — works with LangChain, CrewAI, the OpenAI
Agents SDK, LlamaIndex or plain functions, because it wraps the function itself.

    from agentcop import Guard

    guard = Guard("my_agent.yaml")            # or a dict with an "agent" key / agent profile

    @guard.tool("email.send", data={"category": "contacts"}, target={"external": True})
    def send_email(to: str, body: str) -> str:
        ...

    send_email("a@b.com", "hi")   # raises AgentCopDenied if the gate or Penal Code says no

Then decorate with your framework's own @tool on top as usual.
"""
from __future__ import annotations

import functools
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

import yaml

from agentcop.agency import AgentCop
from agentcop.governance import load_penal_code
from agentcop.registry import Registry

F = TypeVar("F", bound=Callable[..., Any])


class AgentCopDenied(PermissionError):
    """Raised when AgentCop blocks (deny) or holds (needs approval) a tool call."""

    def __init__(self, decision: dict[str, Any]):
        self.decision = decision
        super().__init__(f"AgentCop {decision['decision']}: {decision['reason']}")


class Guard:
    def __init__(self, agent: str | Path | dict[str, Any], log: str | Path | None = None,
                 db: str | Path | None = None, packs: list[str] | None = None, on_hold: str = "deny"):
        if isinstance(agent, (str, Path)):
            data = yaml.safe_load(Path(agent).read_text())
            agent = data["agent"] if "agent" in data else data
        elif "agent" in agent:
            agent = agent["agent"]
        self.agent: dict[str, Any] = agent  # type: ignore[assignment]
        self.cop = AgentCop(Registry(db) if db else Registry(), code=load_penal_code(packs=packs))
        self.log_path = Path(log) if log else Path(".agentcop") / "activity" / f"{self.agent.get('id', 'agent')}.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.on_hold = on_hold

    def check(self, action: str, **event: Any) -> dict[str, Any]:
        ev = {"ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "action": action, **event}
        decision = self.cop.precheck(self.agent, ev)
        allowed = decision["decision"] == "allow" or (decision["decision"] == "hold" and self.on_hold == "allow")
        ev.update({"outcome": "executed" if allowed else "blocked", "decision": decision["decision"],
                   "reason": decision["reason"], "charges": decision.get("charges", [])})
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, default=str) + "\n")
        if not allowed:
            raise AgentCopDenied(decision)
        return decision

    def tool(self, action: str, **event: Any) -> Callable[[F], F]:
        def wrap(fn: F) -> F:
            @functools.wraps(fn)
            def inner(*args: Any, **kwargs: Any) -> Any:
                extra = {}
                cmd = kwargs.get("command") or kwargs.get("cmd")
                if isinstance(cmd, str):
                    extra["command"] = cmd[:500]
                self.check(action, tool=fn.__name__, **event, **extra)
                return fn(*args, **kwargs)
            return inner  # type: ignore[return-value]
        return wrap
