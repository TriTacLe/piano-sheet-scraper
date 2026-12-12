from pathlib import Path
from typing import Annotated

import typer

from . import index, library, pdf, printer
from .classify import matches
from .net import Http
from .sources import all_sources
from .sources.base import DownloadTimeout, Work

app = typer.Typer(
    no_args_is_help=True, help="Find, download and print free sheet music."
)
DB = Path.home() / ".local/share/piano/index.db"
CACHE = Path.home() / ".cache/piano"
LIBRARY = Path.home() / "Music/sheets"
DOWNLOADS = Path.home() / "Downloads"


def _http() -> Http:
    return Http(CACHE / "http")


def _choose(n: int) -> int:
    choice = typer.prompt("Number", type=int, default=1)
    if not 1 <= choice <= n:
        typer.echo(f"Pick a number from 1 to {n}.", err=True)
        raise typer.Exit(1)
    return choice - 1


def _title(work: Work) -> str:
    return f"{work.title} ({work.arrangement})" if work.arrangement else work.title


@app.command()
def sync():
    """Refresh the local index from all sources."""
    http = _http()
    try:
        counts = index.build(
            DB, [(name, src.sync(http)) for name, src in all_sources(DOWNLOADS).items()]
        )
    except (OSError, ValueError) as e:
        typer.echo(f"Sync failed, keeping the old index: {e}", err=True)
        raise typer.Exit(1) from e
    for name, count in counts.items():
        typer.echo(f"{name}: {count} works")


@app.command()
def get(
    query: str,
    four_hands: Annotated[
        bool, typer.Option("--4hands", help="Piano 4 hands only.")
    ] = False,
    two_pianos: Annotated[
        bool, typer.Option("--2pianos", help="Two pianos only.")
    ] = False,
    with_: Annotated[
        str | None, typer.Option("--with", help="Piano with this instrument.")
    ] = None,
    midi: Annotated[
        bool, typer.Option("--midi", help="Also fetch MIDI (Mutopia).")
    ] = False,
    print_: Annotated[
        bool, typer.Option("--print", help="Print after download.")
    ] = False,
):
    """Search the index and download a piece."""
    if not DB.exists():
        typer.echo("No index yet. Run: piano sync", err=True)
        raise typer.Exit(1)
    want = (
        "4hands"
        if four_hands
        else "2pianos"
        if two_pianos
        else f"with:{with_.lower()}"
        if with_
        else None
    )
    works = index.search(DB, query, want)
    if not works:
        typer.echo("No matches.", err=True)
        raise typer.Exit(1)
    for i, w in enumerate(works, 1):
        kind = w.instrumentation or w.category or "instrumentation unknown"
        typer.echo(
            f"{i:>2}. [{w.source}] {w.composer}: {_title(w)}  {w.edition}  ({kind})"
        )
    work = works[_choose(len(works))]

    src = all_sources(DOWNLOADS)[work.source]
    http = _http()
    try:
        editions = src.resolve(work, http)
    except (OSError, ValueError) as e:
        typer.echo(f"Could not look up editions: {e}", err=True)
        raise typer.Exit(1) from e
    index.add_resolved(DB, work, editions)
    if work.arrangement or want is None:
        editions = [e for e in editions if e.arrangement == work.arrangement]
    else:
        editions = [e for e in editions if matches(e.category, want)]
    if not editions:
        typer.echo("No matching PDF editions for this work.", err=True)
        raise typer.Exit(1)
    if len(editions) > 1:
        for i, e in enumerate(editions, 1):
            files = ", ".join(f.description or f.name for f in e.files)
            typer.echo(
                f"{i:>2}. {e.label or 'no editor listed'} [{e.arrangement or 'original'}]: {files}"
            )
        edition = editions[_choose(len(editions))]
    else:
        edition = editions[0]

    title = (
        f"{work.title} ({edition.arrangement})" if edition.arrangement else work.title
    )
    source_label = f"{work.source}, {edition.label}" if edition.label else work.source

    def dest(part: str, suffix: str) -> Path:
        return library.target(LIBRARY, work.composer, title, part, source_label, suffix)

    try:
        paths = src.download(work, edition, http, dest, midi=midi)
    except DownloadTimeout as e:
        typer.echo(f"No download arrived in time. Get it here: {e}", err=True)
        raise typer.Exit(1) from e
    except (OSError, ValueError) as e:
        typer.echo(f"Download failed: {e}", err=True)
        raise typer.Exit(1) from e
    for p in paths:
        typer.echo(f"Saved {p}")
    if print_:
        for p in paths:
            if p.suffix == ".pdf":
                _print(
                    p,
                    twoup=False,
                    duplex=False,
                    copies=1,
                    four_hands=edition.category == "4hands",
                )


def _print(
    file: Path, twoup: bool, duplex: bool, copies: int, four_hands: bool
) -> None:
    out = CACHE / "print" / file.name
    out.parent.mkdir(parents=True, exist_ok=True)
    pdf.prepare(file, out, twoup=twoup, fourhands=four_hands)
    try:
        typer.echo(printer.send(out, copies=copies, duplex=duplex, twoup=twoup))
    except printer.PrintError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e


@app.command("print")
def print_cmd(
    file: Path,
    twoup: Annotated[
        bool, typer.Option("--2up", help="Two pages per landscape sheet.")
    ] = False,
    duplex: Annotated[bool, typer.Option("--duplex", help="Print both sides.")] = False,
    copies: Annotated[int, typer.Option("--copies", min=1)] = 1,
    four_hands: Annotated[
        bool,
        typer.Option("--4hands", help="Keep secondo/primo spreads together in 2-up."),
    ] = False,
):
    """Crop margins, scale to A4 and send to the printer."""
    if not file.is_file():
        typer.echo(f"No such file: {file}", err=True)
        raise typer.Exit(1)
    _print(file, twoup, duplex, copies, four_hands)


@app.command()
def add(
    pdf_file: Path,
    composer: Annotated[str, typer.Option(help="For example 'Satie, Erik'.")],
    title: Annotated[str, typer.Option()],
    part: Annotated[str, typer.Option()] = "score",
):
    """Import any PDF (MuseScore, purchased, scanned) into the library."""
    if not pdf_file.is_file():
        typer.echo(f"No such file: {pdf_file}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Saved {library.add(LIBRARY, pdf_file, composer, title, part)}")
