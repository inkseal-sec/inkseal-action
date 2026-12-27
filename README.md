# INKSEAL Local Bridge & GitHub Action

Official open-source client for **[INKSEAL Security](https://tensofttech.com/inkseal/)** (MIT License).

## 1. Local PC Bridge (Connect Your PC Skills to Web Dashboard)
Automatically discovers all AI agent skill repos (`SKILL.md`, `mcp.json`, `.claude/skills`, `.cursor/skills`, `.windsurf/skills`) across your machine so you can scan, quarantine, delete, and install verified skills directly from **https://tensofttech.com/inkseal/**.

### Quick Start (1 Command — Zero Dependencies)
- **Windows (PowerShell)**:
  ```powershell
  irm https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/run.ps1 | iex
  ```
- **macOS / Linux**:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/run.sh | bash
  ```
- Or download this repo and double-click `start-inkseal-bridge.bat` (Windows) / `./start-inkseal-bridge.sh` (macOS/Linux).

## 2. Security Guarantees
- Listens strictly on `127.0.0.1:47821` (never exposed to the internet).
- Strict CORS allowlist: accepts requests **only** from `https://tensofttech.com`.
- Open-source client: inspects only AI agent skill files; proprietary scanning engine runs securely on INKSEAL Cloud.

## 3. GitHub Action (Optional CI Gate)
Still includes `action.yml` for GitHub Actions workflows if you prefer CI-based scanning alongside the Zero-Config GitHub App.
