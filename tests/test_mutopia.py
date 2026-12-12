import io
import zipfile

from conftest import FakeHttp, fixture

from piano.sources.mutopia import LIST_URL, Mutopia, parse_table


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
