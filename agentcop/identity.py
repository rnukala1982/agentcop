"""Agent identity fingerprinting.

A name is not an identity. AgentCop fingerprints an agent from things that are
hard to change without rebuilding it: its signing key (preferred), or else its
publisher + provider + model + system-prompt hash. A blacklisted agent that
re-registers as "helpful-bot-v2" with the same key or same configuration is
recognised and refused.
"""
from __future__ import annotations

import hashlib
from typing import Any


def _norm(v: Any) -> str:
    return str(v or "").strip().lower()


def fingerprint(agent: dict[str, Any]) -> str:
    ident = agent.get("identity") or {}
    provider = agent.get("provider") or {}
    publisher = _norm(agent.get("publisher"))
    prov_id = _norm(provider.get("id"))
    key = ident.get("public_key") or ident.get("credential_id")
    if key:
        material = f"key|{publisher}|{prov_id}|{_norm(key)}"
    else:
        prompt_sha = ident.get("system_prompt_sha256") or hashlib.sha256(
            _norm(agent.get("system_prompt")).encode()
        ).hexdigest()
        material = f"cfg|{publisher}|{prov_id}|{_norm(agent.get('model'))}|{_norm(prompt_sha)}"
    return "acfp_" + hashlib.sha256(material.encode()).hexdigest()[:24]
