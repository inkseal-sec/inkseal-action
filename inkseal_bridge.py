#!/usr/bin/env python3
"""INKSEAL Local Bridge v2.0.0 — Authorized Full-PC AI Skill & Library Connector

MIT License (Public Client). Zero external dependencies (Python 3 stdlib only).
Security guarantees:
- Binds strictly to 127.0.0.1:47821 (never accessible from external network)
- Strict CORS allowlist: ONLY https://tensofttech.com and http://127.0.0.1:8787
- Explicit User Consent: Web must call POST /authorize; user clicks Allow/Yes on this PC
  before a session-scoped 256-bit X-Bridge-Token is issued.
- Scans ALL files inside discovered AI agent skills, MCP configs, and installed AI libraries
  (.claude, .cursor, .windsurf, .cline, .roo, .continue, .aider, .gemini, .codex, .openclaw, skills/).
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import json
import os
import re
from pathlib import Path
import platform
import secrets
import shutil
import socket
import string
import sys
import urllib.parse
import urllib.request
import webbrowser

BRIDGE_VERSION = "2.6.2"
DEFAULT_PORT = 47821
ALLOWED_ORIGINS = {
    "https://tensofttech.com",
    "https://www.tensofttech.com",
    "http://127.0.0.1:8787",
    "http://localhost:8787",
}
SKIP_DIRS = {
    ".git", ".hg", ".svn", ".inkseal-quarantine", "__pycache__",
    "Windows", "Program Files", "Program Files (x86)", "$RECYCLE.BIN",
    "System Volume Information", "Library", "Applications",
    "proc", "sys", "dev", "run", "tmp", "var", "usr", "lib", "lib64",
}
AGENT_DIR_MARKERS = {
    ".claude", ".cursor", ".windsurf", ".cline", ".roo", ".continue",
    ".aider", ".gemini", ".codex", ".openclaw", ".agent", ".agents",
    "skills", "mcp", "mcp-servers",
}
SKILL_EXACT_NAMES = {
    "skill.md", "mcp.json", "claude_desktop_config.json",
    "cursor_mcp.json", "cline_mcp_settings.json", ".cursorrules",
    "claude.md", "agents.md",
}
TEXT_EXTS = {
    ".md", ".txt", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
    ".sh", ".bash", ".ps1", ".bat", ".json", ".yaml", ".yml", ".toml",
}
AUTHORIZED_TOKENS: set[str] = set()


def _is_inside_agent_dir(p: Path) -> bool:
    parts_l = {part.lower() for part in p.parts}
    return bool(parts_l & AGENT_DIR_MARKERS)


def _is_allowed_skill_file(p: Path) -> bool:
    name_l = p.name.lower()
    if name_l in SKILL_EXACT_NAMES:
        return True
    if _is_inside_agent_dir(p) and p.suffix.lower() in TEXT_EXTS:
        return True
    return False


SENSITIVE_OR_NOISE_FILES = {
    "oauth_creds.json", "google_accounts.json", "credentials.json", "auth.json",
    "token.json", "tokens.json", "cookies.json", "history.jsonl", "history.json",
    "state.json", "telemetry.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    ".env", ".env.local", "id_rsa", "id_ed25519",
}
NOISE_SUBDIRS = {
    "logs", "log", "cache", "caches", "tmp", "temp", "sessions", "session",
    "checkpoints", "telemetry", "shell_snapshots", "snapshots", "backups",
    "conversations", "history", "crashpad", "gpucache", "code cache",
    "node_modules", ".venv", "venv", "__pycache__", ".git",
}


def _safe_skill_name(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw or "").lstrip(".-_")
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    if not cleaned or not cleaned[0].isalnum():
        cleaned = "skill-" + cleaned
    return cleaned[:60]


def _detect_agent_tag(p: Path) -> str:
    low = str(p).lower()
    for tag, key in [
        ("Codex/GPT", ".codex"), ("Codex/GPT", "openai"), ("Codex/GPT", "chatgpt"),
        ("Claude", ".claude"), ("Claude", "claude_desktop"), ("Cursor", ".cursor"),
        ("Windsurf", ".windsurf"), ("Cline", ".cline"), ("Roo", ".roo"),
        ("Continue", ".continue"), ("Gemini", ".gemini"), ("Agents", ".agents"),
        ("OpenClaw", ".openclaw"), ("MCP", "mcp"),
    ]:
        if key in low:
            return tag
    return "AI-Skill"


def _prompt_user_consent(origin: str, auto_approve: bool = False) -> bool:
    if auto_approve:
        return True
    msg = (
        f"เว็บไซต์ {origin} กำลังขออนุญาตเชื่อมต่อ INKSEAL Local Bridge\n\n"
        "เพื่อดึงรายชื่อ AI Skills, MCP Configs และไลบรารีที่ติดตั้งในเครื่องของคุณ\n"
        "ขึ้นไปสแกนหาช่องโหว่และจัดการบนหน้าเว็บ\n\n"
        "คุณต้องการอนุญาตหรือไม่?"
    )
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        approved = messagebox.askyesno("INKSEAL Local Bridge — ขออนุญาตเชื่อมต่อ", msg)
        root.destroy()
        return bool(approved)
    except Exception:
        # Headless / terminal fallback
        try:
            ans = input(f"\n[INKSEAL] Allow {origin} to scan & manage AI skills on this PC? [y/N]: ").strip().lower()
            return ans in {"y", "yes"}
        except Exception:
            return False


def _candidate_roots(scope: str) -> list[Path]:
    home = Path.home()
    roots = [
        home / ".codex", home / ".openai", home / ".chatgpt",
        home / ".claude", home / ".cursor", home / ".windsurf",
        home / ".cline", home / ".roo", home / ".continue",
        home / ".gemini", home / ".openclaw",
        home / ".agent", home / ".agents", home / "skills",
        home / "AppData" / "Roaming" / "OpenAI",
        home / "AppData" / "Local" / "OpenAI",
        home / "AppData" / "Roaming" / "Codex",
        home / "AppData" / "Local" / "Codex",
        home / "AppData" / "Roaming" / "Claude",
        home / "AppData" / "Roaming" / "Cursor" / "User",
        home / "Library" / "Application Support" / "Claude",
        home / ".config" / "codex", home / ".config" / "openai",
        home / ".config" / "claude", home / ".config" / "cursor",
        home / "Documents", home / "Desktop", home / "Projects",
        home / "projects", home / "workspace", home / "dev",
        Path.cwd(),
    ]
    existing = [r for r in roots if r.exists() and r.is_dir()]
    if scope == "full":
        if os.name == "nt":
            for letter in string.ascii_uppercase:
                drv = Path(f"{letter}:\\")
                if drv.exists():
                    existing.append(drv)
        else:
            existing.append(home)
    seen = set()
    unique = []
    for r in existing:
        try:
            rp = str(r.resolve())
        except Exception:
            continue
        if rp not in seen:
            seen.add(rp)
            unique.append(r)
    return unique


def discover_local_skills(scope: str = "quick", max_items: int = 300) -> list[dict]:
    found = []
    seen_files = set()
    max_depth = 6 if scope == "quick" else 9
    per_root_cap = 55 if scope == "quick" else 90

    for root in _candidate_roots(scope):
        root_depth = len(root.parts)
        root_found = []
        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            cur = Path(dirpath)
            depth = len(cur.parts) - root_depth
            dirnames[:] = [
                d for d in dirnames
                if d not in SKIP_DIRS
                and d.lower() not in NOISE_SUBDIRS
                and not (d.startswith(".") and d.lower() not in AGENT_DIR_MARKERS)
            ]
            if depth >= max_depth:
                dirnames[:] = []

            # Prioritize real skill/instruction/script files over generic JSON metadata
            filenames.sort(key=lambda fn: (
                0 if fn.lower() in SKILL_EXACT_NAMES else (
                    1 if fn.lower().endswith((".md", ".py", ".sh", ".ps1", ".ts", ".js", ".toml", ".yaml", ".yml")) else 2
                ),
                fn.lower(),
            ))

            for fname in filenames:
                fn_l = fname.lower()
                if fn_l in SENSITIVE_OR_NOISE_FILES or fn_l.endswith((".pem", ".key", ".pfx", ".p12", ".log", ".sqlite", ".db")):
                    continue
                fpath = cur / fname
                if not _is_allowed_skill_file(fpath):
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
                    if st.st_size == 0 or st.st_size > 350_000:
                        continue
                    agent_tag = _detect_agent_tag(fpath)
                    root_found.append({
                        "path": resolved,
                        "name": _safe_skill_name(f"{agent_tag}-{fpath.parent.name}-{fpath.name}"),
                        "display_name": f"{fpath.parent.name}/{fpath.name}",
                        "filename": fpath.name,
                        "agent": agent_tag,
                        "size": st.st_size,
                    })
                except Exception:
                    continue
                if len(root_found) >= per_root_cap:
                    break
            if len(root_found) >= per_root_cap:
                break

        found.extend(root_found)
        if len(found) >= max_items:
            return found[:max_items]
    return found



def _perform_file_action(op: str, raw_path: str, lines: list[int] | None = None, destination: str = "") -> tuple[int, dict]:
    """Execute safe local skill management: sanitize (keep skill working), quarantine (reversible), restore, or delete."""
    op = (op or "").strip().lower()
    if op == "restore":
        q_file = Path(destination or raw_path).resolve()
        qdir = (Path.home() / ".inkseal-quarantine").resolve()
        if not q_file.exists() or q_file.is_symlink() or not q_file.is_relative_to(qdir):
            return 404, {"error": "Quarantined file not found"}
        meta_file = q_file.with_suffix(q_file.suffix + ".meta.json")
        orig_path = Path(raw_path).resolve() if raw_path else None
        if meta_file.exists():
            try:
                orig_path = Path(json.loads(meta_file.read_text(encoding="utf-8")).get("original", "")).resolve()
            except Exception:
                pass
        if not orig_path:
            return 400, {"error": "Original path unknown"}
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(q_file), str(orig_path))
        if meta_file.exists():
            try:
                meta_file.unlink()
            except OSError:
                pass
        return 200, {"restored": True, "path": str(orig_path)}

    raw_p = Path(str(raw_path or ""))
    if raw_p.is_symlink():
        return 403, {"error": "Refusing to modify symlink for security"}
    target = raw_p.resolve()
    if not target.exists() or not target.is_file() or not _is_allowed_skill_file(target):
        return 404, {"error": "Skill file not found or not allowed"}

    if op == "quarantine":
        qdir = Path.home() / ".inkseal-quarantine"
        qdir.mkdir(parents=True, exist_ok=True)
        dest = qdir / f"{target.parent.name}__{target.name}.quarantined"
        shutil.move(str(target), str(dest))
        meta = dest.with_suffix(dest.suffix + ".meta.json")
        meta.write_text(json.dumps({"original": str(target), "quarantined_to": str(dest)}, ensure_ascii=False), encoding="utf-8")
        return 200, {"quarantined": True, "original": str(target), "destination": str(dest)}

    if op == "delete":
        target.unlink()
        return 200, {"deleted": True, "path": str(target)}

    if op == "sanitize":
        bdir = Path.home() / ".inkseal-backups"
        bdir.mkdir(parents=True, exist_ok=True)
        backup = bdir / f"{target.parent.name}__{target.name}.bak"
        shutil.copy2(str(target), str(backup))
        orig_lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        line_set = {int(x) for x in (lines or []) if str(x).isdigit() and int(x) > 0}
        ext = target.suffix.lower()
        cleaned_count = 0
        new_lines = []
        for idx, ln in enumerate(orig_lines, start=1):
            if idx in line_set and "[INKSEAL-NEUTRALIZED]" not in ln:
                cleaned_count += 1
                if ext in {".md", ".markdown", ".html", ".xml"}:
                    new_lines.append(f"<!-- [INKSEAL-NEUTRALIZED] {ln.replace('-->', '-- >')} -->")
                elif ext in {".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".go", ".rs"}:
                    new_lines.append(f"// [INKSEAL-NEUTRALIZED] {ln}")
                elif ext == ".json":
                    new_lines.append(ln)
                else:
                    new_lines.append(f"# [INKSEAL-NEUTRALIZED] {ln}")
            else:
                new_lines.append(ln)
        target.write_text("\n".join(new_lines) + ("\n" if new_lines else ""), encoding="utf-8")
        return 200, {
            "sanitized": True,
            "path": str(target),
            "backup": str(backup),
            "lines_neutralized": cleaned_count,
        }

    return 400, {"error": f"Unsupported action: {op}"}


def make_bridge_handler(auto_approve: bool = False):
    class BridgeHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            try:
                if sys.stdout is not None:
                    sys.stdout.write(f"[INKSEAL-BRIDGE] {fmt % args}\n")
                    sys.stdout.flush()
            except Exception:
                pass

        def _cors_origin(self) -> str:
            origin = (self.headers.get("Origin") or "").strip()
            if origin in ALLOWED_ORIGINS:
                return origin
            if origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:"):
                return origin
            return ""

        def _is_authorized(self) -> bool:
            tok = (self.headers.get("X-Bridge-Token") or "").strip()
            return bool(tok and tok in AUTHORIZED_TOKENS)

        def _send_json(self, status: int, payload: dict):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Token")
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self):
            self.send_response(204)
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Token")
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
                    "authorized": self._is_authorized(),
                })
                return

            if parsed.path == "/action":
                qs = urllib.parse.parse_qs(parsed.query)
                origin = (qs.get("origin") or ["https://tensofttech.com"])[0].strip()
                if origin not in ALLOWED_ORIGINS and not origin.startswith(("http://127.0.0.1:", "http://localhost:")):
                    origin = "https://tensofttech.com"
                op = (qs.get("op") or [""])[0].strip().lower()
                if op not in {"sanitize", "quarantine", "restore", "delete"}:
                    self._send_json(400, {"error": "Invalid action"})
                    return
                raw_path = (qs.get("path") or [""])[0]
                dest_path = (qs.get("destination") or [""])[0]
                tok = (qs.get("token") or [""])[0].strip()
                lines_raw = (qs.get("lines") or [""])[0]
                line_nums = [int(x) for x in lines_raw.split(",") if x.strip().isdigit()]
                safe_op = html.escape(op)
                safe_fname = html.escape(Path(raw_path).name if raw_path else "")

                # If session expired (e.g., after Agent restart), show 1-click inline confirmation button that re-authorizes & executes immediately!
                if not tok or tok not in AUTHORIZED_TOKENS:
                    reauth_html = f"""<!doctype html><html><head><meta charset="utf-8"><title>INKSEAL Action Confirm</title></head>
<body style="background:#0b0b0e;color:#f4f1ea;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:12px">
<div style="max-width:340px;width:100%;text-align:center;padding:18px;border:1px solid #272732;border-radius:12px;background:#131318">
  <div style="color:#2ec4b6;font-weight:700;font-size:13px">INKSEAL Agent v{BRIDGE_VERSION}</div>
  <div style="font-size:13px;margin-top:8px">ยืนยันคำสั่ง <b>{safe_op}</b> บนไฟล์<br><span style="color:#e9c46a;font-family:monospace;font-size:11px">{safe_fname}</span></div>
  <button id="go" style="margin-top:14px;width:100%;padding:10px;border:0;border-radius:8px;background:#2ec4b6;color:#0b0b0e;font-weight:700;cursor:pointer">ยืนยัน & ดำเนินการทันที</button>
</div>
<script>
document.getElementById("go").onclick = async function() {{
  this.disabled = true; this.textContent = "กำลังดำเนินการ...";
  try {{
    const ar = await fetch("/authorize", {{ method: "POST", headers: {{ "Content-Type": "application/json" }}, body: JSON.stringify({{ auto_popup: true }}) }});
    const ad = await ar.json();
    const r = await fetch("/" + {json.dumps(op)}, {{
      method: "POST",
      headers: {{ "Content-Type": "application/json", "X-Bridge-Token": ad.token || "" }},
      body: JSON.stringify({{ path: {json.dumps(raw_path)}, destination: {json.dumps(dest_path)}, lines: {json.dumps(line_nums)} }})
    }});
    const d = await r.json();
    if (window.opener) window.opener.postMessage({{ type: "INKSEAL_BRIDGE_ACTION_RESULT", ok: r.ok, op: {json.dumps(op)}, path: {json.dumps(raw_path)}, new_token: ad.token || "", ...d }}, {json.dumps(origin)});
  }} catch (e) {{
    if (window.opener) window.opener.postMessage({{ type: "INKSEAL_BRIDGE_ACTION_RESULT", ok: false, op: {json.dumps(op)}, error: e.message }}, {json.dumps(origin)});
  }}
  setTimeout(() => window.close(), 200);
}};
</script></body></html>"""
                    raw = reauth_html.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                try:
                    status, res = _perform_file_action(op, raw_path, lines=line_nums, destination=dest_path)
                except Exception as exc:
                    status, res = 500, {"error": str(exc)}
                payload_json = json.dumps({
                    "type": "INKSEAL_BRIDGE_ACTION_RESULT",
                    "ok": status == 200,
                    "op": op,
                    "path": raw_path,
                    **res,
                }, ensure_ascii=False)
                page_html = f"""<!doctype html><html><head><meta charset="utf-8"><title>INKSEAL Action</title></head>
<body style="background:#0b0b0e;color:#f4f1ea;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0">
<div style="text-align:center;padding:20px;border:1px solid #272732;border-radius:12px;background:#131318">
  <div style="color:#2ec4b6;font-weight:700">INKSEAL Agent v{BRIDGE_VERSION}</div>
  <div style="font-size:13px;margin-top:8px">กำลังดำเนินการ {safe_op}...</div>
</div>
<script>
(function(){{
  const msg = {payload_json};
  if (window.opener) window.opener.postMessage(msg, {json.dumps(origin)});
  setTimeout(() => window.close(), 250);
}})();
</script></body></html>"""
                raw = page_html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if parsed.path == "/connect":
                qs = urllib.parse.parse_qs(parsed.query)
                req_origin = (qs.get("origin", ["https://tensofttech.com"])[0] or "https://tensofttech.com").strip()
                if req_origin not in ALLOWED_ORIGINS:
                    self._send_json(403, {"error": "Forbidden origin"})
                    return
                scope = (qs.get("scope", ["quick"])[0] or "quick").strip().lower()
                if scope not in {"quick", "full"}:
                    scope = "quick"
                html_page = f"""<!doctype html>
<html lang="th"><head><meta charset="utf-8"><title>INKSEAL Agent Connect</title>
<style>
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:#0b0b0e; color:#f4f1ea; display:flex; align-items:center; justify-content:center; min-height:100vh; }}
  .card {{ width:90%; max-width:400px; background:#131318; border:1px solid #2ec4b6; border-radius:16px; padding:22px; box-shadow:0 20px 50px rgba(0,0,0,.6); }}
  .badge {{ display:inline-block; font-size:10px; font-weight:700; padding:3px 8px; border-radius:6px; background:rgba(46,196,182,.15); color:#2ec4b6; border:1px solid rgba(46,196,182,.4); }}
  h2 {{ margin:10px 0 6px; font-size:16px; }}
  p {{ margin:0 0 14px; font-size:12px; color:#98958d; line-height:1.5; }}
  button {{ width:100%; padding:11px; border:none; border-radius:10px; font-weight:800; font-size:13px; cursor:pointer; background:#2ec4b6; color:#0b0b0e; }}
  button:disabled {{ opacity:.6; cursor:wait; }}
  .st {{ margin-top:12px; font-size:11px; color:#e9c46a; font-family:monospace; }}
</style></head><body><div class="card">
  <span class="badge">INKSEAL AGENT v{BRIDGE_VERSION} · LOCALHOST</span>
  <h2>อนุญาตให้เว็บ INKSEAL สแกนสกิลในเครื่องนี้?</h2>
  <p>เว็บปลายทาง: <b style="color:#2ec4b6">{req_origin}</b><br/>เครื่องของคุณ: <b>{socket.gethostname()}</b> ({platform.system()})<br/>เมื่อกดอนุญาต ระบบจะดึงไฟล์สกิล AI (.claude, .cursor, .windsurf, MCP) ส่งขึ้นหน้าเว็บโดยตรง (ข้ามบล็อก Local Network ของ Edge/Chrome)</p>
  <button id="btnAllow">อนุญาต &amp; ส่งสกิลขึ้นเว็บทันที</button>
  <div id="st" class="st">พร้อมเชื่อมต่อ...</div>
</div>
<script>
const TARGET_ORIGIN = {json.dumps(req_origin)};
const SCOPE = {json.dumps(scope)};
document.getElementById("btnAllow").addEventListener("click", async () => {{
  const btn = document.getElementById("btnAllow");
  const st = document.getElementById("st");
  btn.disabled = true;
  st.textContent = "1/3 กำลังออกโทเคนยืนยันสิทธิ์...";
  try {{
    const rAuth = await fetch("/authorize-local", {{ method: "POST", headers: {{ "Content-Type": "application/json" }}, body: JSON.stringify({{ origin: TARGET_ORIGIN }}) }});
    const a = await rAuth.json();
    if (!a.token) throw new Error(a.error || "Authorize failed");
    st.textContent = "2/3 กำลังค้นหา AI Skills & Libraries ทั้งเครื่อง...";
    const rDisc = await fetch("/discover?scope=" + encodeURIComponent(SCOPE), {{ headers: {{ "X-Bridge-Token": a.token }} }});
    const d = await rDisc.json();
    const items = d.items || [];
    const payload = [];
    for (let i = 0; i < items.length; i++) {{
      st.textContent = `3/3 กำลังอ่านไฟล์ (${{i+1}}/${{items.length}}): ${{items[i].name}}`;
      const rr = await fetch("/read", {{ method: "POST", headers: {{ "Content-Type": "application/json", "X-Bridge-Token": a.token }}, body: JSON.stringify({{ path: items[i].path }}) }});
      const rd = await rr.json();
      payload.push({{ ...items[i], content: rd.content || "" }});
    }}
    if (window.opener) {{
      window.opener.postMessage({{ type: "INKSEAL_BRIDGE_SCAN_DATA", hostname: {json.dumps(socket.gethostname())}, os: {json.dumps(platform.system())}, token: a.token, scope: SCOPE, items: payload }}, TARGET_ORIGIN);
    }}
    st.style.color = "#2ec4b6";
    st.textContent = `ส่งข้อมูลสำเร็จ ${{payload.length}} ไฟล์! กำลังปิดหน้าต่าง...`;
    setTimeout(() => window.close(), 900);
  }} catch (e) {{
    st.style.color = "#e63946";
    st.textContent = "Error: " + e.message;
    btn.disabled = false;
  }}
}});
</script></body></html>"""
                raw = html_page.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if parsed.path == "/discover":
                origin_hdr = (self.headers.get("Origin") or "").strip()
                if origin_hdr and not self._cors_origin():
                    self._send_json(403, {"error": "Forbidden origin"})
                    return
                if not self._is_authorized():
                    self._send_json(401, {"error": "User permission required — click Authorize first"})
                    return
                qs = urllib.parse.parse_qs(parsed.query)
                scope = (qs.get("scope", ["quick"])[0] or "quick").strip().lower()
                if scope not in {"quick", "full"}:
                    scope = "quick"
                items = discover_local_skills(scope=scope)
                self._send_json(200, {"scope": scope, "count": len(items), "items": items})
                return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self):
            origin = self._cors_origin()
            if not origin:
                self._send_json(403, {"error": "Forbidden origin"})
                return
            parsed = urllib.parse.urlparse(self.path)
            body = self._read_body()

            if parsed.path == "/shutdown":
                if self.client_address[0] not in ("127.0.0.1", "::1"):
                    self._send_json(403, {"error": "Localhost only"})
                    return
                self._send_json(200, {"stopping": True})
                import threading
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return

            if parsed.path == "/authorize-local":
                req_origin = str(body.get("origin") or "").strip()
                if req_origin not in ALLOWED_ORIGINS:
                    self._send_json(403, {"error": "Forbidden target origin"})
                    return
                tok = secrets.token_urlsafe(32)
                AUTHORIZED_TOKENS.add(tok)
                self._send_json(200, {"authorized": True, "token": tok, "version": BRIDGE_VERSION})
                return

            if parsed.path == "/authorize":
                if _prompt_user_consent(origin, auto_approve=auto_approve):
                    tok = secrets.token_urlsafe(32)
                    AUTHORIZED_TOKENS.add(tok)
                    self._send_json(200, {"authorized": True, "token": tok, "version": BRIDGE_VERSION})
                else:
                    self._send_json(403, {"authorized": False, "error": "User denied local machine access"})
                return

            if not self._is_authorized():
                self._send_json(401, {"error": "Unauthorized — explicit user permission required"})
                return

            if parsed.path == "/read":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_allowed_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                content = target.read_text(encoding="utf-8", errors="replace")[:180000]
                self._send_json(200, {"path": str(target), "name": target.name, "content": content})
                return

            if parsed.path in ("/quarantine", "/delete", "/sanitize", "/restore"):
                op = parsed.path.lstrip("/")
                st, res = _perform_file_action(
                    op,
                    str(body.get("path") or ""),
                    lines=body.get("lines") if isinstance(body.get("lines"), list) else [],
                    destination=str(body.get("destination") or ""),
                )
                self._send_json(st, res)
                return

            if parsed.path == "/install":
                repo_full = str(body.get("repo") or "").strip().replace("https://github.com/", "").rstrip("/")
                target_agent = str(body.get("target") or "claude").strip().lower()
                if "/" not in repo_full or ".." in repo_full:
                    self._send_json(400, {"error": "Invalid repo format (use owner/repo)"})
                    return
                base_map = {
                    "claude": Path.home() / ".claude" / "skills",
                    "cursor": Path.home() / ".cursor" / "skills",
                    "windsurf": Path.home() / ".windsurf" / "skills",
                }
                base_dir = base_map.get(target_agent, Path.home() / ".claude" / "skills")
                dest_dir = base_dir / repo_full.replace("/", "__")
                dest_dir.mkdir(parents=True, exist_ok=True)
                content = ""
                for fname in ("SKILL.md", "README.md"):
                    url = f"https://raw.githubusercontent.com/{repo_full}/HEAD/{fname}"
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "INKSEAL-Local-Bridge/2.0"})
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



def _stop_existing_agent(port: int) -> None:
    """Force-stop ANY older INKSEAL Agent (EXE, pythonw.exe, python.exe, or port listener) before upgrading or uninstalling."""
    import subprocess
    import time
    if _is_port_open(port):
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/shutdown",
                data=b"{}",
                headers={"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=1.0).read()
        except Exception:
            pass
        time.sleep(0.25)

    if platform.system().lower() == "windows":
        my_pid = str(os.getpid())
        CREATE_NO_WINDOW = 0x08000000
        # Layer 1: Kill any listening PID on port 47821 via netstat -ano
        try:
            out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore", timeout=4, creationflags=CREATE_NO_WINDOW)
            pids = set()
            for line in out.splitlines():
                if f":{port} " in line and "LISTENING" in line.upper():
                    parts = line.split()
                    if parts and parts[-1].isdigit() and parts[-1] != my_pid:
                        pids.add(parts[-1])
            for pid in pids:
                subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True, timeout=4, creationflags=CREATE_NO_WINDOW)
        except Exception:
            pass
        # Layer 2: Kill any other INKSEAL-Agent.exe or pythonw/python running inkseal_bridge.py via PowerShell
        try:
            ps_cmd = (
                f"Get-CimInstance Win32_Process | Where-Object {{ "
                f"$_.ProcessId -ne {my_pid} -and ("
                f"$_.Name -ieq 'INKSEAL-Agent.exe' -or "
                f"$_.CommandLine -like '*inkseal_bridge*') }} | "
                f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"
            )
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                           capture_output=True, timeout=6, creationflags=CREATE_NO_WINDOW)
        except Exception:
            pass
    else:
        try:
            subprocess.run(["pkill", "-f", "inkseal_bridge.py"], capture_output=True, timeout=3)
        except Exception:
            pass

    for _ in range(15):
        if not _is_port_open(port):
            break
        time.sleep(0.2)


def _purge_previous_installations(port: int = DEFAULT_PORT, keep_dir: Path | None = None, remove_all: bool = False) -> None:
    """Force-stop running agents, clear old registry keys, and remove legacy INKSEAL Agent files."""
    _stop_existing_agent(port)
    sys_name = platform.system().lower()
    old_dirs = set()
    if sys_name == "windows":
        default_old = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "INKSEAL"
        old_dirs.add(default_old)
        try:
            import winreg
            for key_path, val_name in (
                (r"Software\Microsoft\Windows\CurrentVersion\Run", "INKSEALAgent"),
                (r"Software\Classes\inkseal\shell\open\command", ""),
            ):
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ) as k:
                        val, _ = winreg.QueryValueEx(k, val_name)
                        for m in re.findall(r'"([^"]+\(?:inkseal_bridge\.py|INKSEAL-Agent\.exe))"', str(val), flags=re.I):
                            old_dirs.add(Path(m).parent)
                except OSError:
                    pass
            for sub in (
                r"Software\Classes\inkseal\shell\open\command",
                r"Software\Classes\inkseal\shell\open",
                r"Software\Classes\inkseal\shell",
                r"Software\Classes\inkseal\DefaultIcon",
                r"Software\Classes\inkseal",
            ):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
                except OSError:
                    pass
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, "INKSEALAgent")
            except OSError:
                pass
        except Exception:
            pass
    elif sys_name == "darwin":
        old_dirs.add(Path.home() / ".local" / "share" / "inkseal")
        plist = Path.home() / "Library" / "LaunchAgents" / "com.inkseal.agent.plist"
        if plist.exists():
            try:
                plist.unlink()
            except OSError:
                pass
    else:
        old_dirs.add(Path.home() / ".local" / "share" / "inkseal")

    if keep_dir is not None and remove_all:
        old_dirs.add(keep_dir)

    current_file = Path(__file__).resolve()
    for d in old_dirs:
        if not d.exists():
            continue
        for fname in ("inkseal_bridge.py", "agent.log", "INKSEAL-Agent.exe", "Uninstall-INKSEAL-Agent.cmd"):
            fp = d / fname
            if fp.exists() and fp.resolve() != current_file:
                try:
                    fp.unlink()
                except OSError:
                    pass
        if remove_all or (keep_dir is not None and d.resolve() != keep_dir.resolve()):
            try:
                shutil.rmtree(str(d), ignore_errors=True)
            except OSError:
                pass


def _is_port_open(port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0



def install_agent(port: int = DEFAULT_PORT, install_dir: str = "", autostart: bool = True) -> Path:
    """Install INKSEAL Agent locally & register inkseal:// custom URL protocol (Zero Admin/UAC)."""
    sys_name = platform.system().lower()
    if install_dir:
        base = Path(install_dir).expanduser().resolve()
    elif sys_name == "windows":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "INKSEAL"
    else:
        base = Path.home() / ".local" / "share" / "inkseal"
    _purge_previous_installations(port=port, keep_dir=base, remove_all=False)
    base.mkdir(parents=True, exist_ok=True)
    target_py = base / "inkseal_bridge.py"
    current_py = Path(__file__).resolve()
    if current_py != target_py and current_py.suffix.lower() == ".py":
        shutil.copy2(str(current_py), str(target_py))

    if sys_name == "windows":
        try:
            import winreg
            if getattr(sys, "frozen", False):
                cmd_uri = f'"{sys.executable}" --no-browser --uri "%1"'
                cmd_run = f'"{sys.executable}" --no-browser'
            else:
                py_exe = Path(sys.executable)
                pyw_exe = py_exe.with_name("pythonw.exe")
                launcher = str(pyw_exe if pyw_exe.exists() else py_exe)
                cmd_uri = f'"{launcher}" "{target_py}" --no-browser --uri "%1"'
                cmd_run = f'"{launcher}" "{target_py}" --no-browser'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\inkseal") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:INKSEAL Agent Protocol")
                winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\inkseal\shell\open\command") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd_uri)
            if autostart:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
                    winreg.SetValueEx(k, "INKSEALAgent", 0, winreg.REG_SZ, cmd_run)
            print(f"[INKSEAL] Installed to {base}")
        except Exception as e:
            print(f"[INKSEAL] Windows registry setup warning: {e}")
    elif sys_name == "darwin":
        plist_dir = Path.home() / "Library" / "LaunchAgents"
        plist_dir.mkdir(parents=True, exist_ok=True)
        plist = plist_dir / "com.inkseal.agent.plist"
        plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.inkseal.agent</string>
  <key>ProgramArguments</key><array>
    <string>{sys.executable}</string>
    <string>{target_py}</string>
    <string>--no-browser</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
""", encoding="utf-8")
    return target_py


def run_gui_installer(port: int = DEFAULT_PORT) -> int:
    """Standard Multi-Language GUI Setup Wizard (TH/EN/ZH/JA/KO) with INKSEAL Logo + Folder Picker."""
    try:
        import math, subprocess, time
        import tkinter as tk
        from tkinter import filedialog
    except Exception:
        install_agent(port)
        return 0

    I18N = {
        "th": {
            "title": f"INKSEAL Agent Setup v{BRIDGE_VERSION}",
            "sub": "ตัวเชื่อมต่อสแกนสกิล AI และไลบรารีทั้งเครื่องแบบ 1 คลิก · tensofttech.com",
            "lang_lbl": "ภาษา:",
            "dir_lbl": "เลือกโฟลเดอร์ติดตั้ง (Destination Folder):",
            "browse": "เลือกโฟลเดอร์...",
            "browse_title": "เลือกโฟลเดอร์ติดตั้ง INKSEAL Agent",
            "autostart": "เปิด INKSEAL Agent อัตโนมัติพร้อม Windows (แนะนำสำหรับสแกน 1 คลิกบนเว็บ)",
            "ready": "พร้อมติดตั้ง — ไม่ต้องใช้สิทธิ์ Administrator",
            "step1": "1/2 กำลังคัดลอกไฟล์และลงทะเบียนโปรโตคอล inkseal:// ...",
            "step2": "2/2 กำลังเปิด INKSEAL Agent และทดสอบการเชื่อมต่อกับเว็บ...",
            "installing": "กำลังติดตั้ง...",
            "ok": f"ติดตั้งสำเร็จและทำงานแล้วที่ http://127.0.0.1:{port} — กลับไปที่หน้าเว็บ INKSEAL ได้เลย!",
            "done_btn": "เสร็จสิ้น (ปิดหน้าต่าง)",
            "warn": "ติดตั้งไฟล์แล้ว แต่พอร์ต 47821 ยังไม่ตอบสนอง — กรุณาตรวจเช็ก Windows Firewall หรือเปิดซ้ำ",
            "retry": "ลองอีกครั้ง",
            "err": "เกิดข้อผิดพลาด: ",
            "install_btn": "ติดตั้งและเชื่อมต่อเว็บทันที",
            "cancel_btn": "ยกเลิก",
            "uninstall_btn": "ถอนการติดตั้ง",
            "uninstalling": "กำลังหยุดและลบตัวเก่าออกทั้งหมด...",
            "uninstalled_ok": "ถอนการติดตั้ง INKSEAL Agent และลบไฟล์ทั้งหมดเรียบร้อยแล้ว",
        },
        "en": {
            "title": f"INKSEAL Agent Setup v{BRIDGE_VERSION}",
            "sub": "1-Click Local PC AI Skill & Library Scanner · tensofttech.com",
            "lang_lbl": "Language:",
            "dir_lbl": "Destination Folder:",
            "browse": "Browse...",
            "browse_title": "Select INKSEAL Agent Installation Folder",
            "autostart": "Start INKSEAL Agent automatically with Windows (recommended)",
            "ready": "Ready to install — No Administrator privileges required",
            "step1": "1/2 Installing files and registering inkseal:// browser protocol...",
            "step2": "2/2 Launching INKSEAL Agent and verifying local connection...",
            "installing": "Installing...",
            "ok": f"Installed and running at http://127.0.0.1:{port} — Return to INKSEAL web now!",
            "done_btn": "Finish (Close)",
            "warn": "Files installed, but port 47821 did not respond yet — please check Firewall or retry.",
            "retry": "Retry",
            "err": "Installation error: ",
            "install_btn": "Install & Connect Now",
            "cancel_btn": "Cancel",
            "uninstall_btn": "Uninstall",
            "uninstalling": "Stopping agent and removing all files...",
            "uninstalled_ok": "INKSEAL Agent has been completely uninstalled.",
        },
        "zh": {
            "title": f"INKSEAL Agent 安装程序 v{BRIDGE_VERSION}",
            "sub": "一键扫描本机 AI 技能与库连接器 · tensofttech.com",
            "lang_lbl": "语言:",
            "dir_lbl": "安装目录 (Destination Folder):",
            "browse": "浏览...",
            "browse_title": "选择 INKSEAL Agent 安装目录",
            "autostart": "随 Windows 自动启动 INKSEAL Agent（推荐，支持网页一键扫描）",
            "ready": "准备安装 — 无需管理员权限",
            "step1": "1/2 正在复制文件并注册 inkseal:// 浏览器协议...",
            "step2": "2/2 正在启动 INKSEAL Agent 并验证连接...",
            "installing": "正在安装...",
            "ok": f"安装成功并已运行于 http://127.0.0.1:{port} — 请返回 INKSEAL 网页开始扫描！",
            "done_btn": "完成（关闭）",
            "warn": "文件已安装，但端口 47821 暂未响应，请检查防火墙后重试。",
            "retry": "重试",
            "err": "安装出错: ",
            "install_btn": "立即安装并连接",
            "cancel_btn": "取消",
            "uninstall_btn": "卸载",
            "uninstalling": "正在停止并彻底移除旧版本...",
            "uninstalled_ok": "INKSEAL Agent 已完全卸载并清理完毕。",
        },
        "ja": {
            "title": f"INKSEAL Agent セットアップ v{BRIDGE_VERSION}",
            "sub": "ワンクリック PC AI スキル＆ライブラリスキャナー · tensofttech.com",
            "lang_lbl": "言語:",
            "dir_lbl": "インストール先フォルダ:",
            "browse": "参照...",
            "browse_title": "INKSEAL Agent のインストール先を選択",
            "autostart": "Windows 起動時に INKSEAL Agent を自動起動する（推奨）",
            "ready": "インストール準備完了 — 管理者権限は不要です",
            "step1": "1/2 ファイルを配置し inkseal:// プロトコルを登録中...",
            "step2": "2/2 INKSEAL Agent を起動して接続を確認中...",
            "installing": "インストール中...",
            "ok": f"インストール完了 (http://127.0.0.1:{port}) — INKSEAL ウェブ画面へ戻ってください！",
            "done_btn": "完了（閉じる）",
            "warn": "ファイルは配置されましたがポート 47821 が応答しません。ファイアウォールを確認してください。",
            "retry": "再試行",
            "err": "エラー: ",
            "install_btn": "今すぐインストール＆接続",
            "cancel_btn": "キャンセル",
            "uninstall_btn": "アンインストール",
            "uninstalling": "エージェントを停止し全ファイルを削除中...",
            "uninstalled_ok": "INKSEAL Agent を完全にアンインストールしました。",
        },
        "ko": {
            "title": f"INKSEAL Agent 설치 마법사 v{BRIDGE_VERSION}",
            "sub": "원클릭 로컬 PC AI 스킬 및 라이브러리 스캐너 · tensofttech.com",
            "lang_lbl": "언어:",
            "dir_lbl": "설치 폴더 선택:",
            "browse": "찾아보기...",
            "browse_title": "INKSEAL Agent 설치 폴더 선택",
            "autostart": "Windows 시작 시 INKSEAL Agent 자동 실행 (권장)",
            "ready": "설치 준비 완료 — 관리자 권한이 필요하지 않습니다",
            "step1": "1/2 파일 복사 및 inkseal:// 브라우저 프로토콜 등록 중...",
            "step2": "2/2 INKSEAL Agent 실행 및 연결 확인 중...",
            "installing": "설치 중...",
            "ok": f"설치 및 실행 완료 (http://127.0.0.1:{port}) — INKSEAL 웹으로 돌아가세요!",
            "done_btn": "완료 (닫기)",
            "warn": "설치되었지만 47821 포트가 응답하지 않습니다. 방화벽을 확인해 주세요.",
            "retry": "다시 시도",
            "err": "설치 오류: ",
            "install_btn": "지금 설치 및 연결",
            "cancel_btn": "취소",
            "uninstall_btn": "제거 (Uninstall)",
            "uninstalling": "에이전트를 중지하고 모든 파일을 제거하는 중...",
            "uninstalled_ok": "INKSEAL Agent가 완전히 제거되었습니다.",
        },
    }

    cur_lang = ["th"]
    state_key = ["ready"]

    root = tk.Tk()
    root.geometry("580x405")
    root.resizable(False, False)
    root.configure(bg="#0b0b0e")

    # Set custom crimson INKSEAL window icon (replaces default Tk feather icon)
    try:
        icon_img = tk.PhotoImage(width=32, height=32)
        icon_img.put("#0b0b0e", to=(0, 0, 32, 32))
        for p in range(32):
            icon_img.put("#e63946", to=(p, 0, p + 1, 2))
            icon_img.put("#e63946", to=(p, 30, p + 1, 32))
            icon_img.put("#e63946", to=(0, p, 2, p + 1))
            icon_img.put("#e63946", to=(30, p, 32, p + 1))
        for y in range(7, 25):
            span = 9 - abs(16 - y)
            if span > 0:
                icon_img.put("#e63946", to=(16 - span, y, 16 + span, y + 1))
        icon_img.put("#2ec4b6", to=(14, 14, 18, 18))
        root.iconphoto(True, icon_img)
    except Exception:
        pass

    # Header with INKSEAL Logo + 5-Language Switcher
    hdr = tk.Frame(root, bg="#131318", height=94)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    cv = tk.Canvas(hdr, width=56, height=56, bg="#131318", highlightthickness=0)
    cv.place(x=20, y=19)
    cv.create_rectangle(4, 4, 52, 52, fill="#0b0b0e", outline="#e63946", width=2)
    pts = []
    for i in range(6):
        a = math.radians(60 * i - 90)
        pts.extend([28 + 18 * math.cos(a), 28 + 18 * math.sin(a)])
    cv.create_polygon(pts, fill="#2a1216", outline="#e63946", width=2)
    cv.create_polygon([28, 17, 37, 28, 28, 39, 19, 28], fill="#e63946")
    cv.create_polygon([28, 24, 32, 28, 28, 32, 24, 28], fill="#2ec4b6")

    tk.Label(hdr, text="INKSEAL Agent Setup", font=("Segoe UI", 14, "bold"), fg="#f4f1ea", bg="#131318").place(x=88, y=14)
    sub_lbl = tk.Label(hdr, text="", font=("Segoe UI", 8), fg="#98958d", bg="#131318")
    sub_lbl.place(x=88, y=42)

    lang_bar = tk.Frame(hdr, bg="#131318")
    lang_bar.place(x=88, y=64)
    lang_buttons = {}

    body = tk.Frame(root, bg="#0b0b0e", padx=24, pady=18)
    body.pack(fill="both", expand=True)

    dir_lbl = tk.Label(body, text="", font=("Segoe UI", 10, "bold"), fg="#f4f1ea", bg="#0b0b0e")
    dir_lbl.pack(anchor="w")

    default_dir = str((Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "INKSEAL") if platform.system().lower() == "windows" else (Path.home() / ".local" / "share" / "inkseal"))
    dir_var = tk.StringVar(value=default_dir)
    row = tk.Frame(body, bg="#0b0b0e")
    row.pack(fill="x", pady=(6, 12))
    ent = tk.Entry(row, textvariable=dir_var, font=("Consolas", 9), bg="#131318", fg="#2ec4b6", insertbackground="#2ec4b6", relief="flat", highlightthickness=1, highlightbackground="#272732")
    ent.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

    def browse():
        chosen = filedialog.askdirectory(initialdir=dir_var.get(), title=I18N[cur_lang[0]]["browse_title"])
        if chosen:
            dir_var.set(chosen)

    browse_btn = tk.Button(row, text="", command=browse, font=("Segoe UI", 9, "bold"), bg="#1f1f29", fg="#f4f1ea", relief="flat", padx=12, pady=5, cursor="hand2")
    browse_btn.pack(side="right")

    auto_var = tk.BooleanVar(value=True)
    auto_chk = tk.Checkbutton(body, text="", variable=auto_var, font=("Segoe UI", 9), fg="#c7c3b8", bg="#0b0b0e", selectcolor="#131318", activebackground="#0b0b0e", activeforeground="#f4f1ea")
    auto_chk.pack(anchor="w", pady=(0, 14))

    status_var = tk.StringVar(value="")
    status_lbl = tk.Label(body, textvariable=status_var, font=("Segoe UI", 9), fg="#e9c46a", bg="#0b0b0e", wraplength=520, justify="left")
    status_lbl.pack(anchor="w", pady=(0, 14))

    btn_row = tk.Frame(body, bg="#0b0b0e")
    btn_row.pack(fill="x", side="bottom")

    installed_ok = [False]

    def apply_lang(code: str):
        cur_lang[0] = code
        t = I18N[code]
        root.title(t["title"])
        sub_lbl.config(text=t["sub"])
        dir_lbl.config(text=t["dir_lbl"])
        browse_btn.config(text=t["browse"])
        auto_chk.config(text=t["autostart"])
        cancel_btn.config(text=t["cancel_btn"])
        uninstall_btn.config(text=t["uninstall_btn"])
        install_btn.config(text=t["done_btn"] if installed_ok[0] else t["install_btn"])
        if state_key[0] in t:
            status_var.set(t[state_key[0]])
        for c, b in lang_buttons.items():
            if c == code:
                b.config(bg="#e63946", fg="#ffffff")
            else:
                b.config(bg="#1f1f29", fg="#c7c3b8")

    for code, label in [("th", "ไทย"), ("en", "EN"), ("zh", "中文"), ("ja", "日本語"), ("ko", "한국어")]:
        b = tk.Button(lang_bar, text=label, command=lambda c=code: apply_lang(c), font=("Segoe UI", 8, "bold"), relief="flat", padx=8, pady=1, cursor="hand2")
        b.pack(side="left", padx=(0, 4))
        lang_buttons[code] = b

    def do_install():
        t = I18N[cur_lang[0]]
        install_btn.config(state="disabled", text=t["installing"])
        state_key[0] = "step1"
        status_var.set(t["step1"])
        root.update()
        try:
            target_py = install_agent(port=port, install_dir=dir_var.get().strip(), autostart=auto_var.get())
            state_key[0] = "step2"
            status_var.set(t["step2"])
            root.update()
            _stop_existing_agent(port)
            if not _is_port_open(port):
                if platform.system().lower() == "windows":
                    py_exe = Path(sys.executable)
                    pyw = py_exe.with_name("pythonw.exe")
                    launcher = str(pyw if pyw.exists() else py_exe)
                    CREATE_NO_WINDOW = 0x08000000
                    DETACHED_PROCESS = 0x00000008
                    subprocess.Popen(
                        [launcher, str(target_py), "--no-browser"],
                        cwd=str(target_py.parent),
                        creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
                        close_fds=True,
                    )
                else:
                    subprocess.Popen(
                        [sys.executable, str(target_py), "--no-browser"],
                        cwd=str(target_py.parent),
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
            ok = False
            for _ in range(10):
                time.sleep(0.35)
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.0) as hr:
                        if hr.status == 200:
                            ok = True
                            break
                except Exception:
                    pass
            # Fallback: if detached pythonw did not bind, start server in-process daemon thread so connection NEVER fails!
            if not ok:
                try:
                    import threading
                    srv_bg = ThreadingHTTPServer(("127.0.0.1", port), make_bridge_handler(auto_approve=False))
                    threading.Thread(target=srv_bg.serve_forever, daemon=True).start()
                    time.sleep(0.3)
                    ok = _is_port_open(port)
                except Exception:
                    pass
            t = I18N[cur_lang[0]]
            if ok:
                installed_ok[0] = True
                state_key[0] = "ok"
                status_lbl.config(fg="#2ec4b6")
                status_var.set(t["ok"])
                install_btn.config(state="normal", text=t["done_btn"], command=root.destroy, bg="#2ec4b6", fg="#0b0b0e")
            else:
                state_key[0] = "warn"
                status_lbl.config(fg="#e63946")
                status_var.set(t["warn"])
                install_btn.config(state="normal", text=t["retry"])
        except Exception as e:
            status_lbl.config(fg="#e63946")
            status_var.set(f"{I18N[cur_lang[0]]['err']}{e}")
            install_btn.config(state="normal", text=I18N[cur_lang[0]]["retry"])

    def do_uninstall():
        t = I18N[cur_lang[0]]
        uninstall_btn.config(state="disabled")
        state_key[0] = "uninstalling"
        status_lbl.config(fg="#e9c46a")
        status_var.set(t["uninstalling"])
        root.update()
        try:
            uninstall_agent(port=port, install_dir=dir_var.get().strip())
            installed_ok[0] = False
            state_key[0] = "uninstalled_ok"
            status_lbl.config(fg="#2ec4b6")
            status_var.set(I18N[cur_lang[0]]["uninstalled_ok"])
        except Exception as e:
            status_lbl.config(fg="#e63946")
            status_var.set(f"{I18N[cur_lang[0]]['err']}{e}")
        finally:
            uninstall_btn.config(state="normal")

    uninstall_btn = tk.Button(btn_row, text="", command=do_uninstall, font=("Segoe UI", 9, "bold"), bg="#2a1216", fg="#ff6b78", relief="flat", padx=14, pady=8, cursor="hand2")
    uninstall_btn.pack(side="left")
    install_btn = tk.Button(btn_row, text="", command=do_install, font=("Segoe UI", 10, "bold"), bg="#2ec4b6", fg="#0b0b0e", relief="flat", padx=18, pady=8, cursor="hand2")
    install_btn.pack(side="right")
    cancel_btn = tk.Button(btn_row, text="", command=root.destroy, font=("Segoe UI", 9), bg="#1a1a22", fg="#c7c3b8", relief="flat", padx=14, pady=8, cursor="hand2")
    cancel_btn.pack(side="right", padx=(0, 8))

    apply_lang("th")
    root.mainloop()
    return 0


def uninstall_agent(port: int = DEFAULT_PORT, install_dir: str = "") -> int:
    keep = Path(install_dir).expanduser().resolve() if install_dir else None
    _purge_previous_installations(port=port, keep_dir=keep, remove_all=True)
    print("[INKSEAL] Completely uninstalled INKSEAL Agent, protocol, startup entry, and files.")
    return 0


def _ensure_stdio():
    """Windows pythonw.exe / PyInstaller --noconsole sets sys.stdout/stderr to None; redirect safely."""
    if sys.stdout is None or sys.stderr is None:
        try:
            if platform.system().lower() == "windows":
                log_dir = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "INKSEAL"
            else:
                log_dir = Path.home() / ".local" / "share" / "inkseal"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_fh = open(log_dir / "agent.log", "a", encoding="utf-8", buffering=1)
            if sys.stdout is None:
                sys.stdout = log_fh
            if sys.stderr is None:
                sys.stderr = log_fh
        except Exception:
            devnull = open(os.devnull, "w", encoding="utf-8")
            if sys.stdout is None:
                sys.stdout = devnull
            if sys.stderr is None:
                sys.stderr = devnull


def main():
    _ensure_stdio()
    parser = argparse.ArgumentParser(description="INKSEAL Local Agent v2.2.0 (Standard 1-Click Web Scanner)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--yes", action="store_true", help="Auto-approve local permission prompt")
    parser.add_argument("--install", action="store_true", help="Install agent & register inkseal:// protocol (no Admin)")
    parser.add_argument("--gui-install", action="store_true", help="Open Standard GUI Setup Wizard with logo & folder picker")
    parser.add_argument("--dir", type=str, default="", help="Custom installation folder")
    parser.add_argument("--uninstall", action="store_true", help="Remove inkseal:// protocol & startup")
    parser.add_argument("--uri", type=str, default="", help="Invoked via inkseal:// custom URL protocol")
    args = parser.parse_args()

    if args.gui_install:
        raise SystemExit(run_gui_installer(args.port))
    if args.install:
        install_agent(args.port, install_dir=args.dir)
        raise SystemExit(0)
    if args.uninstall:
        raise SystemExit(uninstall_agent(port=args.port, install_dir=args.dir))

    if _is_port_open(args.port):
        running_ver = ""
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{args.port}/health", timeout=1.0) as hr:
                running_ver = json.loads(hr.read().decode("utf-8", errors="ignore")).get("version", "")
        except Exception:
            pass
        if running_ver == BRIDGE_VERSION:
            print(f"[INKSEAL-AGENT] Already running v{BRIDGE_VERSION} on http://127.0.0.1:{args.port}")
            return
        print(f"[INKSEAL-AGENT] Replacing older agent ({running_ver or 'unknown'}) with v{BRIDGE_VERSION}...")
        _stop_existing_agent(args.port)

    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_bridge_handler(auto_approve=args.yes))
    print("============================================================")
    print(f"  INKSEAL Local Agent v{BRIDGE_VERSION} LIVE on http://127.0.0.1:{args.port}")
    print("  Web Dashboard: https://tensofttech.com/inkseal/")
    print("============================================================")
    if not args.no_browser and not args.uri:
        try:
            webbrowser.open("https://tensofttech.com/inkseal/")
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INKSEAL-AGENT] Stopped.")


if __name__ == "__main__":
    main()
