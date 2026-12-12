import json
import sqlite3
from collections import Counter
from pathlib import Path

from rapidfuzz import fuzz, process, utils

from .classify import matches
from .sources.base import Edition, Work

COLUMNS = (
    "source",
    "source_id",
    "composer",
    "title",
    "opus",
    "instrumentation",
    "category",
    "arrangement",
    "edition",
    "url",
    "data",
)
COLS = ", ".join(COLUMNS)
SCORE_CUTOFF = 60
SCHEMA = f"""
CREATE TABLE works (id INTEGER PRIMARY KEY, {", ".join(c + " TEXT" for c in COLUMNS)}, resolved INTEGER DEFAULT 0);
CREATE INDEX works_key ON works (source, source_id);
CREATE TABLE instrumentations (source TEXT, raw TEXT, count INTEGER, PRIMARY KEY (source, raw));
"""


def _insert(db: sqlite3.Connection, works: list[Work], resolved: int = 0) -> None:
    db.executemany(
        f"INSERT INTO works ({COLS}, resolved) VALUES ({', '.join('?' * len(COLUMNS))}, ?)",
        [
            (
                w.source,
                w.source_id,
                w.composer,
                w.title,
                w.opus,
                w.instrumentation,
                w.category,
                w.arrangement,
                w.edition,
                w.url,
                json.dumps(w.data),
                resolved,
            )
            for w in works
        ],
    )


def build(path: Path, sources) -> dict[str, int]:
    """Rebuild the index into a temp file and swap it in only if every source succeeded."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    try:
        db.executescript(SCHEMA)
        counts = {}
        for name, works in sources:
            batch = list(works)
            _insert(db, batch)
            raw = Counter(w.instrumentation for w in batch if w.instrumentation)
            db.executemany(
                "INSERT OR REPLACE INTO instrumentations VALUES (?, ?, ?)",
                [(name, r, c) for r, c in raw.items()],
            )
            counts[name] = len(batch)
        db.commit()
        if path.exists():
            # Keep what earlier resolves learned: arrangement rows and original categories.
            db.execute("ATTACH DATABASE ? AS old", (str(path),))
            db.execute(
                f"INSERT INTO works ({COLS}, resolved) SELECT {COLS}, resolved FROM old.works WHERE resolved = 1"
            )
            db.execute("""UPDATE works SET category = (
                SELECT o.category FROM old.works o WHERE o.source = works.source
                AND o.source_id = works.source_id AND o.arrangement = '')
                WHERE category IS NULL""")
            db.commit()
            db.execute("DETACH DATABASE old")
        db.close()
        tmp.replace(path)
    except BaseException:
        db.close()
        tmp.unlink(missing_ok=True)
        raise
    return counts


def add_resolved(path: Path, work: Work, editions: list[Edition]) -> None:
    db = sqlite3.connect(path)
    with db:
        original = next((e for e in editions if not e.arrangement), None)
        if original:
            db.execute(
                "UPDATE works SET category = ? WHERE source = ? AND source_id = ? AND arrangement = ''",
                (original.category, work.source, work.source_id),
            )
        db.execute(
            "DELETE FROM works WHERE source = ? AND source_id = ? AND resolved = 1",
            (work.source, work.source_id),
        )
        arrangements: dict[str, str | None] = {}
        for e in editions:
            if e.arrangement:
                arrangements.setdefault(e.arrangement, e.category)
        _insert(
            db,
            [
                Work(
                    source=work.source,
                    source_id=work.source_id,
                    composer=work.composer,
                    title=work.title,
                    opus=work.opus,
                    instrumentation=a,
                    category=c,
                    arrangement=a,
                    url=work.url,
                )
                for a, c in arrangements.items()
            ],
            resolved=1,
        )
    db.close()


def search(path: Path, query: str, want: str | None, limit: int = 20) -> list[Work]:
    db = sqlite3.connect(path)
    rows = db.execute(f"SELECT {COLS} FROM works").fetchall()
    db.close()
    works = [Work(*r[:-1], data=json.loads(r[-1])) for r in rows]
    works = [w for w in works if matches(w.category, want)]
    choices = {
        i: f"{w.composer} {w.title} {w.arrangement} {w.opus}"
        for i, w in enumerate(works)
    }
    hits = process.extract(
        query,
        choices,
        scorer=fuzz.WRatio,
        processor=utils.default_process,
        limit=limit * 3,
        score_cutoff=SCORE_CUTOFF,
    )

    def rank(hit):
        boost = 5 if want is None and works[hit[2]].category == "solo" else 0
        return hit[1] + boost

    return [works[h[2]] for h in sorted(hits, key=rank, reverse=True)[:limit]]
