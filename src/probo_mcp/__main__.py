"""Command-line entry point: ``probo-mcp`` / ``python -m probo_mcp``."""

import argparse
import logging
import os
import sys
from collections.abc import Callable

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


def _setup() -> int:
    """``probo-mcp setup``: for a person at a terminal, never an agent."""
    from . import credentials
    from .config import ConfigError, _normalise_base_url, config_path, load_saved, save_settings

    if not _interactive():
        return 2
    path = config_path(os.environ)
    try:
        saved = load_saved(path)
    except ConfigError as e:
        print(f"{e}\nIt will be replaced.", file=sys.stderr)
        saved = {}
    print("Set up probo-mcp. The site and username are saved in", path, "and the password in the system keychain.")
    try:
        base_url = _normalise_base_url(
            _ask(
                "ProBo site (https://<association>.probo.dk)", os.environ.get("PROBO_BASE_URL") or saved.get("base_url")
            )
        )
    except ConfigError as e:
        print(e, file=sys.stderr)
        return 2
    username = _ask("Username (the e-mail you log in with)", os.environ.get("PROBO_USERNAME") or saved.get("username"))
    if not username or username.startswith("op://"):
        print("Give the username itself (not an op:// reference).", file=sys.stderr)
        return 2

    password_ref = None
    use_keychain = _yes("Save the password in the system keychain? (Say no to use a 1Password reference)")
    if use_keychain:
        try:
            credentials.set_password(base_url, username)
        except credentials.CredentialError as e:
            print(e, file=sys.stderr)
            return 1
    else:
        password_ref = _ask("1Password reference for the password (op://vault/item/password)", saved.get("password"))
        if not password_ref.startswith("op://"):
            print("That isn't an op:// reference; nothing was saved.", file=sys.stderr)
            return 2
    save_settings(path, base_url, username, password_ref)
    print(f"Saved {username} for {base_url}.")

    if os.environ.get("PROBO_PASSWORD", "").strip():
        print("Note: PROBO_PASSWORD is set in this terminal; where it's set, it wins over these settings.")
    prompt = {"darwin": " macOS will ask whether `security` may read the password."}.get(sys.platform, "")
    if password_ref:
        prompt = " 1Password will ask you to approve."
    if _yes(f"Check the login now?{prompt}") and not _check_login(base_url, username, password_ref):
        return 1
    print(
        "\nNow add the server to your MCP client; it needs no settings:\n"
        f"  Claude Code:    claude mcp add probo -s user -- uvx --from {INSTALL_FROM} probo-mcp\n"
        "  Claude Desktop: install the .mcpb extension and leave every field empty."
    )
    if sys.platform == "darwin" and use_keychain:
        print(
            "\nWhen you first ask about ProBo, macOS asks whether `security` may use the password: choose Allow, "
            "never Always Allow. Deny any such prompt you didn't just cause."
        )
    return 0


def _check_login(base_url: str, username: str, password_ref: str | None) -> bool:
    import anyio

    from . import credentials
    from .client import ProboClient, ProboError
    from .config import ConfigError, resolve_secret

    async def check() -> None:
        password = resolve_secret(password_ref) if password_ref else credentials.get_password(base_url, username)
        if not password:
            raise credentials.CredentialError("No password was found")
        client = ProboClient(base_url, username, password, cache_seconds=0)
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
    if raw_url and username:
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
