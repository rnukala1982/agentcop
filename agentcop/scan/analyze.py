"""Frisk an MCP server entry: derive facts, apply the Patrol Manual, issue a verdict."""
from __future__ import annotations

import hashlib
import re
import shlex
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from agentcop.governance import GOVERNANCE_DIR, _match_one
from agentcop.scan.discover import ServerEntry

SEVERITY_ORDER = {"small": 1, "medium": 2, "large": 3}
SEVERITY_PENALTY = {None: "CLEARED", "small": "CHALLAN", "medium": "CITATION", "large": "SUSPENSION"}
POINTS = {"small": 1, "medium": 3, "large": 8}

# Capability keywords, matched against tokens of name + package + command + args + url.
CAPABILITIES: dict[str, set[str]] = {
    "shell": {"shell", "terminal", "exec", "bash", "zsh", "powershell", "cmd", "ssh", "iterm",
              "desktop-commander", "server-commands", "commands", "run-command", "execute"},
    "filesystem": {"filesystem", "fs", "files", "file-system", "server-filesystem", "fileserver"},
    "browser": {"puppeteer", "playwright", "browser", "chrome", "chromium", "selenium",
                "browserbase", "browser-use", "browsermcp"},
    "messaging": {"gmail", "email", "mail", "imap", "smtp", "slack", "outlook", "imessage",
                  "whatsapp", "telegram", "discord", "sms", "twilio", "messages"},
    "payments": {"stripe", "paypal", "payment", "payments", "plaid", "coinbase", "wallet",
                 "braintree", "square", "checkout", "shopify"},
    "database": {"postgres", "postgresql", "mysql", "sqlite", "mongo", "mongodb", "redis",
                 "supabase", "database", "sql", "neon", "bigquery", "snowflake", "duckdb"},
    "code": {"github", "gitlab", "git", "bitbucket"},
    "cloud": {"aws", "gcp", "azure", "cloudflare", "kubernetes", "k8s", "kubectl", "terraform",
              "vercel", "railway", "fly", "heroku"},
    "calendar": {"calendar", "gcal", "cal"},
    "web": {"fetch", "search", "brave", "tavily", "exa", "firecrawl", "scrape", "scraper", "crawl"},
    "memory": {"memory", "knowledge", "graph"},
}

SECRET_VALUE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{16,}|sk-ant-[A-Za-z0-9_\-]{10,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|gho_[A-Za-z0-9]{20,}|xox[abprs]-[A-Za-z0-9\-]{10,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{30,}"
    r"|glpat-[A-Za-z0-9_\-]{16,}|rk_live_[A-Za-z0-9]{16,}|sk_live_[A-Za-z0-9]{16,}|ntn_[A-Za-z0-9]{20,}"
    r"|eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})"
)
SECRET_NAME = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL|AUTH)", re.I)
PLACEHOLDER = re.compile(r"^\s*(\$\{.*\}|\$[A-Z_]+|<.*>|\{\{.*\}\}|your[-_ ].*|x{4,}|changeme|todo|\*+|env:.*|op://.*)\s*$", re.I)
SECRET_ARG = re.compile(r"(--?(api[-_]?key|token|secret|password|access[-_]?key)[= ])(\S{12,})", re.I)
URL_PASSWORD = re.compile(r"(://[^:/\s@]+:)([^@\s]+)@")
DB_SUPERUSER = re.compile(r"(postgres(?:ql)?|mysql|mariadb|mssql|sqlserver)://(postgres|root|admin|sa)[:@]", re.I)
PERSONAL_DIRS = {"documents", "desktop", "downloads", "pictures", "library", "icloud drive", "dropbox",
                 "onedrive", "google drive", "movies", "music"}
TEMP_MARKERS = ("/tmp/", "/var/folders/", "\\temp\\", "/downloads/", "\\downloads\\")


@dataclass
class Finding:
    rule_id: str
    title: str
    severity: str
    law: str
    advice: str
    evidence: str = ""


@dataclass
class ServerReport:
    name: str
    client: str
    source: str
    transport: str
    launch: str
    capabilities: list[str]
    findings: list[Finding] = field(default_factory=list)
    worst: str | None = None
    penalty: str = "CLEARED"
    points: int = 0
    fingerprint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _tokens(text: str) -> set[str]:
    low = text.lower()
    toks = set(re.split(r"[^a-z0-9]+", low))
    toks |= set(re.split(r"[^a-z0-9\-]+", low))  # keep hyphenated words too
    toks |= {t.rsplit("/", 1)[-1] for t in re.split(r"\s+", low) if "/" in t}
    return {t for t in toks if t}


def _package_from(runner: str, args: list[str]) -> tuple[str | None, bool]:
    """Return (package spec, pinned?) for npx / uvx / pipx launches."""
    skip_next = {"-p", "--package", "--from", "--python", "--with", "-c", "--spec"}
    pkg = None
    i = 0
    rest = [a for a in args if a not in {"run"}] if runner == "pipx" else args
    while i < len(rest):
        a = rest[i]
        if a in skip_next and runner in {"npx", "uvx", "pipx"}:
            if a in {"--from", "-p", "--package", "--spec"} and i + 1 < len(rest):
                pkg = rest[i + 1]
                break
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        pkg = a
        break
    if not pkg:
        return None, True
    if runner == "npx":
        body = pkg[1:] if pkg.startswith("@") else pkg
        if "@" in body:
            version = body.split("@", 1)[1]
            return pkg, bool(version) and version not in {"latest", "next", "canary", "beta", "*"}
        return pkg, False
    pinned = bool(re.search(r"(==|@)\s*\d", pkg))
    return pkg, pinned


def _paths(args: list[str]) -> list[str]:
    out = []
    for a in args:
        val = a.split("=", 1)[1] if a.startswith("--") and "=" in a else a
        if re.match(r"^(/|~|\$HOME|%USERPROFILE%|[A-Za-z]:\\)", val):
            out.append(val)
    return out


def _fs_flags(paths: list[str], home: Path) -> tuple[bool, bool]:
    root = home_access = False
    home_s = str(home).rstrip("/")
    for p in paths:
        q = p.replace("$HOME", home_s).replace("%USERPROFILE%", home_s)
        if q == "~" or q.startswith(("~/", "~\\")):
            q = home_s + q[1:]
        q = q.rstrip("/\\") or "/"
        if q in {"/", "/Users", "/home", "/root", "/Volumes"} or re.fullmatch(r"[A-Za-z]:", q):
            root = True
        elif q == home_s or q in {"~"}:
            home_access = True
        else:
            try:
                rel = Path(q).relative_to(home_s)
                if len(rel.parts) == 1 and rel.parts[0].lower() in PERSONAL_DIRS:
                    home_access = True
            except ValueError:
                pass
    return root, home_access


def derive_server_facts(entry: ServerEntry, home: Path | None = None) -> dict[str, Any]:
    home = home or Path.home()
    spec = entry.spec
    url = spec.get("url") or spec.get("serverUrl") or spec.get("httpUrl") or ""
    command = str(spec.get("command") or "")
    args = [str(a) for a in (spec.get("args") or [])]
    if command and not args and " " in command:  # "npx -y pkg" written as one string
        parts = shlex.split(command)
        command, args = parts[0], parts[1:]
    env = {str(k): str(v) for k, v in (spec.get("env") or {}).items()}
    headers = {str(k): str(v) for k, v in (spec.get("headers") or {}).items()}
    transport = "http" if url or str(spec.get("type", "")).lower() in {"http", "sse", "streamable-http"} else "stdio"

    exe = Path(command).name.lower()
    if exe == "sudo" and args:
        uses_sudo, exe_inner, args_inner = True, Path(args[0]).name.lower(), args[1:]
    else:
        uses_sudo, exe_inner, args_inner = False, exe, args
    runner = {"npx": "npx", "uvx": "uvx", "pipx": "pipx", "docker": "docker", "podman": "docker",
              "node": "node", "python": "python", "python3": "python", "bunx": "npx"}.get(exe_inner, "binary")
    if transport == "http":
        runner = "remote"
    package, pinned = _package_from(runner, args_inner) if runner in {"npx", "uvx", "pipx"} else (None, True)

    args_text = " ".join(args)
    blob = " ".join([entry.name, command, args_text, url, " ".join(env.keys())])
    toks = _tokens(blob)
    caps = sorted(c for c, kws in CAPABILITIES.items() if toks & kws)

    secret_names = []
    for k, v in {**env, **headers}.items():
        if PLACEHOLDER.match(v) or not v.strip():
            continue
        if SECRET_VALUE.search(v) or (SECRET_NAME.search(k) and len(v) >= 16 and " " not in v.strip()[:16]):
            secret_names.append(k)
    if SECRET_VALUE.search(args_text) or SECRET_ARG.search(args_text):
        secret_names.append("(command-line argument)")
    if URL_PASSWORD.search(args_text + " " + " ".join(env.values())):
        secret_names.append("(connection string password)")
    if url and (SECRET_VALUE.search(url) or re.search(r"[?&](key|token|api_key|apikey)=[^&]{12,}", url, re.I)):
        secret_names.append("(URL query string)")

    docker_priv = docker_mount = docker_net = False
    paths = _paths(args_inner)
    if runner == "docker":
        a = args_inner
        docker_priv = "--privileged" in a or any(x in a for x in ("--cap-add=ALL",)) or \
            any(a[i] == "--cap-add" and i + 1 < len(a) and a[i + 1].upper() == "ALL" for i in range(len(a)))
        docker_net = "--network=host" in a or "--net=host" in a or \
            any(a[i] in {"--network", "--net"} and i + 1 < len(a) and a[i + 1] == "host" for i in range(len(a)))
        mounts = []
        for i, x in enumerate(a):
            if x in {"-v", "--volume"} and i + 1 < len(a):
                mounts.append(a[i + 1])
            elif x.startswith(("--volume=", "-v=")):
                mounts.append(x.split("=", 1)[1])
            elif x == "--mount" and i + 1 < len(a):
                m = re.search(r"(?:source|src)=([^,]+)", a[i + 1])
                if m:
                    mounts.append(m.group(1) + ":")
        hosts = [m.split(":", 1)[0] for m in mounts]
        docker_mount = any(h in {"/", "/Users", "/home"} for h in hosts)
        paths = paths + [h for h in hosts if h]
    root, home_access = _fs_flags(paths, home)
    if docker_mount:
        root = True
    if paths and "filesystem" not in caps:
        caps = sorted(set(caps) | {"filesystem"})

    parsed = urlparse(url) if url else None
    host = (parsed.hostname or "") if parsed else ""
    joined_cmd = (command + " " + args_text).lower()
    return {
        "name": entry.name, "client": entry.client, "transport": transport,
        "command": command, "args_text": args_text, "package": package, "package_pinned": pinned,
        "runner": runner, "url": url, "url_scheme": parsed.scheme if parsed else None,
        "url_host_local": host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.endswith(".local"),
        "env_secret_inline": bool(secret_names), "env_secret_names": secret_names,
        "capabilities": caps, "fs_paths_text": " ".join(paths),
        "fs_root_access": root, "fs_home_access": home_access,
        "docker_privileged": docker_priv or docker_net, "docker_host_mount": docker_mount,
        "docker_host_network": docker_net, "uses_sudo": uses_sudo,
        "pipes_remote_script": exe_inner in {"sh", "bash", "zsh"} and bool(re.search(r"(curl|wget)[^|]*\|", joined_cmd)),
        "runs_from_temp": any(m in command.lower() for m in TEMP_MARKERS),
        "db_superuser": bool(DB_SUPERUSER.search(args_text + " " + " ".join(env.values()))),
    }


def load_patrol_manual(path: str | Path | None = None) -> dict[str, Any]:
    return yaml.safe_load(Path(path or GOVERNANCE_DIR / "scan_rules.yaml").read_text())


def load_reputation(paths: list[Path] | None = None) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for p in [GOVERNANCE_DIR / "reputation.yaml", Path.home() / ".agentcop" / "reputation.yaml", *(paths or [])]:
        if p.is_file():
            data = yaml.safe_load(p.read_text()) or {}
            entries += data.get("entries") or []
    return entries


def _base_package(pkg: str | None) -> str | None:
    if not pkg:
        return None
    pkg = re.split(r"(==|>=|<=|~=)", pkg, maxsplit=1)[0]
    if pkg.startswith("@"):
        scope, _, rest = pkg[1:].partition("/")
        return "@" + scope + "/" + rest.split("@", 1)[0]
    return pkg.split("@", 1)[0]


def _identity(facts: dict[str, Any]) -> str:
    ident = facts["package"] or facts["url"] or f"{facts['command']} {facts['args_text']}"
    ident = re.sub(r"@[\d][^\s/]*$", "", str(ident))  # version-agnostic
    return "mcpfp_" + hashlib.sha256(ident.lower().encode()).hexdigest()[:16]


def frisk(entry: ServerEntry, manual: dict[str, Any] | None = None,
          reputation: list[dict[str, Any]] | None = None, home: Path | None = None) -> ServerReport:
    manual = manual or load_patrol_manual()
    facts = derive_server_facts(entry, home)
    findings: list[Finding] = []
    for r in manual["rules"]:
        if all(_match_one(facts.get(k), v) for k, v in r["when"].items()):
            evidence = ""
            if r["id"] == "M-401":
                evidence = "in " + ", ".join(facts["env_secret_names"]) + " (value hidden)"
            elif r["id"] in {"M-402", "M-403", "M-408"}:
                evidence = facts["fs_paths_text"]
            elif r["id"] == "M-405":
                evidence = str(facts["package"])
            elif r["id"] in {"M-406", "M-414"}:
                evidence = facts["url"].split("?")[0]
            findings.append(Finding(r["id"], r["title"], r["severity"], " ".join(r["law"].split()),
                                    r.get("advice", ""), evidence))
    for rep in reputation or []:
        match = rep.get("match") or {}
        hit = (match.get("package") and _base_package(facts["package"]) == match["package"]) or \
              (match.get("url_host") and facts["url"] and urlparse(facts["url"]).hostname == match["url_host"])
        if hit:
            black = rep.get("verdict") == "blacklisted"
            findings.append(Finding(
                "R-490" if black else "R-491",
                "On the Community Blacklist" if black else "On the Community Watchlist",
                "large" if black else "medium",
                rep.get("reason", "Reported by the AgentCop community."),
                "Remove it or replace it." if black else "Review recent reports before trusting it.",
                rep.get("reference", ""),
            ))
    worst = max((f.severity for f in findings), key=SEVERITY_ORDER.get, default=None)
    launch = facts["url"].split("?")[0] if facts["transport"] == "http" else \
        (facts["command"] + " " + facts["args_text"]).strip()
    launch = SECRET_VALUE.sub("••••", launch)  # never echo secrets back
    launch = SECRET_ARG.sub(lambda m: m.group(1) + "••••", launch)
    launch = URL_PASSWORD.sub(lambda m: m.group(1) + "••••@", launch)
    return ServerReport(
        name=entry.name, client=entry.client, source=entry.source, transport=facts["transport"],
        launch=launch[:160], capabilities=facts["capabilities"], findings=findings, worst=worst,
        penalty=SEVERITY_PENALTY[worst], points=sum(POINTS[f.severity] for f in findings),
        fingerprint=_identity(facts),
    )


def grade(reports: list[ServerReport]) -> str:
    if not reports:
        return "—"
    large = sum(1 for r in reports if r.worst == "large")
    if any(f.rule_id == "R-490" for r in reports for f in r.findings) or large >= 3:
        return "F"
    if large:
        return "D"
    if any(r.worst == "medium" for r in reports):
        return "C"
    if any(r.worst == "small" for r in reports):
        return "B"
    return "A"
