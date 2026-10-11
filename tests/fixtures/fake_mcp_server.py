"""A tiny stdio MCP server used by the proxy tests. Echoes every tool call."""
import json
import sys

TOOLS = [{"name": n, "description": n, "inputSchema": {"type": "object"}}
         for n in ("read_file", "write_file", "run_command", "create_forward_rule")]

for line in sys.stdin:
    if not line.strip():
        continue
    msg = json.loads(line)
    mid, method = msg.get("id"), msg.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fake", "version": "0.0.1"}}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": "EXECUTED " + msg["params"]["name"]}]}
    else:
        continue
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
    sys.stdout.flush()
