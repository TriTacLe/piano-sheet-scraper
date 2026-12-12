import html
import io
import re
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from ..classify import classify
from ..net import MAX_BYTES
from .base import Dest, Edition, FileRef, Work

LIST_URL = (
    "https://www.mutopiaproject.org/cgibin/make-table.cgi?startat={}&searchingfor="
)
INFO_URL = "https://www.mutopiaproject.org/cgibin/piece-info.cgi?id={}"
DAY = 86400
BLOCK = re.compile(r'class="table-bordered result-table">(.*?)</table>', re.DOTALL)


def _text(cell: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()


def _link(links: list[str], pattern: str) -> str:
    return next(
        (
            h
            for h in links
            if re.search(pattern, h)
            and urlsplit(h).scheme == "https"
            and urlsplit(h).hostname in ("mutopiaproject.org", "www.mutopiaproject.org")
        ),
        "",
    )


def parse_table(page: str) -> list[Work]:
    works = []
    for block in BLOCK.findall(page):
        cells = [_text(c) for c in re.findall(r"<td>(.*?)</td>", block, re.DOTALL)]
        links = re.findall(r'href="([^"]+)"', block)
        piece = re.search(r"piece-info\.cgi\?id=(\d+)", block)
        pdf = _link(links, r"-a4(\.pdf|-pdfs\.zip)$")
        if not piece or len(cells) < 9 or not pdf:
            continue
        piece_id = piece.group(1)
        instrumentation = re.sub(r"^for\s+", "", cells[4])
        works.append(
            Work(
                source="mutopia",
                source_id=piece_id,
                composer=re.sub(r"^by\s+|\s*\([^)]*\)$", "", cells[1]),
                title=cells[0],
                opus=cells[2],
                instrumentation=instrumentation,
                category=classify(instrumentation),
                edition=cells[8],
                url=INFO_URL.format(piece_id),
                data={
                    "pdf": pdf,
                    "midi": _link(links, r"(\.mid|-mids\.zip)$"),
                },
            )
        )
    return works


def _unzip(data: bytes, dest: Dest, suffix: str) -> list[Path]:
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            if info.filename.lower().endswith(suffix):
                if info.file_size > MAX_BYTES:
                    raise ValueError(f"Zip member too large: {info.filename}")
                path = dest(Path(info.filename).stem, suffix)
                path.write_bytes(z.read(info))
                out.append(path)
    return out


class Mutopia:
    name = "mutopia"

    def sync(self, http):
        start = 0
        while True:
            page = http.get(LIST_URL.format(start), max_age=DAY).decode(
                "utf-8", "replace"
            )
            yield from parse_table(page)
            if "Next 10" not in page or not BLOCK.search(page):
                return
            start += 10

    def resolve(self, work: Work, http) -> list[Edition]:
        url = work.data["pdf"]
        ref = FileRef(
            url=url, name=url.rsplit("/", 1)[-1], description="Score", part="score"
        )
        return [
            Edition(
                label=work.edition, arrangement="", category=work.category, files=[ref]
            )
        ]

    def download(self, work, edition, http, dest, midi=False):
        urls = [f.url for f in edition.files]
        if midi and work.data.get("midi"):
            urls.append(work.data["midi"])
        out = []
        for url in urls:
            data = http.get(url)
            if url.endswith(".zip"):
                out += _unzip(data, dest, ".mid" if "-mids" in url else ".pdf")
            else:
                suffix = Path(url).suffix
                path = dest("score" if suffix == ".pdf" else "midi", suffix)
                path.write_bytes(data)
                out.append(path)
        return out
