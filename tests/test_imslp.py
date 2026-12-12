import json

import pytest
from conftest import FakeHttp, fixture

from piano.sources.base import DownloadTimeout, Work
from piano.sources.imslp import WORKLIST, Imslp, clean, parse_wikitext, parse_worklist


def wikitext(name):
    return json.loads(fixture(name))["parse"]["wikitext"]["*"]


def test_parse_worklist():
    works, more = parse_worklist(json.loads(fixture("imslp_worklist_0.json")))
    assert len(works) == 5 and more
    assert works[0].source_id == '"A" (Ferrari, Carlotta)'
    assert works[0].composer == "Ferrari, Carlotta"
    assert works[0].category is None


def test_sync_stops_when_no_more():
    http = FakeHttp(
        {
            WORKLIST.format(0): fixture("imslp_worklist_0.json"),
            WORKLIST.format(5): json.dumps(
                {"metadata": {"moreresultsavailable": False}}
            ).encode(),
        }
    )
    assert len(list(Imslp(downloads=None).sync(http))) == 5


def test_beethoven_op24_editions():
    instrumentation, editions = parse_wikitext(wikitext("imslp_beethoven_op24.json"))
    assert instrumentation == "violin, piano"
    original = [e for e in editions if not e.arrangement]
    assert all(e.category == "with:violin" for e in original)
    parts = next(e for e in original if len(e.files) == 3)
    assert [f.part for f in parts.files] == ["complete parts", "piano", "violin"]
    assert all(f.name.endswith(".pdf") for e in editions for f in e.files)
    four = [e for e in editions if e.category == "4hands"]
    assert [e.label for e in four] == ["Köhler", "Ulrich, Wittmann"]
    assert four[0].arrangement == "Piano 4 Hands"


def test_chopin_op9_original_is_solo():
    instrumentation, editions = parse_wikitext(wikitext("imslp_chopin_op9.json"))
    assert instrumentation == "piano"
    assert all(e.category == "solo" for e in editions if not e.arrangement)
    assert any(e.label == "Horn" and e.category == "4hands" for e in editions)


def test_clean_templates():
    assert (
        clean("{{LinkEd|Joseph|Joachim}} (1831-1907)") == "Joseph Joachim (1831-1907)"
    )
    assert clean("{{P|Mollo||Vienna|n.d.[1802]|1802||M. 1125}}") == "Mollo"
    assert clean("Clarinet Part (B{{flat}})") == "Clarinet Part (B)"


def test_download_opens_file_page_and_moves(tmp_path):
    downloads = tmp_path / "dl"
    downloads.mkdir()
    _, editions = parse_wikitext(wikitext("imslp_beethoven_op24.json"))
    edition = next(e for e in editions if len(e.files) == 3)
    opened = []

    def wait(folder, before, timeout):
        f = folder / f"got{len(opened)}.pdf"
        f.write_bytes(b"%PDF")
        return f

    src = Imslp(downloads, opener=opened.append, wait=wait)
    work = Work(
        source="imslp", source_id="x", composer="Beethoven, Ludwig van", title="t"
    )
    paths = src.download(
        work, edition, None, lambda part, suffix: tmp_path / f"{part}{suffix}"
    )
    assert opened[0] == "https://imslp.org/wiki/File:PMLP10431-Op.24_Parts.pdf"
    assert [p.name for p in paths] == ["complete parts.pdf", "piano.pdf", "violin.pdf"]
    assert not list(downloads.iterdir())


def test_download_timeout_raises_with_url(tmp_path):
    _, editions = parse_wikitext(wikitext("imslp_chopin_op9.json"))
    src = Imslp(tmp_path, opener=lambda u: None, wait=lambda *a: None)
    work = Work(source="imslp", source_id="x", composer="c", title="t")
    with pytest.raises(DownloadTimeout, match="imslp.org/wiki/File:"):
        src.download(work, editions[0], None, lambda p, s: tmp_path / f"{p}{s}")


def test_parse_worklist_skips_malformed_rows():
    data = json.loads(fixture("imslp_worklist_0.json"))
    data["bad1"] = {"intvals": {}}
    data["bad2"] = {"id": "x"}
    data["bad3"] = "junk"
    works, _ = parse_worklist(data)
    assert len(works) == 5
