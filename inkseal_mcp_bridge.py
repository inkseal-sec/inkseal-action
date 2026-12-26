#!/usr/bin/env python3
"""INKSEAL Thin MCP Stdio Bridge (Public Client Wrapper — Zero Proprietary Engine Code).

For MCP clients (e.g. Claude Desktop, Cursor, Codex, Antigravity) that prefer local stdio
transport: forwards JSON-RPC 2.0 lines over HTTPS to https://tensofttech.com/inkseal/mcp
using the customer's INKSEAL_API_KEY.
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MCP_ENDPOINT = os.environ.get("INKSEAL_MCP_URL", "https://tensofttech.com/inkseal/mcp").strip()
API_KEY = os.environ.get("INKSEAL_API_KEY", "").strip()


def forward_rpc(line: str) -> None:
    if not API_KEY:
        try:
            req_id = json.loads(line).get("id")
        except Exception:
            req_id = None
        err = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32001, "message": "Missing INKSEAL_API_KEY env var"}}
        sys.stdout.write(json.dumps(err) + "\n")
        sys.stdout.flush()
        return

    req = Request(
        MCP_ENDPOINT,
        data=line.encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-API-Key": API_KEY,
            "User-Agent": "INKSEAL-MCP-Bridge/3.8",
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8").strip()
            if body:
                sys.stdout.write(body + "\n")
                sys.stdout.flush()
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace").strip()
        if body:
            sys.stdout.write(body + "\n")
            sys.stdout.flush()
    except URLError as exc:
        err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32002, "message": f"INKSEAL MCP unreachable: {exc.reason}"}}
        sys.stdout.write(json.dumps(err) + "\n")
        sys.stdout.flush()


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if line:
            forward_rpc(line)


if __name__ == "__main__":
    main()
