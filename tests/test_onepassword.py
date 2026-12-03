import json
import stat
import sys
from pathlib import Path
from typing import Any

import pytest

from probo_mcp import onepassword
from probo_mcp.config import ConfigError
from probo_mcp.onepassword import LoginItem

posix_only = pytest.mark.skipif(sys.platform == "win32", reason="the fake op is a shell script")

LISTING: list[dict[str, Any]] = [
    {
        "id": "itemid",
        "title": "ProBo",
        "vault": {"id": "vaultid", "name": "Private"},
        "urls": [{"label": "website", "primary": True, "href": "https://example.probo.dk/member/login/"}],
    },
    {"id": "bank", "title": "Bank", "vault": {"id": "vaultid", "name": "Private"}, "urls": []},
    {"id": "dup1", "title": "Twin", "vault": {"id": "v", "name": "A"}},
    {"id": "dup2", "title": "Twin", "vault": {"id": "v", "name": "B"}},
    # Not a ProBo site, just a look-alike: never offered.
    {
        "id": "fake",
        "title": "Fake",
        "vault": {"id": "v", "name": "A"},
        "urls": [{"href": "https://probo.dk.evil.example"}],
    },
]


def install_fake_op(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str) -> Path:
    op = tmp_path / "op"
    op.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    op.chmod(op.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(onepassword, "find_op", lambda op_binary="op": str(op))
    return op


@posix_only
def test_lists_logins_from_metadata_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    args = tmp_path / "args"
    listing = tmp_path / "listing.json"
    listing.write_text(json.dumps(LISTING))
    install_fake_op(tmp_path, monkeypatch, f'echo "$@" > {args}; cat {listing}')
    items = onepassword.list_logins()
    assert args.read_text().strip() == "item list --categories Login --format json"  # no field values
    probo = onepassword.find(items, "itemid")
    assert probo == LoginItem("itemid", "ProBo", "vaultid", "Private", ("https://example.probo.dk/member/login/",))
    assert probo.probo_site == "https://example.probo.dk"
    assert probo.reference("password") == "op://vaultid/itemid/password"


@posix_only
def test_listing_failure_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    install_fake_op(tmp_path, monkeypatch, "echo 'not signed in' >&2; exit 1")
    with pytest.raises(ConfigError, match="not signed in"):
        onepassword.list_logins()


def test_missing_cli_is_explained() -> None:
    with pytest.raises(ConfigError, match="not installed"):
        onepassword.list_logins()  # conftest hides the real op


def items() -> list[LoginItem]:
    return onepassword.parse_listing(LISTING)


def test_find_by_id_or_unique_title() -> None:
    probo, bank, _, twin_b, _ = items()
    assert onepassword.find(items(), "bank") == bank
    assert onepassword.find(items(), "  probo ") == probo
    assert onepassword.find(items(), "Twin") is None  # ambiguous: use the id
    assert onepassword.find(items(), "dup2") == twin_b
    assert onepassword.find(items(), "nothing") is None


def test_only_real_probo_sites_are_offered() -> None:
    assert [i.id for i in onepassword.probo_logins(items())] == ["itemid"]
