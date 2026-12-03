"""Command-line entry point: ``probo-mcp`` / ``python -m probo_mcp``."""

import argparse
import logging
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass

from . import __version__

INSTALL_FROM = "git+https://github.com/kiliantscherny/probo-mcp"


def main(argv: list[str] | None = None) -> None:
    """Run the server over stdio (default) or streamable HTTP."""
    parser = argparse.ArgumentParser(
        prog="probo-mcp",
        description="Read-only MCP server for EG ProBo. Run `probo-mcp setup` once in your terminal first.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["setup", "forget"],
        help="setup: save your ProBo site, username and password (in the system keychain) and exit. "
        "forget: remove them again. Without a command, run the MCP server.",
    )
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP host (streamable-http only)")
    parser.add_argument("--port", type=int, default=8000, help="HTTP port (streamable-http only)")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow --host to be reachable from other computers. Clients must then send a bearer token "
        "(PROBO_HTTP_TOKEN, or a random one printed at start-up). Traffic is not encrypted: use a tunnel.",
    )
    parser.add_argument(
        "--fetch-history",
        nargs="*",
        choices=["news", "document", "message"],
        metavar="SECTION",
        help="Save older items to the local archive and exit, instead of serving. "
        "Sections: news, document, message (default: news document).",
    )
    # The 0.1 spellings of `setup` / `forget`.
    parser.add_argument("--set-password", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--forget-password", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.command == "setup" or args.set_password:
        sys.exit(_cancellable(_setup))
    if args.command == "forget" or args.forget_password:
        sys.exit(_cancellable(_forget))

    # stdout carries the MCP protocol over stdio, so logs must go to stderr.
    logging.basicConfig(
        level=os.environ.get("PROBO_LOG_LEVEL", "WARNING").upper(),
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.fetch_history is not None:
        import anyio

        anyio.run(_fetch_all_history, tuple(args.fetch_history or ("news", "document")))
        return

    if args.transport == "stdio":
        from .server import mcp

        mcp.run("stdio")
        return

    from .http_auth import MIN_TOKEN_LENGTH, new_token

    remote = not _is_loopback(args.host)
    if remote and not args.allow_remote:
        parser.error(
            f"--host {args.host} would let other computers read your ProBo. "
            "Use 127.0.0.1, or add --allow-remote (which requires a token) if you really mean it."
        )
    token = os.environ.get("PROBO_HTTP_TOKEN", "").strip() or None
    if token is not None and len(token) < MIN_TOKEN_LENGTH:
        parser.error(f"PROBO_HTTP_TOKEN must be at least {MIN_TOKEN_LENGTH} characters (try: openssl rand -hex 32)")
    if remote and token is None:
        token = new_token()
        print(
            f"probo-mcp: clients must send the header\n  Authorization: Bearer {token}\n"
            "Set PROBO_HTTP_TOKEN to keep one token across restarts.",
            file=sys.stderr,
        )
    if remote:
        print("probo-mcp: HTTP is not encrypted; reach this server through a tunnel (SSH, Tailscale).", file=sys.stderr)
    _serve_http(args.host, args.port, token)


def _serve_http(host: str, port: int, token: str | None) -> None:
    """Serve streamable HTTP, behind the token check when there is a token."""
    import uvicorn

    from .http_auth import RequireToken
    from .server import mcp

    app = mcp.streamable_http_app(host=host)  # on loopback hosts this also turns on DNS-rebinding protection
    uvicorn.run(RequireToken(app, token) if token else app, host=host, port=port, log_level="warning")


def _is_loopback(host: str) -> bool:
    import ipaddress

    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _cancellable(command: Callable[[], int]) -> int:
    """Run an interactive command; Ctrl-C or Ctrl-D stops it without a traceback."""
    try:
        return command()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 1


def _interactive() -> bool:
    if sys.stdin.isatty() and sys.stderr.isatty():
        return True
    print("Run this in your own terminal: it asks for your password interactively.", file=sys.stderr)
    return False


def _ask(question: str, default: str | None = None) -> str:
    answer = input(f"{question} [{default}]: " if default else f"{question}: ").strip()
    return answer or (default or "")


def _yes(question: str) -> bool:
    return input(f"{question} [Y/n]: ").strip().lower() in ("", "y", "yes", "j", "ja")


@dataclass(frozen=True)
class _Login:
    """What setup found: the site, and where the username and password come from."""

    base_url: str
    username: str  # the e-mail, or an op:// reference to it
    password_ref: str | None  # an op:// reference; None means the system keychain


def _setup() -> int:
    """``probo-mcp setup``: for a person at a terminal, never an agent."""
    from .config import ConfigError, config_path, find_op, load_saved, save_settings

    if not _interactive():
        return 2
    path = config_path(os.environ)
    try:
        saved = load_saved(path)
    except ConfigError as e:
        print(f"{e}\nIt will be replaced.", file=sys.stderr)
        saved = {}
    has_op = find_op() is not None
    print("Set up probo-mcp. Where should it get your ProBo login?")
    print("  1) A 1Password item" + ("" if has_op else " (needs the 1Password CLI, which isn't installed)"))
    print("  2) Type the site, e-mail and password here (the password goes in the system keychain)")
    choice = _ask("Choose 1 or 2", "1" if has_op else "2")
    if choice not in ("1", "2"):
        print("Choose 1 or 2.", file=sys.stderr)
        return 2
    try:
        login = _from_1password(saved) if choice == "1" else _typed(saved)
    except ConfigError as e:
        print(e, file=sys.stderr)
        return 2
    if login is None:
        return 1
    save_settings(path, login.base_url, login.username, login.password_ref)
    print(f"Saved in {path}.")

    if os.environ.get("PROBO_PASSWORD", "").strip():
        print("Note: PROBO_PASSWORD is set in this terminal; where it's set, it wins over these settings.")
    if login.password_ref:
        prompt = " 1Password will ask you to approve."
    else:
        prompt = {"darwin": " macOS will ask whether `security` may read the password."}.get(sys.platform, "")
    if _yes(f"Check the login now?{prompt}") and not _check_login(login):
        return 1
    print(
        "\nNow add the server to your MCP client; it needs no settings:\n"
        f"  Claude Code:    claude mcp add probo -s user -- uvx --from {INSTALL_FROM} probo-mcp\n"
        "  Claude Desktop: install the .mcpb extension and leave every field empty."
    )
    if login.password_ref:
        print(
            "\nAfter you approve, 1Password stays unlocked for about 10 minutes for the app that asked. With Claude "
            "Code, add the deny rules from https://kiliantscherny.github.io/probo-mcp/get-started/claude-code/"
        )
    elif sys.platform == "darwin":
        print(
            "\nWhen you first ask about ProBo, macOS asks whether `security` may use the password: choose Allow, "
            "never Always Allow. Deny any such prompt you didn't just cause."
        )
    return 0


def _from_1password(saved: dict[str, str]) -> _Login | None:
    """Option 1: point at a Login item. Only its metadata and username are read, never the password."""
    from . import onepassword
    from .config import _normalise_base_url, resolve_secret

    print("Looking up your 1Password Login items (1Password will ask you to approve)...")
    items = onepassword.list_logins()
    query = _ask("1Password item name or ID (Enter to find ProBo logins)")
    if query:
        item = onepassword.find(items, query)
        if item is None:
            print(
                f"No single Login item is called {query!r}. Use its ID (Copy item UUID in 1Password).", file=sys.stderr
            )
            return None
    else:
        found = onepassword.probo_logins(items)
        if not found:
            print("No Login item has a probo.dk website. Run setup again and give the item's name or ID.")
            return None
        item = found[0]
        if len(found) > 1:
            for n, candidate in enumerate(found, 1):
                print(f"  {n}) {candidate.title} ({candidate.vault_name}): {candidate.probo_site}")
            pick = _ask("Which one", "1")
            if not pick.isdigit() or not 1 <= int(pick) <= len(found):
                print("That isn't one of the numbers.", file=sys.stderr)
                return None
            item = found[int(pick) - 1]

    site = item.probo_site or _normalise_base_url(
        _ask("The item has no probo.dk website. ProBo site (https://<association>.probo.dk)", saved.get("base_url"))
    )
    username_ref = item.reference("username")
    username = resolve_secret(username_ref)  # the username only; the password stays a reference
    if not _yes(f'Use "{item.title}" ({item.vault_name}): {username} on {site}?'):
        return None
    return _Login(base_url=site, username=username_ref, password_ref=item.reference("password"))


def _typed(saved: dict[str, str]) -> _Login | None:
    """Option 2: type the site and e-mail; the password goes in the system keychain."""
    from . import credentials
    from .config import ConfigError, _normalise_base_url

    saved_username = saved.get("username", "")
    base_url = _normalise_base_url(
        _ask("ProBo site (https://<association>.probo.dk)", os.environ.get("PROBO_BASE_URL") or saved.get("base_url"))
    )
    default_username = os.environ.get("PROBO_USERNAME") or (
        "" if saved_username.startswith("op://") else saved_username
    )
    username = _ask("Username (the e-mail you log in with)", default_username or None)
    if not username or username.startswith("op://"):
        raise ConfigError("Give the username itself (for a 1Password item, choose option 1).")
    try:
        credentials.set_password(base_url, username)
    except credentials.CredentialError as e:
        print(e, file=sys.stderr)
        return None
    return _Login(base_url=base_url, username=username, password_ref=None)


def _check_login(login: _Login) -> bool:
    import anyio

    from . import credentials
    from .client import ProboClient, ProboError
    from .config import ConfigError, resolve_secret

    async def check() -> None:
        username = resolve_secret(login.username)
        if login.password_ref:
            password = resolve_secret(login.password_ref)
        else:
            password = credentials.get_password(login.base_url, username)
        if not password:
            raise credentials.CredentialError("No password was found")
        client = ProboClient(login.base_url, username, password, cache_seconds=0)
        try:
            await client.check_login()
        finally:
            await client.aclose()

    try:
        anyio.run(check)
    except (ProboError, ConfigError, credentials.CredentialError, OSError) as e:
        print(f"The login didn't work: {e}\nRun `probo-mcp setup` again to fix it.", file=sys.stderr)
        return False
    print("The login works.")
    return True


def _forget() -> int:
    """``probo-mcp forget``: remove the saved password and settings file."""
    from . import credentials
    from .config import ConfigError, _normalise_base_url, config_path, load_saved

    if not _interactive():
        return 2
    path = config_path(os.environ)
    try:
        saved = load_saved(path)
    except ConfigError:
        saved = {}
    raw_url = os.environ.get("PROBO_BASE_URL") or saved.get("base_url")
    username = os.environ.get("PROBO_USERNAME") or saved.get("username")
    if username and username.startswith("op://"):
        print("Your 1Password item is left as it is; only probo-mcp's settings are removed.")
    elif raw_url and username:
        try:
            base_url = _normalise_base_url(raw_url)
            removed = credentials.delete_password(base_url, username)
        except (ConfigError, credentials.CredentialError) as e:
            print(e, file=sys.stderr)
            return 1
        name = credentials.account(base_url, username)
        print(f"Removed the saved password for {name}." if removed else f"No saved password for {name}.")
    if path.exists():
        path.unlink()
        print(f"Removed {path}.")
    elif not (raw_url and username):
        print("Nothing was saved.")
    return 0


async def _fetch_all_history(sections: tuple) -> None:
    """Run fetch_history until nothing is left, printing what was saved."""
    from . import archive
    from .config import Settings
    from .service import ProboService

    service = ProboService.from_settings(Settings.from_env())
    try:
        while True:
            result = await archive.fetch_history(service, sections=sections, max_items=25)
            for entry in result.saved:
                print(f"saved  {entry.kind:8} {entry.date_text:22} {entry.title}")
            for error in result.errors:
                print(f"error  {error}", file=sys.stderr)
            if not result.remaining or not result.saved:  # done, or only failures left
                break
            print(f"... {result.remaining} to go", file=sys.stderr)
        print(f"Done: {result.remaining} left, archive at {result.archive_dir}", file=sys.stderr)
    finally:
        await service.aclose()


if __name__ == "__main__":
    main()
