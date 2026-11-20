# piano-sheet-scraper

A command line tool, `piano`, that finds free and legal sheet music, downloads it into a folder library and prints it with the margins trimmed. It covers piano solo, piano 4 hands, two pianos and piano with another instrument.

Sources:

- [Mutopia Project](https://www.mutopiaproject.org): public domain and Creative Commons engravings. Downloads are fully automatic.
- [IMSLP](https://imslp.org): public domain scans. Search works offline, but IMSLP blocks scripted PDF downloads, so `piano` opens the file page in your browser and waits for you to click download. It then picks the file up from `~/Downloads`.

MuseScore scores and anything else you own come in through `piano add`.

## Install

Needs [uv](https://docs.astral.sh/uv/) and, for printing, CUPS (`lp`).

```sh
uv tool install .
```

## Use

```sh
piano sync                                   # build the local index (about 10 minutes the first time)
piano get "chopin nocturne op 9 no 2"        # pick a number, the PDF lands in the library
piano get "beethoven spring sonata" --with violin
piano get "brahms hungarian dance" --4hands --print
piano print "~/Music/sheets/Chopin/Nocturne/Nocturne [score] [mutopia].pdf" --2up --duplex
piano add score.pdf --composer "Satie, Erik" --title "Gymnopedie 1"
```

`get` options: `--4hands`, `--2pianos`, `--with <instrument>`, `--midi` (Mutopia only), `--print`. Without a filter, piano solo ranks first. IMSLP arrangements show up as their own search results once a work has been opened.

`print` options: `--2up` (two pages per landscape A4), `--duplex`, `--copies N`, `--4hands` (treat page 1 as a right-hand page so secondo and primo share a 2-up sheet). If CUPS is missing, `print` says so and leaves the prepared PDF in `~/.cache/piano/print/`.

## Files

- Library: `~/Music/sheets/<Composer surname>/<Title>/<Title> [<part>] [<source>].pdf`
- Index: `~/.local/share/piano/index.db`. A failed `sync` keeps the previous index.
- HTTP cache: `~/.cache/piano/http`

## Development

```sh
uv sync
uv run pytest
uv run ruff check
```

Tests use recorded fixtures in `tests/fixtures/` and never touch the network.
