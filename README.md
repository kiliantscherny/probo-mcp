<p align="center">
  <img src="docs/assets/logo.svg" width="96" alt="">
</p>

<h1 align="center">probo-mcp</h1>

<p align="center">
  A read-only <a href="https://modelcontextprotocol.io">MCP</a> server for <a href="https://probo.dk">EG ProBo</a> owners' association portals.<br>
  Ask Claude what's new, summarise meeting papers, search the document archive, or browse it all in the chat.
</p>

<p align="center">
  <a href="https://github.com/kiliantscherny/probo-mcp/actions/workflows/ci.yml"><img src="https://github.com/kiliantscherny/probo-mcp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://kiliantscherny.github.io/probo-mcp/"><img src="https://img.shields.io/badge/docs-zensical-c4512b" alt="Docs"></a>
  <img src="https://img.shields.io/badge/python-3.12%20%7C%203.13%20%7C%203.14-blue" alt="Python">
  <img src="https://img.shields.io/badge/MCP-2026--07--28%20%2B%202025--11--25-6e56cf" alt="MCP protocol">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License"></a>
</p>

<p align="center"><img src="docs/assets/browser.png" alt="The interactive ProBo browser" width="820"></p>

**[📖 Documentation](https://kiliantscherny.github.io/probo-mcp/)** ·
[Claude Desktop](https://kiliantscherny.github.io/probo-mcp/get-started/claude-desktop/) ·
[Claude Code](https://kiliantscherny.github.io/probo-mcp/get-started/claude-code/) ·
[How it works](https://kiliantscherny.github.io/probo-mcp/how-it-works/) ·
[MCP 2.0 showcase](https://kiliantscherny.github.io/probo-mcp/mcp-showcase/)

## Features

- **Messages, news, documents and info pages** as tools with structured output, plus `probo://` resources with argument completion.
- **Search the whole document archive** by upload date or name, with progress updates, and read PDFs as text. Scanned PDFs come back as page images that Claude reads itself.
- **An interactive ProBo browser** (an MCP App) right inside Claude Desktop.
- **"What's new" that remembers**: new messages, news and documents are fetched in full and saved to a local archive, so the next time you ask you only get what has changed.
- **A complete local archive**: `fetch_history` (or `probo-mcp --fetch-history`) saves all past news and the whole document archive as Markdown, PDFs and text.
- **Prompts** for "what's new", summarising a document, and preparing for the general meeting.
- **Read-only by construction**: an allowlist of routes is checked before every request, and the only thing ever submitted is the login form.
- **One-time setup, then no settings**: `probo-mcp setup` uses your ProBo item in 1Password, or keeps the password in the system keychain (on macOS every read needs your approval), never in a config file or chat. The login only ever goes to a `*.probo.dk` site.
- **Safe over HTTP too**: it only listens on this computer unless you pass `--allow-remote`, which requires a bearer token.
- **One-click Claude Desktop extension** (`.mcpb`).

## Quick start

First, once, **in your own terminal** (not through an AI agent):

```sh
uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp setup
```

Point it at your ProBo item in 1Password (it finds it for you), or type your site, e-mail and password (the password goes in the system keychain). It checks the login. Then add the server, with no settings:

- **Claude Desktop:** download the `.mcpb` from the [latest release](https://github.com/kiliantscherny/probo-mcp/releases/latest), double-click it, and leave every field empty.
- **Claude Code:**

  ```sh
  claude mcp add probo -s user -- uvx --from git+https://github.com/kiliantscherny/probo-mcp@v0.3.1 probo-mcp
  ```

Then ask: *"What's new in ProBo?"*, or in Danish, *"hvad er nyt i ejerforeningen?"* See [Your password](https://kiliantscherny.github.io/probo-mcp/configuration/#your-password) and [AI agents and your password](https://kiliantscherny.github.io/probo-mcp/security/#ai-agents-and-your-password).

## Development

```sh
uv sync
uv run tox                           # tests on 3.12–3.14, ruff, ty, docs
uv run --group docs zensical serve   # preview the docs
```

To release, bump `version` in `pyproject.toml` and push a matching `v<version>` tag. The release
workflow tests and builds the wheel and the `.mcpb`, and publishes them with `SHA256SUMS`.

See the [development guide](https://kiliantscherny.github.io/probo-mcp/development/).

---

Unofficial; not affiliated with or endorsed by EG A/S. It reads the same pages you see in your browser,
so a ProBo redesign can temporarily break individual tools.
