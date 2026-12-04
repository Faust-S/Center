"""Public-only MCP interoperability probe, not an Agent runtime or Office editor.

Calls initialize and tools/list only. Does not read any user files, call
Office/COM tools, accept authorization, or publish installed binaries.
"""
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time

PROTOCOL = "2025-11-25"
MAX_FRAME = 8 * 1024 * 1024


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",",":"), allow_nan=False)


def schema_features(value):
    result = set()
    def walk(v, depth=0):
        if depth > 64:
            raise ValueError("schema_depth")
        if isinstance(v, dict):
            if v.get("type") == "array":
                result.add("array")
            if depth and v.get("type") == "object":
                result.add("object")
                if v.get("additionalProperties") is not False:
                    result.add("open_object")
            for key in ("anyOf","oneOf","allOf","$ref","$defs","prefixItems"):
                if key in v:
                    result.add(key)
            if isinstance(v.get("type"), list):
                result.add("union_type")
            for child in v.values():
                walk(child, depth+1)
        elif isinstance(v, list):
            for child in v:
                walk(child, depth+1)
    walk(value)
    return sorted(result)


def probe(kind, root, argv):
    env = os.environ.copy()
    env.update(MCP_TRANSPORT="stdio", FASTMCP_LOG_LEVEL="ERROR",
               EXCELMCP_TELEMETRY_MODE="off", APPINSIGHTS_CONNECTION_STRING="",
               DOTNET_CLI_TELEMETRY_OPTOUT="1")
    for key in tuple(env):
        if any(word in key.upper() for word in ("TOKEN","SECRET","PASSWORD","API_KEY")):
            env.pop(key)
    proc = subprocess.Popen(argv,cwd=root,env=env,stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    q = queue.Queue()
    def read():
        try:
            while True:
                raw = proc.stdout.readline(MAX_FRAME+1)
                if not raw:
                    break
                if len(raw)>MAX_FRAME or not raw.endswith(b"\n"):
                    q.put(RuntimeError("frame_limit"))
                    break
                try:
                    row = json.loads(raw)
                except Exception:
                    q.put(RuntimeError("non_json_stdout"))
                    break
                q.put(row)
        finally:
            q.put(None)
    threading.Thread(target=read,daemon=True).start()

    seq = 0
    def send(body):
        proc.stdin.write((canonical(body)+"\n").encode("utf-8"))
        proc.stdin.flush()

    def call(method,params):
        nonlocal seq
        seq += 1
        send({"jsonrpc":"2.0","id":seq,"method":method,"params":params})
        until = time.monotonic()+60
        while True:
            remaining=until-time.monotonic()
            if remaining<=0:
                raise TimeoutError("response_timeout")
            try:
                row=q.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError("response_timeout") from None
            if row is None:
                raise RuntimeError("process_stdout_closed")
            if isinstance(row,Exception):
                raise row
            if not isinstance(row,dict) or row.get("jsonrpc")!="2.0":
                raise ValueError("invalid_jsonrpc")
            if row.get("id")==seq:
                if "error" in row:
                    raise RuntimeError("jsonrpc_error_"+str(row["error"].get("code","unknown")))
                if not isinstance(row.get("result"),dict):
                    raise ValueError("missing_result")
                return row["result"]
            if "id" in row and "method" in row:
                # No elicitation, sampling or other callbacks are approved.
                send({"jsonrpc":"2.0","id":row["id"],"error":{"code":-32601,"message":"Probe does not support server requests"}})

    try:
        init=call("initialize",{"protocolVersion":PROTOCOL,"capabilities":{},
                                "clientInfo":{"name":"iwxa-public-interop-probe","version":"1.0"}})
        version=init.get("protocolVersion")
        info=init.get("serverInfo")
        if not isinstance(version,str) or not isinstance(info,dict):
            raise ValueError("invalid_initialize")
        print("MCP_INITIALIZE="+canonical({"candidate":kind,"requested":PROTOCOL,
             "negotiated":version,"server_name":info.get("name"),"server_version":info.get("version")}),flush=True)
        send({"jsonrpc":"2.0","method":"notifications/initialized","params":{}})
        tools=[]
        cursor=None
        cursors=set()
        for _ in range(20):
            listing=call("tools/list",{"cursor":cursor} if cursor else {})
            rows=listing.get("tools")
            if not isinstance(rows,list):
                raise ValueError("invalid_tools_list")
            tools.extend(rows)
            if len(tools)>2000:
                raise ValueError("catalog_limit")
            cursor=listing.get("nextCursor")
            if not cursor:
                break
            if not isinstance(cursor,str) or cursor in cursors:
                raise ValueError("cursor_loop")
            cursors.add(cursor)
        else:
            raise ValueError("pagination_limit")
        names=[]
        summary=[]
        for tool in tools:
            if not isinstance(tool,dict) or not isinstance(tool.get("name"),str) or not isinstance(tool.get("inputSchema"),dict):
                raise ValueError("invalid_tool")
            name=tool["name"]
            names.append(name)
            schema=tool["inputSchema"]
            properties=schema.get("properties")
            properties=properties if isinstance(properties,dict) else {}
            action=properties.get("action")
            actions=action.get("enum") if isinstance(action,dict) else None
            summary.append({"name":name,"features":schema_features(schema),
                            "root_closed":schema.get("additionalProperties") is False,
                            "fields":sorted(properties),
                            "actions":actions if isinstance(actions,list) else None,
                            "schema_sha256":hashlib.sha256(canonical(schema).encode()).hexdigest()})
        if not tools or len(set(names))!=len(names):
            raise ValueError("empty_or_duplicate_catalog")
        print("MCP_CATALOG="+canonical({"candidate":kind,"tool_count":len(tools),
              "schema_catalog_sha256":hashlib.sha256(canonical(sorted(
                  [{"name":t["name"],"inputSchema":t["inputSchema"]} for t in tools],
                  key=lambda t:t["name"])).encode()).hexdigest(),
              "matches_agent_protocol":version==PROTOCOL}),flush=True)
        for row in sorted(summary,key=lambda t:t["name"]):
            print("MCP_TOOL="+canonical(row),flush=True)
        # Only public source-derived MCP schema data, never private code, credentials,
        # machine paths, tool results, or user documents.
        exported = {
            "candidate": kind,
            "protocol_version": version,
            "server": {"name": info.get("name"), "version": info.get("version")},
            "tools": sorted([{"name": t["name"], "inputSchema": t["inputSchema"]}
                             for t in tools], key=lambda t: t["name"]),
        }
        Path("public-catalog-"+kind+".json").write_text(canonical(exported), encoding="utf-8")
        print("MCP_CATALOG_PROBE=PASS",flush=True)
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=6)


if __name__=="__main__":
    kind=sys.argv[1]
    root=Path(sys.argv[2]).resolve(strict=True)
    if kind=="word":
        argv=[str(root/".venv"/"Scripts"/"python.exe"),"-m","word_document_server.main"]
    elif kind=="excel":
        argv=["dotnet",str(root/"src"/"ExcelMcp.McpServer"/"bin"/"Release"/"net10.0-windows"/"Sbroenne.ExcelMcp.McpServer.dll")]
    elif kind=="powerpoint":
        argv=["dotnet",str(root/"src"/"PowerPointMcp.McpServer"/"bin"/"Release"/"net10.0-windows"/"Sbroenne.PowerPointMcp.McpServer.dll")]
    else:
        raise ValueError("candidate")
    try:
        probe(kind,root,argv)
    except Exception as exc:
        print("MCP_CATALOG_PROBE=FAIL "+type(exc).__name__+":"+str(exc)[:150],flush=True)
        sys.exit(1)
