# Get started

You need:

- **A ProBo account** that logs in with an e-mail and password. Accounts that require MitID or
  two-factor authentication aren't supported.
- **Your association's ProBo address.** It's the site you log in to, of the form `https://<association>.probo.dk`.
- **[uv](https://docs.astral.sh/uv/getting-started/installation/)**, to run the one-time setup
  (`curl -LsSf https://astral.sh/uv/install.sh | sh` on macOS and Linux).

## 1. Set up once, in your own terminal

```sh
uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp setup
```

It asks where your ProBo login is:

1. **A 1Password item.** Press Enter and it finds Login items whose website is a `probo.dk` site,
   or give the item's name or ID. It reads the site and e-mail from the item; the password stays in
   1Password.
2. **Typed in.** Your site, e-mail and password; the password goes into the system keychain.

Then it offers to check that the login works. After this, your MCP client needs **no settings**.

!!! warning "Type your password only into this command"
    Run `setup` yourself, in a terminal window, not by asking an AI agent to run it. It refuses to run
    without a terminal. Never paste your password into a chat, an MCP client's settings or a config file.

## 2. Add it to your MCP client

<div class="grid cards" markdown>

-   :simple-claude:{ .lg .middle } [**Claude Desktop**](claude-desktop.md)

    One-click extension with the interactive browser. Leave its settings empty.

-   :material-console:{ .lg .middle } [**Claude Code**](claude-code.md)

    One command, no settings.

-   :material-connection:{ .lg .middle } [**Other clients**](other-clients.md)

    Any client that speaks MCP over stdio or streamable HTTP, plus the MCP Inspector.

</div>

The server runs on your own computer and talks only to your association's ProBo site.
