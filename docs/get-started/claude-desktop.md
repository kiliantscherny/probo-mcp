# Claude Desktop

The easiest way to use probo-mcp is as a Claude Desktop extension (an `.mcpb` bundle).

## Install the extension

1. Run [the one-time setup](index.md#1-set-up-once-in-your-own-terminal) in a terminal:

    ```sh
    uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp setup
    ```

2. Download `probo-mcp-<version>.mcpb` from the
   [latest GitHub release](https://github.com/kiliantscherny/probo-mcp/releases/latest).
3. Open it: double-click the file, drag it onto the Claude Desktop window, or use
   **Settings → Extensions → Install extension…**.
4. Click **Install**. **Leave every setting empty**: the extension reads what `setup` saved.
5. Make sure the extension is **enabled**, then start a new chat.

The first time you ask about ProBo after Claude Desktop starts, macOS asks whether `security` may use
the ProBo password: choose **Allow**, not "Always Allow". See [Your password](../configuration.md#your-password).

Claude Desktop installs Python and the dependencies itself (the bundle uses its `uv` runtime).

### The settings form

Every field is optional. Fill one in only to override what `setup` saved:

| Setting | What it's for |
|---|---|
| **ProBo site**, **Username** | Override the saved ones, e.g. for a [second association](../configuration.md#more-than-one-association). |
| **Password** | Leave **empty**. A password typed here reaches the server in its environment, where other programs running as you can read it. A 1Password `op://` reference is fine. |
| **Download folder**, **Archive folder** | Where downloaded documents and the [local archive](../features/tools.md#whats-new-and-the-local-archive) go (default `~/Downloads/probo` and `~/Documents/probo`). |

## Try it

- *"What's new in ProBo?"*
- *"Open the ProBo browser."* This opens the [interactive browser](../features/interactive-browser.md) in the chat.
- Use the prompts from the **+** menu: **What's new**, **Summarise a document**,
  **Prepare for the general meeting**.

When Claude asks to use a tool for the first time, Claude Desktop shows a permission prompt. Every tool
except **Download document** is marked read-only. That one saves a file to your computer but changes
nothing in ProBo.

## Updating and removing

Install a newer `.mcpb` to update. To remove it, open **Settings → Extensions**, choose ProBo, and
click **Uninstall**. To remove the saved password and settings too, run `probo-mcp forget` in a terminal
(`uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp forget`).

## Without the extension

You can also add the server to `claude_desktop_config.json` by hand (for example to point at a local
checkout). See [Other clients](other-clients.md#claude-desktop-config-file).
