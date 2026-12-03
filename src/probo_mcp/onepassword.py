"""Find the ProBo login in 1Password for ``probo-mcp setup``, without ever reading the password.

``op item list`` returns only metadata (title, id, vault, website URLs), never field values. The
username is read on its own. The password is only ever *referenced* (``op://<vault>/<item>/password``),
and the server resolves the reference when it logs in, so it never passes through setup.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any

from .config import PROBO_DOMAIN, ConfigError, _normalise_base_url, find_op


@dataclass(frozen=True)
class LoginItem:
    """A 1Password Login item: what ``op item list`` says about it, nothing secret."""

    id: str
    title: str
    vault_id: str
    vault_name: str
    urls: tuple[str, ...]

    def reference(self, field: str) -> str:
        """A secret reference by id, so it keeps working if the item or vault is renamed."""
        return f"op://{self.vault_id}/{self.id}/{field}"

    @property
    def probo_site(self) -> str | None:
        """The item's ProBo website, normalised, if it has one."""
        for url in self.urls:
            try:
                return _normalise_base_url(url)
            except ConfigError:
                continue
        return None


def list_logins(op_binary: str = "op") -> list[LoginItem]:
    """Every Login item you can see (1Password asks you to approve)."""
    binary = find_op(op_binary)
    if binary is None:
        raise ConfigError("The 1Password CLI ('op') is not installed")
    result = subprocess.run(  # fixed argv, no shell
        [binary, "item", "list", "--categories", "Login", "--format", "json"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise ConfigError(f"1Password CLI could not list your items: {result.stderr.strip()}")
    return parse_listing(json.loads(result.stdout or "[]"))


def parse_listing(listing: list[dict[str, Any]]) -> list[LoginItem]:
    """`LoginItem`s from ``op item list --format json`` output."""
    return [
        LoginItem(
            id=item["id"],
            title=item.get("title", ""),
            vault_id=item["vault"]["id"],
            vault_name=item["vault"].get("name", ""),
            urls=tuple(u["href"] for u in item.get("urls", []) if u.get("href")),
        )
        for item in listing
    ]


def find(items: list[LoginItem], query: str) -> LoginItem | None:
    """The item with this id, or the only one with this title (case-insensitive)."""
    query = query.strip()
    by_id = [i for i in items if i.id == query]
    by_title = [i for i in items if i.title.casefold() == query.casefold()]
    matches = by_id or by_title
    return matches[0] if len(matches) == 1 else None


def probo_logins(items: list[LoginItem]) -> list[LoginItem]:
    """Items whose website is a ProBo site (``*.probo.dk``)."""
    return [i for i in items if any(PROBO_DOMAIN in u for u in i.urls) and i.probo_site]
