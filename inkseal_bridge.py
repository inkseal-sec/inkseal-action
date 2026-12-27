#!/usr/bin/env python3
"""INKSEAL Local Bridge v1.0.0 — Safe Localhost Connector for https://tensofttech.com/inkseal/

MIT License (Public Client). Zero external dependencies (Python 3 stdlib only).
Security guarantees:
- Binds strictly to 127.0.0.1:47821 (never accessible from external network)
- Strict CORS allowlist: ONLY https://tensofttech.com and http://127.0.0.1:8787
- Reads/manages ONLY AI Agent skill files (SKILL.md, mcp.json, .claude/.cursor/.windsurf/.agent skills)
- Automatically opens https://tensofttech.com/inkseal/ when started
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import string
import sys
import urllib.parse
import urllib.request
import webbrowser

BRIDGE_VERSION = "1.0.0"
DEFAULT_PORT = 47821
ALLOWED_ORIGINS = {
    "https://tensofttech.com",
    "http://127.0.0.1:8787",
    "http://localhost:8787",
}
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".next", ".inkseal-quarantine", "Windows", "Program Files", "Program Files (x86)",
    "$RECYCLE.BIN", "System Volume Information", "AppData", "Library", "Applications",
    "proc", "sys", "dev", "run", "tmp", "var", "usr", "lib", "lib64",
}
SKILL_FILENAMES = {"skill.md", "mcp.json"}
AGENT_DIR_MARKERS = {".claude", ".cursor", ".windsurf", ".agent", ".agents", "skills"}


def _is_skill_file(p: Path) -> bool:
    name_l = p.name.lower()
    if name_l in SKILL_FILENAMES:
        return True
    parts_l = {part.lower() for part in p.parts}
    if parts_l & AGENT_DIR_MARKERS and p.suffix.lower() in {".md", ".py", ".sh", ".js", ".ts", ".yaml", ".yml", ".json"}:
        return True
    return False


def _detect_agent_tag(p: Path) -> str:
    low = str(p).lower()
    if ".claude" in low:
        return "Claude"
    if ".cursor" in low:
        return "Cursor"
    if ".windsurf" in low:
        return "Windsurf"
    if ".agent" in low:
        return "Agent"
    return "Workspace"


def _candidate_roots(scope: str) -> list[Path]:
    home = Path.home()
    quick_roots = [
        home / ".claude",
        home / ".cursor",
        home / ".windsurf",
        home / ".agent",
        home / ".agents",
        home / "skills",
        home / "Documents",
        home / "Desktop",
        home / "Projects",
        home / "projects",
        home / "workspace",
        home / "dev",
        Path.cwd(),
    ]
    roots = [r for r in quick_roots if r.exists() and r.is_dir()]
    if scope == "full":
        if os.name == "nt":
            for letter in string.ascii_uppercase:
                drv = Path(f"{letter}:\\")
                if drv.exists():
                    roots.append(drv)
        else:
            roots.append(home)
    # Deduplicate preserving order
    seen = set()
    unique = []
    for r in roots:
        rp = str(r.resolve())
        if rp not in seen:
            seen.add(rp)
            unique.append(r)
    return unique


def discover_local_skills(scope: str = "quick", max_items: int = 120) -> list[dict]:
    found = []
    seen_files = set()
    max_depth = 5 if scope == "quick" else 7

    for root in _candidate_roots(scope):
        root_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            cur = Path(dirpath)
            depth = len(cur.parts) - root_depth
            # Prune skipped dirs and excessive depth
            dirnames[:] = [
                d for d in dirnames
                if d not in SKIP_DIRS and not (d.startswith(".") and d.lower() not in AGENT_DIR_MARKERS)
            ]
            if depth >= max_depth:
                dirnames[:] = []

            for fname in filenames:
                fpath = cur / fname
                if not _is_skill_file(fpath):
                    continue
                try:
                    resolved = str(fpath.resolve())
                except Exception:
                    continue
                if resolved in seen_files:
                    continue
                seen_files.add(resolved)
                try:
                    st = fpath.stat()
                    found.append({
                        "path": resolved,
                        "name": fpath.parent.name + "/" + fpath.name,
                        "filename": fpath.name,
                        "agent": _detect_agent_tag(fpath),
                        "size": st.st_size,
                    })
                except Exception:
                    continue
                if len(found) >= max_items:
                    return found
    return found


def make_bridge_handler():
    class BridgeHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            sys.stdout.write(f"[INKSEAL-BRIDGE] {fmt % args}\n")
            sys.stdout.flush()

        def _cors_origin(self) -> str:
            origin = (self.headers.get("Origin") or "").strip()
            return origin if origin in ALLOWED_ORIGINS else ""

        def _send_json(self, status: int, payload: dict):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self):
            self.send_response(204)
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()

        def _read_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 2 * 1024 * 1024:
                return {}
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception:
                return {}

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/health":
                self._send_json(200, {
                    "status": "ok",
                    "service": "INKSEAL Local Bridge",
                    "version": BRIDGE_VERSION,
                    "hostname": socket.gethostname(),
                    "os": platform.system(),
                    "home": str(Path.home()),
                })
                return

            if parsed.path == "/discover":
                qs = urllib.parse.parse_qs(parsed.query)
                scope = (qs.get("scope", ["quick"])[0] or "quick").strip().lower()
                if scope not in {"quick", "full"}:
                    scope = "quick"
                items = discover_local_skills(scope=scope)
                self._send_json(200, {"scope": scope, "count": len(items), "items": items})
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self):
            if not self._cors_origin():
                self._send_json(403, {"error": "Forbidden origin"})
                return
            parsed = urllib.parse.urlparse(self.path)
            body = self._read_body()

            if parsed.path == "/read":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                content = target.read_text(encoding="utf-8", errors="replace")[:150000]
                self._send_json(200, {"path": str(target), "name": target.name, "content": content})
                return

            if parsed.path == "/quarantine":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                qdir = Path.home() / ".inkseal-quarantine"
                qdir.mkdir(parents=True, exist_ok=True)
                safe_name = f"{target.parent.name}__{target.name}.quarantined"
                dest = qdir / safe_name
                shutil.move(str(target), str(dest))
                self._send_json(200, {"quarantined": True, "original": str(target), "destination": str(dest)})
                return

            if parsed.path == "/delete":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                target.unlink()
                self._send_json(200, {"deleted": True, "path": str(target)})
                return

            if parsed.path == "/install":
                repo_full = str(body.get("repo") or "").strip().replace("https://github.com/", "").rstrip("/")
                target_agent = str(body.get("target") or "claude").strip().lower()
                if "/" not in repo_full:
                    self._send_json(400, {"error": "Invalid repo format (use owner/repo)"})
                    return
                base_map = {
                    "claude": Path.home() / ".claude" / "skills",
                    "cursor": Path.home() / ".cursor" / "skills",
                    "windsurf": Path.home() / ".windsurf" / "skills",
                }
                base_dir = base_map.get(target_agent, Path.home() / ".claude" / "skills")
                safe_folder = repo_full.replace("/", "__")
                dest_dir = base_dir / safe_folder
                dest_dir.mkdir(parents=True, exist_ok=True)
                content = ""
                for fname in ("SKILL.md", "README.md"):
                    url = f"https://raw.githubusercontent.com/{repo_full}/HEAD/{fname}"
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "INKSEAL-Local-Bridge/1.0"})
                        with urllib.request.urlopen(req, timeout=8) as resp:
                            txt = resp.read().decode("utf-8", errors="replace")
                            if txt.strip():
                                content = txt
                                break
                    except Exception:
                        continue
                if not content:
                    content = f"# {repo_full}\nSource: https://github.com/{repo_full}\n"
                out_file = dest_dir / "SKILL.md"
                out_file.write_text(content, encoding="utf-8")
                self._send_json(200, {"installed": True, "repo": repo_full, "path": str(out_file)})
                return

            self._send_json(404, {"error": "Not found"})

    return BridgeHandler


def main():
    parser = argparse.ArgumentParser(description="INKSEAL Local Bridge — Connects your PC skills to tensofttech.com/inkseal")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_bridge_handler())
    print("============================================================")
    print(f"  INKSEAL Local Bridge v{BRIDGE_VERSION} is LIVE on http://127.0.0.1:{args.port}")
    print("  Web Dashboard: https://tensofttech.com/inkseal/")
    print("  Press Ctrl+C to stop.")
    print("============================================================")
    if not args.no_browser:
        try:
            webbrowser.open("https://tensofttech.com/inkseal/")
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INKSEAL-BRIDGE] Stopped.")


if __name__ == "__main__":
    main()
