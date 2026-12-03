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

It asks for your ProBo site, e-mail and password, and offers to check that the login works. The
password goes into the system keychain (or you give a [1Password reference](../configuration.md#1password)).
The site and e-mail go into a small settings file. After this, your MCP client needs **no settings**.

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
