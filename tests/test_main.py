from collections.abc import Callable
from pathlib import Path

import pytest

from probo_mcp import __main__ as cli
from probo_mcp import __version__
from probo_mcp.config import load_saved, save_settings
from probo_mcp.onepassword import LoginItem


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"probo-mcp {__version__}"


def test_stdio_is_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from probo_mcp import server

    calls = []
    monkeypatch.setattr(server.mcp, "run", lambda *a, **kw: calls.append(a))
    cli.main([])
    assert calls == [("stdio",)]


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int, str | None]]:
    """Calls to `_serve_http` as (host, port, token), instead of starting a server."""
    calls: list[tuple[str, int, str | None]] = []
    monkeypatch.setattr(cli, "_serve_http", lambda host, port, token: calls.append((host, port, token)))
    monkeypatch.delenv("PROBO_HTTP_TOKEN", raising=False)
    return calls


def test_http_on_loopback_needs_no_token(served: list) -> None:
    cli.main(["--transport", "streamable-http", "--port", "9000"])
    cli.main(["--transport", "streamable-http", "--host", "::1"])
    assert served == [("127.0.0.1", 9000, None), ("::1", 8000, None)]


def test_fetch_history_runs_until_done(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from probo_mcp import archive, service
    from probo_mcp.models import HistoryEntry, HistoryResult

    batches = [
        HistoryResult(
            saved=[HistoryEntry(kind="news", id="a", title="Old post", saved_to="/x")], archive_dir="/x", remaining=1
        ),
        HistoryResult(
            saved=[HistoryEntry(kind="document", id="b", title="Minutes.pdf", saved_to="/y")],
            archive_dir="/x",
            remaining=0,
        ),
    ]
    sections_seen = []

    async def fake_fetch_history(svc, *, sections, max_items):
        sections_seen.append(tuple(sections))
        return batches.pop(0)

    class FakeService:
        async def aclose(self) -> None:
            pass

    monkeypatch.setattr(archive, "fetch_history", fake_fetch_history)
    monkeypatch.setattr(service.ProboService, "from_settings", classmethod(lambda cls, s: FakeService()))
    monkeypatch.setattr("probo_mcp.config.Settings.from_env", classmethod(lambda cls: object()))
    cli.main(["--fetch-history"])
    out = capsys.readouterr()
    assert "Old post" in out.out
    assert "Minutes.pdf" in out.out
    assert "Done: 0 left" in out.err
    assert sections_seen == [("news", "document"), ("news", "document")]


@pytest.mark.parametrize("argv", [["setup"], ["forget"], ["--set-password"]])
def test_setup_needs_a_real_terminal(
    argv: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # e.g. run by an agent, with no terminal
    with pytest.raises(SystemExit) as exit_info:
        cli.main(argv)
    assert exit_info.value.code == 2
    assert "your own terminal" in capsys.readouterr().err


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[str]]:
    """Pretend to be a terminal that answers ``input()`` with the given lines; returns the questions."""
    monkeypatch.setattr(cli, "_interactive", lambda: True)

    def answer(*lines: str) -> list[str]:
        questions: list[str] = []
        replies = iter(lines)

        def fake_input(question: str = "") -> str:
            questions.append(question)
            try:
                return next(replies)
            except StopIteration:
                raise EOFError from None  # out of answers: like pressing Ctrl-D

        monkeypatch.setattr("builtins.input", fake_input)
        return questions

    return answer


@pytest.fixture
def keychain(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    from probo_mcp import credentials

    store: dict[tuple[str, str], str] = {}
    monkeypatch.setattr(credentials, "set_password", lambda base, user: store.__setitem__((base, user), "pw"))
    monkeypatch.setattr(credentials, "get_password", lambda base, user: store.get((base, user)))
    monkeypatch.setattr(credentials, "delete_password", lambda base, user: store.pop((base, user), None) is not None)
    return store


def run(argv: list[str]) -> int:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(argv)
    return int(exit_info.value.code or 0)


def test_setup_saves_everything(
    terminal: Callable[..., list[str]], keychain: dict, no_real_settings: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal("2", "example.probo.dk", " me@example.com ", "n")  # typed login; don't check it
    assert run(["setup"]) == 0
    assert keychain == {("https://example.probo.dk", "me@example.com"): "pw"}
    assert load_saved(no_real_settings) == {"base_url": "https://example.probo.dk", "username": "me@example.com"}
    assert "claude mcp add probo -s user -- uvx" in capsys.readouterr().out


def test_setup_again_offers_the_saved_values(
    terminal: Callable[..., list[str]], keychain: dict, no_real_settings: Path
) -> None:
    save_settings(no_real_settings, "https://example.probo.dk", "me@example.com")
    questions = terminal("2", "", "", "n")  # keep both
    assert run(["setup"]) == 0
    assert "[https://example.probo.dk]" in questions[1]
    assert "[me@example.com]" in questions[2]
    assert load_saved(no_real_settings)["username"] == "me@example.com"


ITEM = LoginItem(
    id="itemid", title="ProBo", vault_id="vaultid", vault_name="Private", urls=("https://example.probo.dk/member/",)
)
OTHER = LoginItem(id="other", title="Bank", vault_id="vaultid", vault_name="Private", urls=("https://bank.example",))


@pytest.fixture
def one_password(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A fake 1Password with ITEM and OTHER; returns the references that were read."""
    from probo_mcp import config, onepassword

    read: list[str] = []
    monkeypatch.setattr(onepassword, "list_logins", lambda: [OTHER, ITEM])

    def resolve(value: str) -> str:
        read.append(value)
        return "me@example.com" if value.endswith("/username") else value

    monkeypatch.setattr(config, "resolve_secret", resolve)
    return read


def test_setup_finds_the_probo_item_in_1password(
    terminal: Callable[..., list[str]], keychain: dict, one_password: list[str], no_real_settings: Path
) -> None:
    questions = terminal("1", "", "", "n")  # 1Password; find it; use it; don't check
    assert run(["setup"]) == 0
    assert "me@example.com on https://example.probo.dk" in questions[-2]
    assert load_saved(no_real_settings) == {
        "base_url": "https://example.probo.dk",
        "username": "op://vaultid/itemid/username",
        "password": "op://vaultid/itemid/password",
    }
    assert one_password == ["op://vaultid/itemid/username"]  # never the password
    assert keychain == {}


def test_setup_takes_a_1password_item_by_name(
    terminal: Callable[..., list[str]], keychain: dict, one_password: list[str], no_real_settings: Path
) -> None:
    terminal("1", "probo", "y", "n")
    assert run(["setup"]) == 0
    assert load_saved(no_real_settings)["password"] == "op://vaultid/itemid/password"


def test_setup_asks_for_the_site_if_the_item_has_none(
    terminal: Callable[..., list[str]], keychain: dict, one_password: list[str], no_real_settings: Path
) -> None:
    terminal("1", "Bank", "example.probo.dk", "y", "n")
    assert run(["setup"]) == 0
    assert load_saved(no_real_settings)["base_url"] == "https://example.probo.dk"


def test_setup_with_an_unknown_1password_item(
    terminal: Callable[..., list[str]], keychain: dict, one_password: list[str], no_real_settings: Path
) -> None:
    terminal("1", "Nope")
    assert run(["setup"]) == 1
    assert not no_real_settings.exists()


def test_setup_refuses_other_sites(
    terminal: Callable[..., list[str]], keychain: dict, no_real_settings: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal("2", "https://evil.example")
    assert run(["setup"]) == 2
    assert "probo.dk" in capsys.readouterr().err
    assert keychain == {}
    assert not no_real_settings.exists()


def test_setup_checks_the_login(
    terminal: Callable[..., list[str]], keychain: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probo_mcp.client import LoginError, ProboClient

    async def wrong_password(self: ProboClient) -> None:
        raise LoginError("ProBo login failed.")

    monkeypatch.setattr(ProboClient, "check_login", wrong_password)
    terminal("2", "example.probo.dk", "me@example.com", "")
    assert run(["setup"]) == 1

    async def fine(self: ProboClient) -> None:
        pass

    monkeypatch.setattr(ProboClient, "check_login", fine)
    terminal("2", "example.probo.dk", "me@example.com", "y")
    assert run(["setup"]) == 0


def test_forget_removes_the_password_and_the_file(
    terminal: Callable[..., list[str]], keychain: dict, no_real_settings: Path
) -> None:
    terminal("2", "example.probo.dk", "me@example.com", "n")
    run(["setup"])
    assert run(["forget"]) == 0
    assert keychain == {}
    assert not no_real_settings.exists()


def test_forget_leaves_the_1password_item_alone(
    terminal: Callable[..., list[str]], keychain: dict, one_password: list[str], no_real_settings: Path
) -> None:
    terminal("1", "", "", "n")
    run(["setup"])
    keychain[("https://example.probo.dk", "me@example.com")] = "unrelated"
    assert run(["forget"]) == 0
    assert not no_real_settings.exists()
    assert keychain  # nothing deleted from the keychain


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "::", "example.com"])
def test_http_refuses_non_loopback_hosts(host: str, served: list) -> None:
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--transport", "streamable-http", "--host", host])
    assert exit_info.value.code == 2
    assert served == []


def test_remote_http_gets_a_random_token(served: list, capsys: pytest.CaptureFixture[str]) -> None:
    cli.main(["--transport", "streamable-http", "--host", "0.0.0.0", "--allow-remote"])
    cli.main(["--transport", "streamable-http", "--host", "0.0.0.0", "--allow-remote"])
    (_, _, first), (_, _, second) = served
    assert first
    assert second != first
    err = capsys.readouterr().err
    assert f"Authorization: Bearer {first}" in err
    assert "not encrypted" in err


def test_http_token_from_the_environment(served: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROBO_HTTP_TOKEN", "t" * 40)
    cli.main(["--transport", "streamable-http", "--host", "0.0.0.0", "--allow-remote"])
    cli.main(["--transport", "streamable-http"])  # also enforced on loopback when set
    assert [token for _, _, token in served] == ["t" * 40, "t" * 40]


def test_short_http_tokens_are_refused(served: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROBO_HTTP_TOKEN", "hunter2")
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["--transport", "streamable-http", "--host", "0.0.0.0", "--allow-remote"])
    assert exit_info.value.code == 2
    assert served == []


def test_setup_can_be_cancelled(
    terminal: Callable[..., list[str]], keychain: dict, no_real_settings: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal("2", "example.probo.dk")  # then Ctrl-D: input() raises EOFError
    assert run(["setup"]) == 1
    assert "Cancelled" in capsys.readouterr().err
    assert not no_real_settings.exists()
