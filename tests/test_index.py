import sqlite3

import pytest

from piano import index
from piano.sources.base import Edition, Work


def w(source, sid, composer, title, category, instrumentation=""):
    return Work(
        source=source,
        source_id=sid,
        composer=composer,
        title=title,
        category=category,
        instrumentation=instrumentation,
    )


WORKS = [
    w("mutopia", "1", "F. F. Chopin", "Nocturne Op. 9 No. 2", "solo", "Piano"),
    w(
        "mutopia",
        "2",
        "F. F. Chopin",
        "Nocturne Op. 9 No. 2 for cello",
        "with:cello",
        "Cello and Piano",
    ),
    w("mutopia", "3", "W. A. Mozart", "String Quartet", "other", "String Quartet"),
    w(
        "imslp",
        "Nocturnes, Op.9 (Chopin, Frédéric)",
        "Chopin, Frédéric",
        "Nocturnes",
        None,
    ),
]


def test_build_counts_and_instrumentations(tmp_path):
    db = tmp_path / "index.db"
    counts = index.build(db, [("mutopia", iter(WORKS[:3])), ("imslp", iter(WORKS[3:]))])
    assert counts == {"mutopia": 3, "imslp": 1}
    rows = (
        sqlite3.connect(db)
        .execute("SELECT raw FROM instrumentations ORDER BY raw")
        .fetchall()
    )
    assert [r[0] for r in rows] == ["Cello and Piano", "Piano", "String Quartet"]


def test_search_ranks_solo_first_and_hides_other(tmp_path):
    db = tmp_path / "index.db"
    index.build(db, [("all", iter(WORKS))])
    hits = index.search(db, "chopin nocturne", None)
    assert hits[0].source_id == "1"
    assert all(h.category != "other" for h in hits)


def test_search_filter_with_instrument(tmp_path):
    db = tmp_path / "index.db"
    index.build(db, [("all", iter(WORKS))])
    ids = [h.source_id for h in index.search(db, "chopin nocturne", "with:cello")]
    assert "2" in ids and "1" not in ids


def test_failed_build_keeps_old_index(tmp_path):
    db = tmp_path / "index.db"
    index.build(db, [("all", iter(WORKS))])

    def broken():
        yield WORKS[0]
        raise OSError("network down")

    with pytest.raises(OSError):
        index.build(db, [("all", broken())])
    assert len(index.search(db, "chopin", None)) == 3
    assert not db.with_suffix(".tmp").exists()


def test_resolved_arrangements_survive_rebuild(tmp_path):
    db = tmp_path / "index.db"
    index.build(db, [("all", iter(WORKS))])
    imslp = WORKS[3]
    index.add_resolved(
        db,
        imslp,
        [
            Edition("Mikuli", "", "solo", []),
            Edition("Horn", "Piano 4 Hands", "4hands", []),
        ],
    )
    index.build(db, [("all", iter(WORKS))])
    hits = index.search(db, "chopin nocturnes", "4hands")
    four = [h for h in hits if h.arrangement == "Piano 4 Hands"]
    assert len(four) == 1
    original = next(
        h
        for h in index.search(db, "chopin nocturnes", None)
        if h.source == "imslp" and not h.arrangement
    )
    assert original.category == "solo"


def test_search_without_match_returns_nothing(tmp_path):
    db = tmp_path / "index.db"
    index.build(db, [("all", iter(WORKS))])
    assert index.search(db, "zzxqv", None) == []
