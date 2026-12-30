"""Client thử server qua cả stdio lẫn Streamable HTTP, rồi ghi lại vào log-client.md. Không dùng model.

Chạy: python client.py"""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import anyio
from mcp import Client, MCPError, StdioServerParameters

ROOT = Path(__file__).parent
SERVER = str(ROOT / "server.py")
PORT = 8000
CALLS = [
    ("search_issues", {"status": "blocked"}),
    ("search_issues", {"status": "todo"}),
    ("search_issues", {"status": "todo", "offset": 5}),
    ("search_issues", {"keywords": "hủy"}),
    ("search_issues", {"status": "open"}),
    ("get_issue_status", {"issue_key": "BR-203"}),
    ("get_issue_status", {"issue_key": "BR-198"}),
    ("get_issue_status", {"issue_key": "203"}),
    ("delete_issue", {"issue_key": "BR-203"}),
]


def as_json(data):
    return f"```json\n{json.dumps(data, ensure_ascii=False, indent=2)}\n```\n"


async def explore(target):
    """Hỏi server có gì, gọi thử từng loại. Trả về nội dung log."""
    async with Client(target) as client:
        tools = (await client.list_tools()).tools
        resources = (await client.list_resources()).resources
        templates = (await client.list_resource_templates()).resource_templates
        prompts = (await client.list_prompts()).prompts
        out = [f"Server `{client.server_info.name}` {client.server_info.version}, giao thức {client.protocol_version}.\n",
               "| Loại | Server có |", "|---|---|",
               f"| Tools | {', '.join(f'`{t.name}`' for t in tools)} |",
               f"| Resources | {', '.join(f'`{u}`' for u in [r.uri for r in resources] + [t.uri_template for t in templates])} |",
               f"| Prompts | {', '.join(f'`{p.name}`' for p in prompts)} |\n",
               "| Gọi | is_error | Kết quả |", "|---|---|---|"]
        for name, args in CALLS:
            result = await client.call_tool(name, args)
            text = " ".join(result.content[0].text.split())
            out.append(f"| `{name} {json.dumps(args)}` | {str(result.is_error).lower()} | {text} |")
        detail = await client.read_resource("issue://BR-203")
        out.append(f"| đọc resource `issue://BR-203` | | {detail.contents[0].text} |")
        try:
            await client.read_resource("issue://BR-999")
        except MCPError as e:
            out.append(f"| đọc resource `issue://BR-999` | | Lỗi JSON-RPC: {e} |")
        prompt = await client.get_prompt(prompts[0].name)
        out.append(f"| lấy prompt `{prompts[0].name}` | | {prompt.messages[0].content.text} |\n")
        return "\n".join(out)


def trace():
    """Gửi thẳng từng dòng JSON-RPC vào stdin của server, để thấy tin nhắn thật mà client và server trao đổi."""
    me = {"name": "client.py", "version": "1.0.0"}
    new = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientInfo": me,
           "io.modelcontextprotocol/clientCapabilities": {}}
    call = {"name": "get_issue_status", "arguments": {"issue_key": "BR-203"}}
    talks = [
        ("Bản 2025-11-25: bắt tay bằng initialize rồi mới gọi", [
            ("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": me}),
            ("notifications/initialized", None), ("tools/list", {}), ("tools/call", call)]),
        ("Bản 2026-07-28: không bắt tay, mỗi tin nhắn tự ghi phiên bản trong _meta", [
            ("server/discover", {"_meta": new}), ("tools/call", {**call, "_meta": new})]),
    ]
    out = []
    for title, messages in talks:
        out.append(f"### {title}\n")
        with subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True, encoding="utf-8") as server:
            for n, (method, params) in enumerate(messages, 1):
                message = {"jsonrpc": "2.0", "method": method}
                if params is not None:  # thông báo (notification) không có id và không có trả lời
                    message.update(id=n, params=params)
                server.stdin.write(json.dumps(message) + "\n")
                server.stdin.flush()
                out.append(f"**Client gửi `{method}`:**\n\n{as_json(message)}")
                if "id" in message:
                    out.append(f"**Server trả:**\n\n{as_json(json.loads(server.stdout.readline()))}")
            server.stdin.close()
    return "\n".join(out)


def wait_for_port():
    for _ in range(100):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)) == 0:
                return
        time.sleep(0.2)
    sys.exit("Server HTTP không khởi động được")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    stdio = anyio.run(explore, StdioServerParameters(command=sys.executable, args=[SERVER]))
    http = subprocess.Popen([sys.executable, SERVER, "--http"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_for_port()
        over_http = anyio.run(explore, f"http://127.0.0.1:{PORT}/mcp")
    finally:
        http.terminate()
    if over_http == stdio:
        over_http = "Cùng các lời gọi trên, kết quả giống hệt qua stdio.\n"
    print(stdio, "\nQua Streamable HTTP:", over_http)
    (ROOT / "log-client.md").write_text(
        f"# Log client gọi server\n\nChạy lúc {time.strftime('%Y-%m-%d %H:%M:%S')}. File này do client.py ghi.\n\n"
        f"## 1. Qua stdio\n\n{stdio}\n## 2. Qua Streamable HTTP\n\nServer chạy ở http://127.0.0.1:{PORT}/mcp.\n\n{over_http}\n"
        f"## 3. Tin nhắn JSON-RPC qua stdio\n\n{trace()}", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
