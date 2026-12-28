&lt;div align=&quot;center&quot;&gt;

# INKSEAL — Instruction Supply Chain Defense for AI Agents

**Seal every `SKILL.md`, prompt, and MCP tool before your AI Agent reads or executes it.**

[](https://tensofttech.com/inkseal/)
[Latest Release](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Finkseal-sec%2Finkseal-action%2Freleases)
[License: MIT](https://www.google.com/search?q=LICENSE)
[](https://tensofttech.com/inkseal/)

**Works with Claude Code · Cursor · Windsurf · Codex · Antigravity · GitHub Actions · GitLab CI**

[Live Web App](https://tensofttech.com/inkseal/) · [Quick Start](#-quick-start-local-pc-bridge) · [MCP Setup](#-connect-your-ai-agent-via-mcp) · [GitHub Actions](#-github-actions-ci-gate) · [Pricing](#-plans--pricing)

&lt;br /&gt;

&lt;img src=&quot;docs/screenshots/01-vault-and-scanner.jpg&quot; alt=&quot;INKSEAL Dashboard — Free Skill Vault and Live GitHub Scanner&quot; width=&quot;100%&quot; /&gt;

&lt;/div&gt;

## Why INKSEAL?

Modern AI coding agents automatically load third-party `SKILL.md` instructions, helper scripts, and MCP servers straight into their execution context. A single poisoned instruction or typosquatted skill can silently exfiltrate `.env` secrets, SSH keys, or execute hidden shell commands (`curl | sh`) without triggering traditional SAST tools.

**INKSEAL** defends your AI instruction supply chain across three layers:

- **Pre-Install & Live GitHub Scanning**: Scan any `SKILL.md`, attached script, or live GitHub repository before installing it into `.claude/skills`, `.cursor/skills`, or `.windsurf/skills`.
- **Cryptographic SHA-256 Sealing**: Lock approved skills with HMAC/SHA-256 verification so silent tampering is detected immediately.
- **Least-Privilege Sandbox Policy Generator**: Export hardened `settings.json` policies for Claude Code, Cursor, and Codex in one click.
- **Cross-Repo Compositional Backdoor & Semantic AI Engine (Pro/Team)**: Catch zero-regex prompt injection, red-team evasion, and multi-skill privilege escalation chains.
- **Zero-Config GitHub App & CI/CD Gate**: Auto-scan every Pull Request in 1–3 seconds with optional Auto-Fix PRs and SARIF 2.1.0 export.

## Product Tour

&lt;table&gt;
  &lt;tr&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;strong&gt;Pre-Install SKILL.md &amp; Script Scanner&lt;/strong&gt;&lt;br /&gt;
      &lt;img src=&quot;docs/screenshots/02-preinstall-scanner.jpg&quot; alt=&quot;Pre-Install SKILL.md and Script Scanner&quot; width=&quot;100%&quot; /&gt;
    &lt;/td&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;strong&gt;Least-Privilege Sandbox Policy Generator&lt;/strong&gt;&lt;br /&gt;
      &lt;img src=&quot;docs/screenshots/03-sandbox-policy.jpg&quot; alt=&quot;Least-Privilege Sandbox Policy Generator&quot; width=&quot;100%&quot; /&gt;
    &lt;/td&gt;
  &lt;/tr&gt;
  &lt;tr&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;strong&gt;GitHub Multi-Repo Manager, REST API &amp; MCP&lt;/strong&gt;&lt;br /&gt;
      &lt;img src=&quot;docs/screenshots/04-github-and-mcp.jpg&quot; alt=&quot;GitHub Multi-Repo Manager and MCP Server&quot; width=&quot;100%&quot; /&gt;
    &lt;/td&gt;
    &lt;td width=&quot;50%&quot;&gt;
      &lt;strong&gt;Transparent Pricing &amp; Instant Activation&lt;/strong&gt;&lt;br /&gt;
      &lt;img src=&quot;docs/screenshots/05-pricing-polar.jpg&quot; alt=&quot;INKSEAL Pricing Plans&quot; width=&quot;100%&quot; /&gt;
    &lt;/td&gt;
  &lt;/tr&gt;
&lt;/table&gt;

## Quick Start: Local PC Bridge

Automatically discover AI agent skills across your machine (`.claude/skills`, `.cursor/skills`, `.windsurf/skills`, `mcp.json`) and scan, quarantine, or verify them directly from the [INKSEAL Web Dashboard](https://tensofttech.com/inkseal/).

### Windows (PowerShell — 1 Command)

```powershell
irm https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/run.ps1 | iex
```

### macOS / Linux (1 Command)

```bash
curl -fsSL https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/run.sh | bash
```

Or download the standalone installer from [Releases](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Finkseal-sec%2Finkseal-action%2Freleases) (`INKSEAL-Agent-Setup.cmd` / `start-inkseal-bridge.sh`).

### Local Bridge Security Guarantees

- Binds strictly to `127.0.0.1:47821` (never exposed to LAN or the public internet).
- Strict CORS allowlist accepting requests only from `https://tensofttech.com`.
- Open-source MIT client: inspects only AI agent skill files; proprietary scanning engines run on INKSEAL Cloud.

## Connect Your AI Agent via MCP

Add INKSEAL as an MCP server in Claude Code, Claude Desktop, Cursor, or Codex so your agent can verify skills before installing or running them:

```json
{
  "mcpServers": {
    "inkseal": {
      "url": "https://tensofttech.com/inkseal/mcp",
      "headers": {
        "X-API-Key": "YOUR_INKSEAL_API_KEY"
      }
    }
  }
}
```

## GitHub Actions CI Gate

Add INKSEAL to any repository workflow to block malicious skill instructions on Pull Requests:

```yaml
name: INKSEAL Security Gate
on: [pull_request]

jobs:
  inkseal-scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: inkseal-sec/inkseal-action@v2.6.2
        with:
          api_key: ${{ secrets.INKSEAL_API_KEY }}
          semantic_scan: "true"
          auto_remediate: "quarantine"
```

## Plans & Pricing

| Feature | Free ($0) | Pro 7-Day Pass ($4.99) | Pro ($15/mo) | Company / Team ($49/mo) |
| :--- | :---: | :---: | :---: | :---: |
| Connected Repositories | Up to 2 | Up to 10 | Up to 10 | Unlimited |
| Static Scanner + Typosquatting Vault | Included | Included | Included | Included |
| SHA-256 Lockfile Verification | Included | Included | Included | Included |
| Semantic AI + Red-Team Evasion Engine | — | Included | Included | Included |
| Cross-Repo Compositional Backdoor Engine | — | Included | Included | Included |
| SARIF 2.1.0 Export + Auto-Fix PR + Quarantine | — | Included | Included | Included |
| SSO + RBAC + Audit Logs + Custom Rules | — | — | — | Included (3 seats base, +$12/seat) |

> Annual billing saves **20%** on Pro ($144/yr) and Team ($468/yr). Instant activation via [Polar.sh](https://tensofttech.com/inkseal/).

## Support & Feedback

- **Live App & Support Widget**: [https://tensofttech.com/inkseal/](https://tensofttech.com/inkseal/) (click **Support** in the bottom-right corner)
- **Bug Reports & Feature Requests**: [Open an Issue](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Finkseal-sec%2Finkseal-action%2Fissues)

## License

This client repository (`inkseal-action`, local PC bridge, and CI wrappers) is licensed under the [MIT License](https://www.google.com/search?q=LICENSE). The INKSEAL Cloud scanning engine and threat intelligence rules are proprietary SaaS services operated by Tensofttech.
