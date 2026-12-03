# Claude Code

## Add the server

First run [the one-time setup](index.md#1-set-up-once-in-your-own-terminal) in your own terminal:

```sh
uvx --from git+https://github.com/kiliantscherny/probo-mcp probo-mcp setup
```

Then add the server. It needs no settings, because it reads what `setup` saved:

```sh
claude mcp add probo -s user -- uvx --from git+https://github.com/kiliantscherny/probo-mcp@v0.3.0 probo-mcp
```

- `-s user` makes it available in every project. Leave it out to add it only for the current folder.
- `@v0.3.0` pins a release, so the code that receives your password only changes when you choose to
  update. Leave it out to always run the latest version.

The first time you ask about ProBo in a session, you approve reading the password: with 1Password,
with Touch ID; with the macOS keychain, by choosing **Allow** (not "Always Allow") when macOS asks
whether `security` may use it. See [Your password](../configuration.md#your-password).

!!! warning "Don't pass the password with `-e`"
    `claude mcp add` stores `-e` values in plain text in `~/.claude.json`, which Claude can read.
    `-e PROBO_BASE_URL=…` and `-e PROBO_USERNAME=…` are fine if you prefer them to the settings file.

## Extra protection

Claude Code can run commands on your computer as you, so it could in principle ask the keychain or
1Password for the password itself, which brings up the same approval prompt as the server. Two
settings make that harder:

- **Deny the commands that read secrets.** Add these to `~/.claude/settings.json`:

    ```json
    {
      "permissions": {
        "deny": [
          "Bash(security find-generic-password:*)",
          "Bash(security find-internet-password:*)",
          "Bash(security dump-keychain:*)",
          "Bash(op read:*)",
          "Bash(op item get:*)",
          "Bash(op run:*)"
        ]
      }
    }
    ```

    These only stop the commands as typed: a script could still run them. They're a guard, not a wall.

- **Turn on the [sandbox](https://code.claude.com/docs/en/sandboxing)** (`/sandbox`). It limits where
  commands can write, so an agent can't change the installed copy of probo-mcp that receives your
  password.

More in [Privacy & security](../security.md#ai-agents-and-your-password).

## From a local checkout

For working on the server itself:

```sh
git clone https://github.com/kiliantscherny/probo-mcp && cd probo-mcp
uv sync
uv run probo-mcp setup           # in your own terminal
claude mcp add probo-dev -- uv --directory "$PWD" run probo-mcp
```

Don't use a checkout as your everyday server: an agent working in that folder can change the code
that receives your password.

## Check it's working

```sh
claude mcp get probo     # should say "✔ Connected"
```

Start a new session and ask *"what's new in ProBo?"*. Sessions that were already open don't pick up
new servers.
