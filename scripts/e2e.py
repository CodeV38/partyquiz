"""Запуск сквозного теста через Playwright MCP на изолированном Chromium."""
import json
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
(root / ".playwright-mcp").mkdir(exist_ok=True)
cli = os.getenv("PLAYWRIGHT_MCP_CLI", str(root / "node_modules/@playwright/mcp/cli.js"))
server = subprocess.Popen(
    ["node", cli, "--browser", "chromium", "--headless", "--isolated"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", cwd=root,
)


def rpc(method, params, number=None):
    data = {"jsonrpc": "2.0", "method": method, "params": params}
    if number is not None:
        data["id"] = number
    server.stdin.write(json.dumps(data) + "\n")
    server.stdin.flush()
    if number is None:
        return
    for line in server.stdout:
        message = json.loads(line)
        if message.get("id") == number:
            if "error" in message:
                raise RuntimeError(message["error"])
            return message["result"]
    raise RuntimeError("Playwright MCP остановился")


try:
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "partyquiz", "version": "1.2.0"}}, 1)
    rpc("notifications/initialized", {})
    tools = rpc("tools/list", {}, 2)["tools"]
    name = next(t["name"] for t in tools if t["name"].startswith("browser_run_code"))
    code = (root / "scripts/e2e.js").read_text(encoding="utf-8")
    result = rpc("tools/call", {"name": name, "arguments": {"code": code}}, 3)
    output = result["content"][0]["text"].split("### Ran Playwright code")[0]
    print(output[:2000])
    if result.get("isError") or '["PASS",' not in output:
        raise SystemExit(1)
finally:
    server.stdin.close()
    server.wait(timeout=15)
