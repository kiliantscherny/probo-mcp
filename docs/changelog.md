# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/)
and the project uses [semantic versioning](https://semver.org/).

## 0.3.1 (2026-12-03)

- Fix: with the Claude Desktop extension's settings left empty, as the docs say, the server reported
  that it wasn't set up. Claude Desktop passes an empty setting as the text `${user_config.base_url}`
  rather than as nothing. Such placeholders now count as unset, so the settings from `probo-mcp setup`
  are used. An empty password field is no longer mistaken for a plain-text password.

## 0.3.0 (2026-12-03)

- `probo-mcp setup` asks where your login is: **a 1Password item** or **typed in** (password in the
  system keychain). For 1Password, press Enter to find Login items whose website is a `probo.dk` site,
  or give the item's name or ID. Setup reads only the item's metadata and username, never the
  password, and saves references by ID, so renaming the item or vault doesn't break them.
- `probo-mcp forget` never touches a 1Password item.
- Tests can't reach a real 1Password CLI or keychain.

## 0.2.0 (2026-12-03)

- **`probo-mcp setup`**: one command, in your own terminal, saves your ProBo site and e-mail in a
  settings file and the password in the system keychain (or a 1Password `op://` reference), then
  checks the login. MCP clients need no settings afterwards, and every field in the Claude Desktop
  extension's form is optional. `probo-mcp forget` removes it all again. `--set-password` and
  `--forget-password` still work.
- `PROBO_CONFIG` points at another settings file, e.g. one per association.
- The settings file refuses a plain password: only an `op://` reference may be saved in it.
- Docs: a security model for AI agents that run commands as you, with deny rules and the sandbox for
  Claude Code, and pinned releases for the code that receives your password.
- pypdf 7 (text is unchanged on real PDFs apart from a few spaces); its fontTools hint is kept out
  of the log.
- The docs deploy builds and deploys in separate jobs.

## 0.1.0 (2026-11-27)

First release.

- Tools for messages, news, the document archive (including a full-archive search with progress) and
  info pages, with structured output and read-only annotations.
- `whats_new`: fetches everything not yet in a local archive (`PROBO_ARCHIVE_DIR`), saves it as Markdown
  and files, and remembers it, so the next call returns only what is new or changed.
- Dates are parsed from every format ProBo shows (English and Danish months) and returned in Danish
  local time with a UTC offset, as the `date-time` output schemas require.
- E-mail addresses hidden by Cloudflare's obfuscation are shown in message and news text.
- `fetch_history` and `probo-mcp --fetch-history`: save all past news, the whole document archive
  and optionally older messages to the local archive.
- PDF text keeps reading order and table rows (pypdf layout mode, with plain mode for rotated text).
- Scanned PDF pages come back from `read_document` as images (5 per call, `start_page` for more),
  rendered with pypdfium2.
- Security: the password comes from the system keychain by default (`probo-mcp --set-password`; on
  macOS every read needs approval), never appears in reprs or logs, and only goes to `*.probo.dk`
  sites. The login form isn't re-sent on redirects. Downloads are capped (`PROBO_MAX_DOWNLOAD_MB`),
  streamed, and marked as from the internet. Files are written atomically without following symlinks.
  The HTTP transport refuses non-local hosts without `--allow-remote`, which requires a bearer token
  (`PROBO_HTTP_TOKEN`, or a random one per start). CI actions are pinned to
  commits, and releases are built read-only and published with provenance and checksums.
- PDF text extraction, and downloads that ask before saving large files (elicitation).
- `probo://` resource templates with argument completion, plus three prompts.
- Interactive ProBo browser as an MCP App.
- `op://` 1Password references for any setting.
- Claude Desktop extension (`.mcpb`).
- Tests on both MCP protocol eras; ruff, ty and tox; documentation site.
