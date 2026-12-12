import io
import zipfile

import pytest
from conftest import FakeHttp, fixture

from piano.sources.mutopia import LIST_URL, Mutopia, _unzip, parse_table


def test_parse_chopin_page():
    works = parse_table(fixture("mutopia_table_chopin.html").decode())
    assert len(works) == 10
    noct = next(w for w in works if w.opus == "Op. 9, No. 2")
    assert noct.title == "Nocturne"
    assert noct.composer == "F. F. Chopin"
    assert noct.instrumentation == "Piano"
    assert noct.category == "solo"
    assert noct.source_id == "1590"
    assert noct.data["pdf"].endswith("chopin_nocturne_op9_n2-a4.pdf")
    assert noct.data["midi"].endswith("chopin_nocturne_op9_n2.mid")


def test_parse_multipart_zip_links():
    works = parse_table(fixture("mutopia_table_mozstrq.html").decode())
    assert works[0].data["pdf"].endswith("k387-a4-pdfs.zip")
    assert works[0].category == "other"


def test_sync_pages_until_no_next():
    http = FakeHttp(
        {
            LIST_URL.format(0): fixture("mutopia_table_chopin.html"),
            LIST_URL.format(10): fixture("mutopia_table_empty.html"),
        }
    )
    assert len(list(Mutopia().sync(http))) == 10
    assert len(http.calls) == 2


def test_download_pdf_and_midi(tmp_path):
    work = parse_table(fixture("mutopia_table_chopin.html").decode())[2]
    http = FakeHttp({work.data["pdf"]: b"%PDF-1", work.data["midi"]: b"MThd"})
    src = Mutopia()
    [edition] = src.resolve(work, http)
    paths = src.download(
        work,
        edition,
        http,
        lambda part, suffix: tmp_path / f"{part}{suffix}",
        midi=True,
    )
    assert [p.name for p in paths] == ["score.pdf", "midi.mid"]
    assert paths[0].read_bytes() == b"%PDF-1"


def test_download_zip_extracts_pdfs_without_paths(tmp_path):
    work = parse_table(fixture("mutopia_table_mozstrq.html").decode())[0]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../evil/k387-violin1.pdf", b"%PDF-v1")
        z.writestr("k387-cello.pdf", b"%PDF-vc")
        z.writestr("readme.txt", b"x")
    http = FakeHttp({work.data["pdf"]: buf.getvalue()})
    src = Mutopia()
    [edition] = src.resolve(work, http)
    paths = src.download(
        work, edition, http, lambda part, suffix: tmp_path / f"{part}{suffix}"
    )
    assert sorted(p.name for p in paths) == ["k387-cello.pdf", "k387-violin1.pdf"]
    assert all(p.parent == tmp_path for p in paths)


def test_parse_skips_row_without_a4_pdf():
    page = fixture("mutopia_table_chopin.html").decode()
    page = page.replace("10-02-i-a4.pdf", "10-02-i-a4.ps")
    works = parse_table(page)
    assert len(works) == 9
    assert "508" not in [w.source_id for w in works]
    assert all(w.data["pdf"] for w in works)


def test_parse_skips_malformed_rows():
    page = fixture("mutopia_table_chopin.html").decode()
    page = page.replace("piece-info.cgi?id=508", "piece-info.cgi")
    pdf = "https://www.mutopiaproject.org/ftp/x/x-a4.pdf"
    short = f'<a href="piece-info.cgi?id=1"></a><a href="{pdf}"></a><td>x</td>'
    page += f'<table class="table-bordered result-table">{short}</table>'
    assert len(parse_table(page)) == 9


def test_link_rejects_foreign_hosts_and_schemes():
    page = fixture("mutopia_table_chopin.html").decode()
    page = page.replace(
        "https://www.mutopiaproject.org/ftp/ChopinFF/O10/10-02-i/10-02-i-a4.pdf",
        "file:///etc/10-02-i-a4.pdf",
    ).replace(
        "https://www.mutopiaproject.org/ftp/ChopinFF/O10/chp-10-01/chp-10-01-a4.pdf",
        "https://evil.example/chp-10-01-a4.pdf",
    )
    ids = [w.source_id for w in parse_table(page)]
    assert "508" not in ids and "914" not in ids


def test_sync_stops_on_empty_page():
    empty = fixture("mutopia_table_empty.html").decode() + "Next 10"
    http = FakeHttp({LIST_URL.format(0): empty.encode()})
    assert list(Mutopia().sync(http)) == []
    assert len(http.calls) == 1


def test_unzip_rejects_oversized_member(tmp_path, monkeypatch):
    monkeypatch.setattr("piano.sources.mutopia.MAX_BYTES", 4)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("big.pdf", b"%PDF-too-big")
    with pytest.raises(ValueError, match="too large"):
        _unzip(buf.getvalue(), lambda p, s: tmp_path / f"{p}{s}", ".pdf")
    assert not list(tmp_path.iterdir())
