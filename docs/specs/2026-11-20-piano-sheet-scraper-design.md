# piano-sheet-scraper design

Approved 2026-11-20. Python CLI `piano` that finds free, legal sheet music, downloads it, cleans it up and prints it. Supports piano solo, piano 4 hands, 2 pianos and piano with another instrument.

## Constraints

- No MuseScore downloading. Its public API is closed, so MuseScore PDFs only enter through `piano add`.
- No scripting around the IMSLP bot check. A direct request for an IMSLP PDF or `File:` page redirects to `/friendlytest.html`. The tool opens the page in the browser and the user clicks download.
- Generic User-Agent `piano-sheet-scraper/0.1 (+https://github.com/TriTacLe/piano-sheet-scraper)`, on-disk HTTP cache, at most one request per second during sync.
- No live network in tests.

## Stack

Python 3.12, `uv`, `typer`, `rapidfuzz`, `pikepdf`, `pypdfium2` (renders pages to find the ink bounding box, which pikepdf cannot do), stdlib `sqlite3`, `urllib`, `zipfile`.

## Sources

### Mutopia

The listing script `https://www.mutopiaproject.org/cgibin/make-table.cgi?startat=N&searchingfor=` returns all pieces, 10 per page, with a `Next 10` link while more remain (fewer than 2200 pieces in total, so about 220 requests). Each piece is a `table.result-table` with title, `by <Composer> (dates)`, opus, `for <instrumentation>`, style, source, licence, and direct links to `-a4.pdf` and `.mid`. Multi-part pieces link `-a4-pdfs.zip` and `-mids.zip` instead. This replaces walking the `ftp/` tree, which would cost about 6000 requests.

The instrumentation string is free text (`Piano`, `String Quartet: Two Violins, Viola, 'Cello`, ...). Every distinct value is stored during sync and unmapped ones are printed, so the classifier can be extended from real data.

Download: the A4 PDF, or every PDF inside the A4 zip. `.mid` with `--midi`.

### IMSLP

Sync pages the works list `https://imslp.org/imslpscripts/API.ISCR.php?account=worklist/disclaimer=accepted/sort=id/type=2/start=N/retformat=json` (1000 per page, `metadata.moreresultsavailable` tells when to stop). Each entry gives page id, composer, work title, permlink. Instrumentation is unknown at sync.

Resolve fetches `https://imslp.org/api.php?action=parse&prop=wikitext&redirects=1&format=json&page=<id>`. Parsing:

- `|Instrumentation=` in the WORK INFO part gives the original instrumentation.
- Only the part between `*****FILES*****` and `*****WORK INFO*****` is scanned for files.
- A heading `For <instrumentation> (<arranger>)` (optionally prefixed `*`) starts an arrangement. A level-3 heading returns to the original work.
- Each `{{#fte:imslpfile}}` block is one edition: `File Name N`, `File Description N`, `Editor`, `Publisher Information`. Only `.pdf` names are kept.

Each (work, arrangement) becomes its own entry and is cached in the index, so arrangements show up as separate search results after the first resolve.

Download: for a chosen edition, every PDF in that block (for chamber works this is score plus parts). For each file, open `https://imslp.org/wiki/File:<name>` with `xdg-open`, watch `~/Downloads` for a new finished `.pdf` for up to 120 s, move it into the library. On timeout print the URL and exit 1.

### OpenScore

Not in v1.

## Commands

- `piano sync` refreshes all sources into `~/.local/share/piano/index.db`. Writes a temp file and swaps it in only on success, so a network failure keeps the old index.
- `piano get <query> [--4hands] [--2pianos] [--with <instrument>] [--midi] [--print]` fuzzy-searches the index and shows a numbered list (source, composer, title, edition, instrumentation). With no filter, piano solo ranks first. IMSLP works not yet resolved have unknown instrumentation and pass filters; filters apply again to their editions after resolve.
- `piano print <file> [--2up] [--duplex] [--copies N] [--4hands]` crops white margins, scales to A4, sends to `lp`. With `--4hands` (set automatically by `get --print` for 4-hands editions) PDF page 1 is treated as a right-hand page, so in 2-up each sheet holds a secondo/primo spread. If `lp` is missing, say CUPS is not installed and print the prepared PDF path. If no printer is configured, show `lpstat -p -d`.
- `piano add <pdf> --composer --title [--part]` imports any PDF.

## Library

`~/Music/sheets/<Composer>/<Title>/<Title> [<part>] [<source>].pdf`. The filesystem is the library. The composer folder is the surname only, because Mutopia writes `F. F. Chopin` and IMSLP `Chopin, Frédéric`.

## Modules

`sources/base.py` (Work, Edition, FileRef, Source protocol), `sources/mutopia.py`, `sources/imslp.py`, `sources/__init__.py` (registry), `net.py` (named so it cannot be confused with stdlib `http`), `classify.py`, `index.py`, `library.py`, `browser.py` (open and watch Downloads), `pdf.py`, `printer.py`, `cli.py`.

## Tests

Recorded fixtures in `tests/fixtures/`: Mutopia listing pages (Chopin, Mozart string quartets with zips, an empty page past the end), IMSLP works list page (trimmed to five entries), wikitext for Beethoven Op.24 and Chopin Op.9. PDF tests use small PDFs generated in the test.

## Out of scope for v1

Practice log, MIDI analysis, phone or web UI, playback.
