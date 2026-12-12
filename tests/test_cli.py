import pytest
from conftest import FakeHttp, fixture
from typer.testing import CliRunner

from piano import cli, index
from piano.sources.mutopia import Mutopia, parse_table

runner = CliRunner()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "DB", tmp_path / "index.db")
    monkeypatch.setattr(cli, "LIBRARY", tmp_path / "lib")
    monkeypatch.setattr(cli, "CACHE", tmp_path / "cache")
    return tmp_path


def test_get_without_index(env):
    result = runner.invoke(cli.app, ["get", "chopin"])
    assert result.exit_code == 1
    assert "piano sync" in result.output


def test_get_downloads_mutopia_pdf(env, monkeypatch):
    works = parse_table(fixture("mutopia_table_chopin.html").decode())
    index.build(cli.DB, [("mutopia", iter(works))])
    noct = next(w for w in works if w.opus == "Op. 9, No. 2")
    monkeypatch.setattr(cli, "_http", lambda: FakeHttp({noct.data["pdf"]: b"%PDF-1"}))
    monkeypatch.setattr(cli, "all_sources", lambda d: {"mutopia": Mutopia()})
    result = runner.invoke(cli.app, ["get", "chopin nocturne op 9 no 2"], input="1\n")
    assert result.exit_code == 0, result.output
    saved = list((env / "lib").rglob("*.pdf"))
    assert [p.name for p in saved] == [
        "Nocturne [score] [mutopia, G. Schirmer, New York, 1881].pdf"
    ]


def test_add(env):
    src = env / "x.pdf"
    src.write_bytes(b"%PDF")
    result = runner.invoke(
        cli.app,
        ["add", str(src), "--composer", "Satie, Erik", "--title", "Gnossienne 1"],
    )
    assert result.exit_code == 0, result.output
    assert (
        env / "lib" / "Satie" / "Gnossienne 1" / "Gnossienne 1 [score] [import].pdf"
    ).exists()


def test_sync_failure_keeps_index(env, monkeypatch):
    index.build(
        cli.DB,
        [("mutopia", iter(parse_table(fixture("mutopia_table_chopin.html").decode())))],
    )

    class Down:
        def sync(self, http):
            raise OSError("offline")
            yield

    monkeypatch.setattr(cli, "all_sources", lambda d: {"mutopia": Down()})
    result = runner.invoke(cli.app, ["sync"])
    assert result.exit_code == 1
    assert "keeping the old index" in result.output
    assert index.search(cli.DB, "nocturne", None)


def test_get_download_failure_is_clean(env, monkeypatch):
    works = parse_table(fixture("mutopia_table_chopin.html").decode())
    index.build(cli.DB, [("mutopia", iter(works))])

    class Offline:
        def get(self, url, max_age=None):
            raise OSError("offline")

    monkeypatch.setattr(cli, "_http", lambda: Offline())
    monkeypatch.setattr(cli, "all_sources", lambda d: {"mutopia": Mutopia()})
    result = runner.invoke(cli.app, ["get", "chopin nocturne op 9 no 2"], input="1\n")
    assert result.exit_code == 1
    assert "failed: offline" in result.output
    assert not isinstance(result.exception, OSError)
