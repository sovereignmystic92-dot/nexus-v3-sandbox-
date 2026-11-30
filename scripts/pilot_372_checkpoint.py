"""Synthetic checkpoint test; no provider credentials or transcript content."""
import json
import subprocess
import tempfile
import sys

binary = sys.argv[1]
state = {"status": "pending", "source": "synthetic-pilot-372", "stage": "retrieved"}

def call(tool, arguments, cwd):
    messages = [
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"nexus-pilot","version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":tool,"arguments":arguments}},
    ]
    with subprocess.Popen([binary,"mcp","serve","--tools","core"], cwd=cwd,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
        try:
            for msg in messages:
                p.stdin.write(json.dumps(msg)+"\n")
                p.stdin.flush()
                if "id" not in msg:
                    continue
                while True:
                    line = p.stdout.readline()
                    if not line:
                        raise RuntimeError("MCP closed before response")
                    response = json.loads(line)
                    if response.get("id") == msg["id"]:
                        break
                if "error" in response or response.get("result",{}).get("isError"):
                    raise RuntimeError("MCP operation failed")
            return response["result"]
        finally:
            p.terminate()

with tempfile.TemporaryDirectory() as cwd:
    subprocess.run([binary,"init","--store-only","--quiet"],cwd=cwd,check=True)
    call("checkpoint_save",{"agent_id":"pilot-372","state":json.dumps(state)},cwd)
    result = call("checkpoint_resume",{"agent_id":"pilot-372"},cwd)
    text = "\n".join(item.get("text","") for item in result.get("content",[]))
    marker = "State:"
    if marker not in text:
        raise RuntimeError("Missing checkpoint state")
    restored, _ = json.JSONDecoder().raw_decode(text.split(marker,1)[1].lstrip())
    if restored != state:
        raise RuntimeError("Checkpoint mismatch")
    print("Synthetic checkpoint restored in fresh process")
