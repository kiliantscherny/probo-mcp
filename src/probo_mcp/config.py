"""Settings from environment variables and the file ``probo-mcp setup`` writes; the password from the keychain.

The site and username come from ``PROBO_BASE_URL`` / ``PROBO_USERNAME`` if set, otherwise from the
settings file (see `config_path`). Neither is secret.

Where the password comes from, in order:

1. ``PROBO_PASSWORD``, if set: a 1Password ``op://`` reference (resolved with the ``op`` CLI) or,
   discouraged, the password itself in plain text.
2. A 1Password ``op://`` reference in the settings file (never the password itself).
3. The system keychain, where ``probo-mcp setup`` saved it (see `credentials`).
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

OP_PREFIX = "op://"

# GUI apps (e.g. Claude Desktop launched from the Dock) get a minimal PATH, so also
# look where the 1Password CLI is normally installed.
OP_FALLBACK_LOCATIONS = ("/opt/homebrew/bin/op", "/usr/local/bin/op", "/usr/bin/op")


logger = logging.getLogger(__name__)

#: ProBo sites live under this domain. The login is only ever sent to a host under it, so changing the
#: configuration (by mistake, or by a manipulated AI agent) can't send your password anywhere else.
PROBO_DOMAIN = ".probo.dk"


class ConfigError(RuntimeError):
    """Raised when the server is missing or has invalid configuration."""


#: What Claude Desktop passes for an extension setting left empty: the template itself, not "".
_UNFILLED = re.compile(r"\$\{user_config\.\w+\}")


def _filled(env: Mapping[str, str]) -> dict[str, str]:
    """``env`` without unfilled ``${user_config.…}`` placeholders, so empty extension settings count as unset."""
    return {k: v for k, v in env.items() if not _UNFILLED.fullmatch(v.strip())}


SETUP_HINT = (
    "Run `probo-mcp setup` in your own terminal (not through an AI agent), "
    "or see https://kiliantscherny.github.io/probo-mcp/configuration/"
)


def default_config_path() -> Path:
    """The settings file `probo-mcp setup` writes: a fixed place, so every MCP client finds it."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "probo-mcp" / "config.toml"
    # Not $XDG_CONFIG_HOME on macOS: desktop apps such as Claude Desktop don't get your shell's variables.
    base = os.environ.get("XDG_CONFIG_HOME") if sys.platform.startswith("linux") else None
    return Path(base or Path.home() / ".config") / "probo-mcp" / "config.toml"


def config_path(env: Mapping[str, str]) -> Path:
    """``PROBO_CONFIG`` if set (e.g. one file per association), else `default_config_path`."""
    custom = env.get("PROBO_CONFIG", "").strip()
    return Path(custom).expanduser() if custom else default_config_path()


def load_saved(path: Path) -> dict[str, str]:
    """What ``probo-mcp setup`` saved (site, username, maybe an op:// reference); empty if no file."""
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(f"Could not read the settings file {path}: {e}") from e
    saved = {k: v.strip() for k in ("base_url", "username", "password") if isinstance(v := data.get(k), str)}
    if saved.get("password") and not saved["password"].startswith(OP_PREFIX):
        raise ConfigError(f"{path} may only hold a 1Password op:// reference as password, never the password itself")
    return saved


def save_settings(path: Path, base_url: str, username: str, password_ref: str | None = None) -> None:
    """Write the settings file (readable only by you), replacing it atomically. Nothing in it is secret."""
    if password_ref is not None and not password_ref.startswith(OP_PREFIX):
        raise ValueError("Only a 1Password op:// reference may be saved, never the password itself")
    where = "1Password" if password_ref else "the system keychain"
    text = (
        f"# Written by `probo-mcp setup`. Nothing secret: the password is in {where}.\n"
        f"base_url = {json.dumps(base_url)}\n"  # a JSON string is a valid TOML basic string
        f"username = {json.dumps(username)}\n"
    )
    if password_ref:
        text += f"password = {json.dumps(password_ref)}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        tmp.chmod(0o600)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def find_op(op_binary: str = "op") -> str | None:
    """The 1Password CLI, on ``PATH`` or where it is usually installed; None if it isn't."""
    return shutil.which(op_binary) or next(
        (path for path in OP_FALLBACK_LOCATIONS if op_binary == "op" and shutil.which(path)), None
    )


def resolve_secret(value: str, *, op_binary: str = "op") -> str:
    """Return ``value``, or the secret it references if it is a 1Password ``op://`` reference.

    This lets any config source (environment, ``.env``, a Claude Desktop extension's
    settings form) hold a reference instead of the secret itself. Resolution uses the
    1Password CLI, so the desktop app's biometric unlock applies.
    """
    if not value.startswith(OP_PREFIX):
        return value
    binary = find_op(op_binary)
    if binary is None:
        raise ConfigError(f"{value!r} is a 1Password reference, but the 1Password CLI ('op') is not installed")
    try:
        result = subprocess.run(  # fixed argv, no shell
            [binary, "read", "--no-newline", value],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as e:
        raise ConfigError(
            f"Timed out resolving {value!r} with the 1Password CLI (was the unlock prompt approved?)"
        ) from e
    if result.returncode != 0:
        raise ConfigError(f"1Password CLI could not read {value!r}: {result.stderr.strip()}")
    return result.stdout


def _normalise_base_url(raw: str) -> str:
    raw = raw.strip()
    if "://" not in raw:
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or not host.endswith(PROBO_DOMAIN)
        or not host[: -len(PROBO_DOMAIN)]
        or parsed.port is not None
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ConfigError(f"The ProBo site must be https://<association>.probo.dk, got {raw!r}")
    return f"https://{host}"


def _int(env: Mapping[str, str], key: str, default: int) -> int:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as e:
        raise ConfigError(f"{key} must be an integer, got {raw!r}") from e


def _password(env: Mapping[str, str], base_url: str, username: str, saved_ref: str | None = None) -> str:
    raw = env.get("PROBO_PASSWORD", "") or saved_ref or ""
    if raw.strip():
        if not raw.startswith(OP_PREFIX):
            logger.warning(
                "PROBO_PASSWORD holds the password in plain text, where other programs (and AI agents) can read it. "
                "Save it in the system keychain with `probo-mcp setup` and unset PROBO_PASSWORD."
            )
        return resolve_secret(raw)
    from . import credentials

    try:
        password = credentials.get_password(base_url, username)
    except credentials.CredentialError as e:
        raise ConfigError(str(e)) from e
    if not password:
        raise ConfigError(f"No ProBo password saved for {username}. {SETUP_HINT}")
    return password


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the server."""

    base_url: str
    username: str = field(repr=False)  # an e-mail address: kept out of logs too
    password: str = field(repr=False)  # never in reprs, logs or tracebacks
    download_dir: Path = field(default_factory=lambda: Path("~/Downloads/probo").expanduser())
    archive_dir: Path = field(default_factory=lambda: Path("~/Documents/probo").expanduser())
    max_document_chars: int = 50_000
    cache_seconds: int = 60
    confirm_download_mb: int = 10
    max_download_mb: int = 200

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        """Build settings from environment variables (``PROBO_*``)."""
        env = _filled(os.environ if env is None else env)
        saved = load_saved(config_path(env))
        raw_url = env.get("PROBO_BASE_URL", "").strip() or saved.get("base_url", "")
        raw_username = env.get("PROBO_USERNAME", "").strip() or saved.get("username", "")
        missing = [k for k, v in (("PROBO_BASE_URL", raw_url), ("PROBO_USERNAME", raw_username)) if not v]
        if missing:
            raise ConfigError(f"ProBo isn't set up yet (no {' or '.join(missing)}). {SETUP_HINT}")
        base_url = _normalise_base_url(raw_url)
        username = resolve_secret(raw_username)
        return cls(
            base_url=base_url,
            username=username,
            password=_password(env, base_url, username, saved.get("password")),
            download_dir=Path(env.get("PROBO_DOWNLOAD_DIR") or "~/Downloads/probo").expanduser(),
            archive_dir=Path(env.get("PROBO_ARCHIVE_DIR") or "~/Documents/probo").expanduser(),
            max_document_chars=_int(env, "PROBO_MAX_DOCUMENT_CHARS", 50_000),
            cache_seconds=_int(env, "PROBO_CACHE_SECONDS", 60),
            confirm_download_mb=_int(env, "PROBO_CONFIRM_DOWNLOAD_MB", 10),
            max_download_mb=_int(env, "PROBO_MAX_DOWNLOAD_MB", 200),
        )
