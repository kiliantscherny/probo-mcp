# Privacy & security

## What goes where

- The server runs **on your computer** and talks only to the ProBo site you configure.
- What ProBo returns (messages, documents, and so on) goes to your MCP client, and from there to the AI
  model you use. Treat it as you would pasting the same content into a chat yourself.
- Nothing is sent anywhere else. There's no telemetry.

## Your neighbours' data

ProBo has a residents directory with names, e-mails and phone numbers. probo-mcp deliberately doesn't
expose it. Messages and documents can still mention people, so think before sharing a conversation.

## Credentials

The goal is that no AI agent can obtain your ProBo password, not even an agent that can run commands
on your computer.

- **Store it where reading it needs you:** the system keychain (`probo-mcp setup`, which on macOS asks
  before every read) or 1Password. See [Your password](configuration.md#your-password). A plain-text
  `PROBO_PASSWORD` works but logs a warning, because any program running as you can read it. The
  settings file `setup` writes never holds the password: it refuses anything but an `op://` reference.
- **It's never exposed by the server.** No tool, resource, prompt or log contains it, and it's hidden
  from the settings' `repr()`, so tracebacks don't show it either. The server keeps it only in memory.
- **It only goes to ProBo.** `PROBO_BASE_URL` must be an `https://<association>.probo.dk` address with
  no port or user info, so changing the configuration can't send the login elsewhere. The login form
  is posted without following redirects, and a redirect to another host is refused.
- **An AI agent that runs commands as you** is a harder case: see
  [AI agents and your password](#ai-agents-and-your-password).
- **Environment variables aren't private.** Any program running as you can read another program's
  environment (`ps eww` on macOS, `/proc/<pid>/environ` on Linux). So a password passed in
  `PROBO_PASSWORD`, whether typed into Claude Desktop's settings or injected by `op run`, can be read
  while the server runs. The keychain and a plain `op://` reference avoid this: the server fetches the
  password itself, so only the reference, or nothing, is in its environment.
- **Downloaded files are marked as from the internet** (macOS quarantine, Windows zone mark), so the
  OS warns before an attachment from another resident runs. Downloads stop at `PROBO_MAX_DOWNLOAD_MB`.
- **The HTTP transport listens only on this computer** unless you pass `--allow-remote`, which then
  requires a bearer token (see [Running over HTTP](#running-over-http)).
- Accounts that use MitID or two-factor authentication aren't supported, because the server can't
  complete those logins.
- The session cookie only lives in the server's memory.

## AI agents and your password

An agent that can run commands on your computer, like Claude Code, runs **as you**. Whatever probo-mcp
can do, it can do too, so no server design can make the password unreachable on its own. What
probo-mcp does is make every way to the password go through **your approval**, and help you tell a
real request from a fake one.

| How an agent could try | What stops it |
|---|---|
| Read a config file, `.env` or the MCP client's settings | The password isn't in any of them. |
| Read the server's environment (`ps eww`) | The password isn't in it, unless you pass it in `PROBO_PASSWORD` or start the server with `op run`. |
| Ask the macOS keychain (`security find-generic-password`) | macOS asks you, every time. The dialog is the same as the server's, so **deny any prompt you didn't just cause** by asking about ProBo. |
| Ask 1Password (`op read`) | 1Password asks you, but after one approval it stays unlocked for about 10 minutes ([details](configuration.md#1password)). Prefer the keychain with Claude Code. |
| Change probo-mcp's code, then wait for your next approval | Run a released version (`uvx --from …@v0.3.0`), not a checkout you work on with an agent, and turn on Claude Code's sandbox so the agent can't write outside its project. |
| Run `probo-mcp setup` | It refuses without a terminal, and it can only save a password, never read one. |

On Windows and Linux, the keychain doesn't ask per read, so any program running as you can read the
password while you're logged in. The protection there is that it stays out of files and settings.

For Claude Code, add the [deny rules and the sandbox](get-started/claude-code.md#extra-protection).

## Read-only guarantees

See [How it works](how-it-works.md#read-only-structurally). In short:

- Requests are limited to an allowlist of read-only routes, checked before any network call.
- The only form ever submitted is the login form.
- Ids are validated as UUIDs, and the server never follows links found in page content.
- Downloads are written only inside the configured download folder, and `whats_new` writes only inside
  the archive folder, with file names sanitised and every path checked to stay inside it.

One side effect remains: **opening a message thread may mark it as read** in ProBo, just as viewing it
in your browser would.

## Prompt injection

Messages and documents are written by other people, and a model reads them. probo-mcp limits what a
manipulated model could do, because there are no tools that send, change or delete anything. Still,
review what a model suggests before acting on it.

## Running over HTTP

`--transport streamable-http` listens on `127.0.0.1` by default, where the MCP SDK also blocks
requests from web pages (DNS-rebinding protection). Other programs on this computer can still connect,
unless you set `PROBO_HTTP_TOKEN`.

With `--allow-remote` every request must carry `Authorization: Bearer <token>`. The token comes from
`PROBO_HTTP_TOKEN`, or is generated at start-up. It's compared in constant time, and short tokens are
refused. HTTP isn't encrypted, so use a tunnel (SSH, Tailscale) rather than an open port. See
[Streamable HTTP](get-started/other-clients.md#streamable-http).

## Reporting a vulnerability

Please open a [private security advisory](https://github.com/kiliantscherny/probo-mcp/security/advisories/new)
rather than a public issue.
