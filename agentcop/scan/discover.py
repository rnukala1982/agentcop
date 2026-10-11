"""Find MCP server configurations installed on this machine.

Supported clients: Claude Desktop, Claude Code, Cursor, Windsurf, VS Code,
Gemini CLI and Codex CLI. Read-only: nothing is modified or executed.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # pragma: no cover - 3.10 fallback
    tomllib = None  # type: ignore[assignment]


@dataclass
class ServerEntry:
    name: str
    client: str
    source: str
    spec: dict[str, Any] = field(default_factory=dict)


def _strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments and trailing commas (VS Code settings are JSONC)."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            out.append(c)
            i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


def _load(path: Path) -> Any:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".toml":
        if tomllib is None:
            return None
        return tomllib.loads(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(_strip_jsonc(text))


def _entries(mapping: Any, client: str, source: Path) -> list[ServerEntry]:
    if not isinstance(mapping, dict):
        return []
    return [ServerEntry(str(k), client, str(source), v) for k, v in mapping.items() if isinstance(v, dict)]


def candidate_files(home: Path, project: Path | None = None) -> list[tuple[str, Path, str]]:
    """(client, path, how-to-read) for every known config location."""
    appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
    if sys.platform == "darwin":
        app_support = home / "Library" / "Application Support"
    elif sys.platform.startswith("win"):
        app_support = appdata
    else:
        app_support = home / ".config"
    files = [
        ("Claude Desktop", app_support / "Claude" / "claude_desktop_config.json", "mcpServers"),
        ("Claude Desktop", home / "Library/Application Support/Claude/claude_desktop_config.json", "mcpServers"),
        ("Claude Desktop", home / ".config/Claude/claude_desktop_config.json", "mcpServers"),
        ("Claude Code", home / ".claude.json", "claude_code"),
        ("Cursor", home / ".cursor" / "mcp.json", "mcpServers"),
        ("Windsurf", home / ".codeium" / "windsurf" / "mcp_config.json", "mcpServers"),
        ("VS Code", app_support / "Code" / "User" / "mcp.json", "servers"),
        ("VS Code", app_support / "Code" / "User" / "settings.json", "vscode_settings"),
        ("Gemini CLI", home / ".gemini" / "settings.json", "mcpServers"),
        ("Codex CLI", home / ".codex" / "config.toml", "mcp_servers"),
    ]
    if project:
        files += [
            ("Claude Code (project)", project / ".mcp.json", "mcpServers"),
            ("Cursor (project)", project / ".cursor" / "mcp.json", "mcpServers"),
            ("VS Code (project)", project / ".vscode" / "mcp.json", "servers"),
            ("Gemini CLI (project)", project / ".gemini" / "settings.json", "mcpServers"),
        ]
    seen: set[Path] = set()
    unique = []
    for client, path, how in files:
        key = path.expanduser().resolve() if path.exists() else path
        if key in seen:
            continue
        seen.add(key)
        unique.append((client, path, how))
    return unique


def read_config(client: str, path: Path, how: str = "auto") -> list[ServerEntry]:
    data = _load(path)
    if data is None:
        return []
    if how == "auto":
        if isinstance(data, dict) and "mcpServers" in data:
            how = "mcpServers"
        elif isinstance(data, dict) and "servers" in data:
            how = "servers"
        elif isinstance(data, dict) and "mcp_servers" in data:
            how = "mcp_servers"
        elif isinstance(data, dict) and "projects" in data:
            how = "claude_code"
        else:
            how = "mcpServers"
    if how == "claude_code":
        found = _entries(data.get("mcpServers"), client, path)
        for proj, cfg in (data.get("projects") or {}).items():
            if isinstance(cfg, dict):
                found += _entries(cfg.get("mcpServers"), f"{client} ({Path(proj).name})", path)
        return found
    if how == "vscode_settings":
        mcp = data.get("mcp") if isinstance(data, dict) else None
        return _entries((mcp or {}).get("servers"), client, path)
    return _entries(data.get(how) if isinstance(data, dict) else None, client, path)


def discover(home: Path | None = None, project: Path | None = None,
             extra: list[Path] | None = None) -> tuple[list[ServerEntry], list[str], list[str]]:
    """Return (servers, files_read, errors)."""
    home = home or Path.home()
    servers: list[ServerEntry] = []
    read: list[str] = []
    errors: list[str] = []
    targets = candidate_files(home, project)
    for p in extra or []:
        targets.append(("Custom config", Path(p), "auto"))
    for client, path, how in targets:
        if not path.is_file():
            continue
        try:
            servers += read_config(client, path, how)
            read.append(str(path))
        except Exception as e:  # noqa: BLE001 - report and keep patrolling
            errors.append(f"{path}: {e.__class__.__name__}: {e}")
    return servers, read, errors
