# Configuration

## The one-time setup

```sh
uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp setup
```

Run it **in your own terminal**, not through an AI agent; it refuses to run without a terminal. It
asks where your ProBo login is:

```text
Set up probo-mcp. Where should it get your ProBo login?
  1) A 1Password item
  2) Type the site, e-mail and password here (the password goes in the system keychain)
```

**1) A 1Password item** (the default when the [1Password CLI](https://developer.1password.com/docs/cli/get-started/)
is installed). Press Enter to find your Login items whose website is a `probo.dk` site, or give the
item's name or ID. `setup` takes the site from the item's website and reads only the username; it
never reads the password. It saves references to the item's fields by ID, so renaming the item or
vault doesn't break them. The server reads the username and password from 1Password when it logs in.

**2) Typed in.** You give the site and e-mail; the password goes into the [system keychain](#system-keychain).
On macOS you type it into Apple's own `security` tool.

Either way the site, e-mail (or the reference to it) and the password reference go into a settings
file. Nothing in it is secret, it's readable only by you, and it refuses a plain password:

| | Settings file |
|---|---|
| macOS | `~/.config/probo-mcp/config.toml` |
| Linux | `$XDG_CONFIG_HOME/probo-mcp/config.toml` (usually `~/.config/…`) |
| Windows | `%APPDATA%\probo-mcp\config.toml` |

Then it offers to check that the login works. Run `setup` again to change anything.
`probo-mcp forget` removes the settings file and any password it saved in the keychain; it never
touches your 1Password item.

## Environment variables

Every MCP client can run the server with **no settings** after `setup`. These variables override what
`setup` saved, or replace it entirely:

| Variable | Default | Description |
|---|---|---|
| `PROBO_BASE_URL` | from `setup` | Your association's site, `https://<association>.probo.dk`. `https://` is added if missing. Only `*.probo.dk` sites are accepted, so your login can't be sent anywhere else. |
| `PROBO_USERNAME` | from `setup` | Login e-mail, or an `op://` reference. |
| `PROBO_PASSWORD` | system keychain | Leave unset to use the [keychain](#your-password). Or an `op://` 1Password reference. A plain password works but isn't recommended. |
| `PROBO_CONFIG` | see above | Another settings file, e.g. one per [association](#more-than-one-association). |
| `PROBO_DOWNLOAD_DIR` | `~/Downloads/probo` | Where `download_document` saves files. |
| `PROBO_ARCHIVE_DIR` | `~/Documents/probo` | Where `whats_new` keeps its [local archive](features/tools.md#whats-new-and-the-local-archive) and the record of what it has seen. |
| `PROBO_MAX_DOCUMENT_CHARS` | `50000` | Longest text `read_document` returns (it says when text was truncated). |
| `PROBO_CONFIRM_DOWNLOAD_MB` | `10` | Ask before saving files larger than this, when the client supports elicitation. |
| `PROBO_CACHE_SECONDS` | `60` | How long fetched pages are reused. Set `0` to disable. |
| `PROBO_LOG_LEVEL` | `WARNING` | Log level for stderr (`DEBUG`, `INFO`, …). |
| `PROBO_HTTP_TOKEN` | | Over [streamable HTTP](get-started/other-clients.md#streamable-http): the bearer token clients must send (32+ characters). Required with `--allow-remote`, where a random one is made if unset. |

If the server isn't set up, it still starts. Every tool then returns an error saying to run
`probo-mcp setup`, which is easier to fix than a client reporting "server failed to start".

## Your password

The password should never sit where other programs can read it, AI agents included. An agent that
can run commands on your computer runs as **you**, so it can read anything you can: a `.env` file, an
MCP client's config, a script's output. Hiding a file doesn't help. What helps is a store that asks
**you** before each read.

There are three ways, from best to worst:

| | How | Who can read it |
|---|---|---|
| **System keychain** (default) | `probo-mcp setup` | macOS: only after you approve a system prompt, every time. Windows and Linux: programs running as you, while you're logged in. |
| **1Password** | `setup`, option 1, or `PROBO_PASSWORD=op://…` | Only after Touch ID or your 1Password password, but then for about 10 minutes ([see below](#1password)). |
| **Plain text** | `PROBO_PASSWORD=…` | Any program running as you, including AI agents. Not recommended. |

### System keychain

- **macOS:** the password goes in your login keychain with no trusted apps. You type it into Apple's
  `security` tool itself, so it never passes through probo-mcp or a command line. The first time you
  ask about ProBo after the server starts, macOS asks whether `security` may use the item.
  **Choose Allow, never Always Allow**: "Always Allow" would let any program read it silently from
  then on. **Deny a prompt you didn't just cause**: the dialog looks the same whoever asks, so the
  timing is how you tell.
- **Windows and Linux:** the password goes in the Credential Manager or the Secret Service
  (GNOME Keyring, KWallet) via [`keyring`](https://pypi.org/project/keyring/). It's out of files and
  config, but these stores don't ask per read.

### 1Password

`setup` (option 1) saves [secret references](https://developer.1password.com/docs/cli/secret-reference-syntax/)
to your ProBo item's username and password. You can also put references in the environment, for any
setting:

```sh
PROBO_USERNAME=op://Private/ProBo/username
PROBO_PASSWORD=op://Private/ProBo/password
```

This keeps the password in 1Password and needs Touch ID (or your 1Password password) to read it.

!!! warning "The 10-minute window"
    After you approve, the 1Password CLI stays unlocked for that app for about 10 minutes. Claude Code
    starts both the ProBo server and the agent's own commands, so in that window the agent could
    read the item with `op read` without asking you. The macOS keychain has no such window: it asks
    every time. If you use Claude Code with 1Password, add the [deny rules](get-started/claude-code.md#extra-protection).

When a value starts with `op://`, the server runs
`op read --no-newline <reference>` when it first logs in. This works anywhere you can set environment variables,
including the Claude Desktop settings form. It needs the [1Password CLI](https://developer.1password.com/docs/cli/get-started/)
with the desktop-app integration enabled, so that Touch ID can approve access. The server looks for
`op` on `PATH` and in the usual install locations (`/opt/homebrew/bin`, `/usr/local/bin`), because
desktop apps start with a minimal `PATH`.

To keep the references in an `.env` file, load it as it is, for example with `uv run --env-file .env probo-mcp`.
The server then resolves the references itself.

!!! warning "Don't use `op run` to start the server"
    `op run` resolves the references *before* starting the server and passes it the real password in
    its environment, where any program running as you (`ps eww`) can read it. Passing the `op://`
    reference and letting the server resolve it keeps the password out of the environment.

!!! tip "Find the references"
    In the 1Password app, open the item, click the field's dropdown and choose **Copy Secret Reference**.
    Or use `op item get "ProBo" --format json | jq '{vault: .vault.id, id}'` to reference by ID, which
    keeps working if the item is renamed.

## More than one association

Give each association its own settings file, and register one server per file under different names:

```sh
PROBO_CONFIG=~/.config/probo-mcp/cabin.toml probo-mcp setup
claude mcp add probo-cabin -s user -e PROBO_CONFIG=~/.config/probo-mcp/cabin.toml -- uvx --from … probo-mcp
```

The keychain keeps one password per site and e-mail, so the two logins don't overwrite each other.
