# Other clients

probo-mcp is a standard MCP server. It speaks **stdio** by default and **streamable HTTP** on request,
and supports both protocol eras: the stateless `2026-07-28` revision and the `2025-11-25` handshake.

## Generic stdio configuration

Most clients accept this shape:

```json
{
  "mcpServers": {
    "probo": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/kiliantscherny/probo-mcp@v0.2.0", "probo-mcp"]
    }
  }
}
```

It needs no settings once you've run [the one-time setup](index.md#1-set-up-once-in-your-own-terminal)
(`probo-mcp setup`). To override what `setup` saved, add an `"env"` block with the
[environment variables](../configuration.md#environment-variables), but never the password itself.

## Claude Desktop config file

This is an alternative to the [extension](claude-desktop.md). Edit
`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS, or
`%APPDATA%\Claude\claude_desktop_config.json` on Windows. Use the JSON above, or this version, which
runs a local checkout (after `uv run probo-mcp setup` in it):

```json
{
  "mcpServers": {
    "probo": {
      "command": "uv",
      "args": ["--directory", "/path/to/probo-mcp", "run", "probo-mcp"]
    }
  }
}
```

!!! warning "Use absolute paths"
    Desktop apps don't inherit your shell's `PATH`. If `uvx` or `op` aren't found, use their full
    paths (`which uvx`, `which op`).

## Streamable HTTP

```sh
probo-mcp --transport streamable-http --host 127.0.0.1 --port 8000
```

The endpoint is then `http://127.0.0.1:8000/mcp`. Only programs on this computer can reach it.

### Requiring a token

Set `PROBO_HTTP_TOKEN` to make clients send `Authorization: Bearer <token>`; requests without it get
`401`. Make one with `openssl rand -hex 32` (at least 32 characters):

```sh
PROBO_HTTP_TOKEN=$(openssl rand -hex 32) probo-mcp --transport streamable-http
```

### From another computer

`--allow-remote` lets `--host` be a network address, and then a token is **always** required. Without
`PROBO_HTTP_TOKEN` the server makes a random one and prints it at start-up, so it changes on every start.

```sh
probo-mcp --transport streamable-http --host 0.0.0.0 --allow-remote
```

!!! danger "The token is your ProBo login"
    Anyone with the token can read everything your ProBo account can. HTTP is **not encrypted**, so on a
    network the token could be read along the way: reach the server through an SSH tunnel or a VPN such
    as Tailscale instead of exposing the port.

## MCP Inspector

Use the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) to explore the tools,
resources, prompts and completions interactively:

```sh
npx @modelcontextprotocol/inspector uv run --env-file .env probo-mcp
```
