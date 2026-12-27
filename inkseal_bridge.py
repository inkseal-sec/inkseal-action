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
import json
import os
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

BRIDGE_VERSION = "2.2.0"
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


def _detect_agent_tag(p: Path) -> str:
    low = str(p).lower()
    for tag, key in [
        ("Claude", ".claude"), ("Claude", "claude_desktop"), ("Cursor", ".cursor"),
        ("Windsurf", ".windsurf"), ("Cline", ".cline"), ("Roo", ".roo"),
        ("Continue", ".continue"), ("Gemini", ".gemini"), ("Codex", ".codex"),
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
        home / ".claude", home / ".cursor", home / ".windsurf",
        home / ".cline", home / ".roo", home / ".continue",
        home / ".gemini", home / ".codex", home / ".openclaw",
        home / ".agent", home / ".agents", home / "skills",
        home / "AppData" / "Roaming" / "Claude",
        home / "AppData" / "Roaming" / "Cursor" / "User",
        home / "Library" / "Application Support" / "Claude",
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

    for root in _candidate_roots(scope):
        root_depth = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            cur = Path(dirpath)
            depth = len(cur.parts) - root_depth
            # Inside an AI agent/skill folder, scan ALL files including bundled libs; outside, skip heavy node_modules/venv
            in_agent = _is_inside_agent_dir(cur)
            dirnames[:] = [
                d for d in dirnames
                if d not in SKIP_DIRS
                and (in_agent or d not in {"node_modules", ".venv", "venv", "dist", "build", ".next"})
                and not (d.startswith(".") and d.lower() not in AGENT_DIR_MARKERS)
            ]
            if depth >= max_depth:
                dirnames[:] = []

            for fname in filenames:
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
                    if st.st_size > 350_000:
                        continue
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
            return origin if origin in ALLOWED_ORIGINS else ""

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

            if parsed.path == "/discover":
                if not self._cors_origin():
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

            if parsed.path == "/quarantine":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_allowed_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                qdir = Path.home() / ".inkseal-quarantine"
                qdir.mkdir(parents=True, exist_ok=True)
                dest = qdir / f"{target.parent.name}__{target.name}.quarantined"
                shutil.move(str(target), str(dest))
                self._send_json(200, {"quarantined": True, "original": str(target), "destination": str(dest)})
                return

            if parsed.path == "/delete":
                target = Path(str(body.get("path") or "")).resolve()
                if not target.exists() or not target.is_file() or not _is_allowed_skill_file(target):
                    self._send_json(404, {"error": "Skill file not found or not allowed"})
                    return
                target.unlink()
                self._send_json(200, {"deleted": True, "path": str(target)})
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
    """Standard GUI Setup Wizard with INKSEAL Logo + Install Folder Picker."""
    try:
        import math, subprocess, threading, time
        import tkinter as tk
        from tkinter import filedialog, messagebox
    except Exception:
        install_agent(port)
        return 0

    root = tk.Tk()
    root.title(f"INKSEAL Agent Setup v{BRIDGE_VERSION}")
    root.geometry("540x380")
    root.resizable(False, False)
    root.configure(bg="#0b0b0e")

    # Header with drawn INKSEAL Crimson Hexagon Logo
    hdr = tk.Frame(root, bg="#131318", height=84)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    cv = tk.Canvas(hdr, width=56, height=56, bg="#131318", highlightthickness=0)
    cv.place(x=20, y=14)
    cv.create_rectangle(4, 4, 52, 52, fill="#0b0b0e", outline="#e63946", width=2)
    pts = []
    for i in range(6):
        a = math.radians(60 * i - 90)
        pts.extend([28 + 18 * math.cos(a), 28 + 18 * math.sin(a)])
    cv.create_polygon(pts, fill="#2a1216", outline="#e63946", width=2)
    cv.create_polygon([28, 17, 37, 28, 28, 39, 19, 28], fill="#e63946")
    cv.create_polygon([28, 24, 32, 28, 28, 32, 24, 28], fill="#2ec4b6")

    tk.Label(hdr, text="INKSEAL Agent Setup", font=("Segoe UI", 14, "bold"), fg="#f4f1ea", bg="#131318").place(x=88, y=16)
    tk.Label(hdr, text="1-Click Local PC AI Skill & Library Scanner · tensofttech.com", font=("Segoe UI", 9), fg="#98958d", bg="#131318").place(x=88, y=45)

    body = tk.Frame(root, bg="#0b0b0e", padx=24, pady=18)
    body.pack(fill="both", expand=True)

    tk.Label(body, text="เลือกโฟลเดอร์ติดตั้ง (Destination Folder):", font=("Segoe UI", 10, "bold"), fg="#f4f1ea", bg="#0b0b0e").pack(anchor="w")

    default_dir = str((Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "INKSEAL") if platform.system().lower() == "windows" else (Path.home() / ".local" / "share" / "inkseal"))
    dir_var = tk.StringVar(value=default_dir)
    row = tk.Frame(body, bg="#0b0b0e")
    row.pack(fill="x", pady=(6, 12))
    ent = tk.Entry(row, textvariable=dir_var, font=("Consolas", 9), bg="#131318", fg="#2ec4b6", insertbackground="#2ec4b6", relief="flat", highlightthickness=1, highlightbackground="#272732")
    ent.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

    def browse():
        chosen = filedialog.askdirectory(initialdir=dir_var.get(), title="เลือกโฟลเดอร์ติดตั้ง INKSEAL Agent")
        if chosen:
            dir_var.set(chosen)

    tk.Button(row, text="Browse...", command=browse, font=("Segoe UI", 9, "bold"), bg="#1f1f29", fg="#f4f1ea", relief="flat", padx=12, pady=5, cursor="hand2").pack(side="right")

    auto_var = tk.BooleanVar(value=True)
    tk.Checkbutton(body, text="เปิด INKSEAL Agent อัตโนมัติพร้อม Windows (แนะนำสำหรับสแกน 1 คลิกบนเว็บ)", variable=auto_var, font=("Segoe UI", 9), fg="#c7c3b8", bg="#0b0b0e", selectcolor="#131318", activebackground="#0b0b0e", activeforeground="#f4f1ea").pack(anchor="w", pady=(0, 14))

    status_var = tk.StringVar(value="พร้อมติดตั้ง — ไม่ต้องใช้สิทธิ์ Administrator")
    status_lbl = tk.Label(body, textvariable=status_var, font=("Segoe UI", 9), fg="#e9c46a", bg="#0b0b0e", wraplength=480, justify="left")
    status_lbl.pack(anchor="w", pady=(0, 14))

    btn_row = tk.Frame(body, bg="#0b0b0e")
    btn_row.pack(fill="x", side="bottom")

    def do_install():
        install_btn.config(state="disabled", text="กำลังติดตั้ง...")
        status_var.set("1/2 กำลังคัดลอกไฟล์และลงทะเบียนโปรโตคอล inkseal:// ...")
        root.update()
        try:
            target_py = install_agent(port=port, install_dir=dir_var.get().strip(), autostart=auto_var.get())
            status_var.set("2/2 กำลังเปิด INKSEAL Agent และทดสอบการเชื่อมต่อกับเว็บ...")
            root.update()
            if not _is_port_open(port):
                if platform.system().lower() == "windows":
                    py_exe = Path(sys.executable)
                    pyw = py_exe.with_name("pythonw.exe")
                    launcher = str(pyw if pyw.exists() else py_exe)
                    CREATE_NO_WINDOW = 0x08000000
                    DETACHED_PROCESS = 0x00000008
                    subprocess.Popen([launcher, str(target_py), "--no-browser"], creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS, close_fds=True)
                else:
                    subprocess.Popen([sys.executable, str(target_py), "--no-browser"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            ok = False
            for _ in range(10):
                time.sleep(0.4)
                if _is_port_open(port):
                    ok = True
                    break
            if ok:
                status_lbl.config(fg="#2ec4b6")
                status_var.set(f"ติดตั้งสำเร็จและทำงานแล้วที่ http://127.0.0.1:{port} — กลับไปที่หน้าเว็บ INKSEAL ได้เลย!")
                install_btn.config(state="normal", text="เสร็จสิ้น (ปิดหน้าต่าง)", command=root.destroy, bg="#2ec4b6", fg="#0b0b0e")
            else:
                status_lbl.config(fg="#e63946")
                status_var.set("ติดตั้งไฟล์แล้ว แต่พอร์ต 47821 ยังไม่ตอบสนอง — กรุณาตรวจเช็ก Windows Firewall หรือเปิดซ้ำ")
                install_btn.config(state="normal", text="ลองอีกครั้ง")
        except Exception as e:
            status_lbl.config(fg="#e63946")
            status_var.set(f"เกิดข้อผิดพลาด: {e}")
            install_btn.config(state="normal", text="ติดตั้งอีกครั้ง")

    install_btn = tk.Button(btn_row, text="ติดตั้งและเชื่อมต่อเว็บทันที", command=do_install, font=("Segoe UI", 10, "bold"), bg="#2ec4b6", fg="#0b0b0e", relief="flat", padx=18, pady=8, cursor="hand2")
    install_btn.pack(side="right")
    tk.Button(btn_row, text="ยกเลิก", command=root.destroy, font=("Segoe UI", 9), bg="#1a1a22", fg="#c7c3b8", relief="flat", padx=14, pady=8, cursor="hand2").pack(side="right", padx=(0, 8))

    root.mainloop()
    return 0


def uninstall_agent() -> int:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        try:
            import winreg
            for sub in (r"Software\Classes\inkseal\shell\open\command", r"Software\Classes\inkseal\shell\open", r"Software\Classes\inkseal\shell", r"Software\Classes\inkseal"):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
                except OSError:
                    pass
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, "INKSEALAgent")
            except OSError:
                pass
            print("[INKSEAL] Uninstalled inkseal:// protocol & startup entry.")
        except Exception as e:
            print(f"[INKSEAL] Uninstall warning: {e}")
    elif sys_name == "darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.inkseal.agent.plist"
        if plist.exists():
            plist.unlink()
        print("[INKSEAL] Removed macOS LaunchAgent.")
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
        raise SystemExit(uninstall_agent())

    if _is_port_open(args.port):
        print(f"[INKSEAL-AGENT] Already running on http://127.0.0.1:{args.port}")
        return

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
