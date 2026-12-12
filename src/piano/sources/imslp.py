import json
import re
import shutil
import urllib.parse
from pathlib import Path

from .. import browser
from ..classify import classify
from .base import DownloadTimeout, Edition, FileRef, Work

WORKLIST = (
    "https://imslp.org/imslpscripts/API.ISCR.php?account=worklist/disclaimer=accepted"
    "/sort=id/type=2/start={}/retformat=json"
)
PARSE = "https://imslp.org/api.php?action=parse&prop=wikitext&redirects=1&format=json&page={}"
FILE_PAGE = "https://imslp.org/wiki/File:{}"
DAY = 86400
HEADING = re.compile(r"^(=+)\s*(.*?)\s*\1$")
FOR = re.compile(r"^\*?For (.+?)(?: \(([^)]*)\))?$")
FIELD = re.compile(r"^\|([^=]+)=(.*)$")


def parse_worklist(data: dict) -> tuple[list[Work], bool]:
    works = [
        Work(
            source="imslp",
            source_id=e["id"],
            composer=e["intvals"].get("composer", ""),
            title=e["intvals"].get("worktitle", ""),
            url=e.get("permlink", ""),
        )
        for key, e in data.items()
        if key != "metadata"
        and isinstance(e, dict)
        and isinstance(e.get("id"), str)
        and isinstance(e.get("intvals"), dict)
    ]
    return works, bool(data.get("metadata", {}).get("moreresultsavailable"))


def clean(text: str) -> str:
    text = re.sub(r"\{\{LinkEd\|([^|}]*)\|([^|}]*)[^}]*\}\}", r"\1 \2", text)
    text = re.sub(r"\{\{P\|([^|}]*)[^}]*\}\}", r"\1", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    while True:
        stripped = re.sub(r"\{\{[^{}]*\}\}", "", text)
        if stripped == text:
            break
        text = stripped
    text = re.sub(r"<br\s*/?>", "; ", text).replace("''", "")
    return re.sub(r"\s+", " ", text).strip(" ;")


def part_name(description: str) -> str:
    d = description.lower()
    if d.startswith("complete score"):
        return "score"
    m = re.match(r"(.+?) part\b", d)
    if m:
        return m.group(1)
    return re.sub(r"[^\w .,()-]+", "", d)[:40] or "score"


def _edition(
    lines: list[str], arr: tuple[str, str] | None, instrumentation: str
) -> Edition | None:
    fields = {}
    for line in lines:
        m = FIELD.match(line)
        if m:
            fields[m.group(1).strip()] = m.group(2).strip()
    refs = []
    for key, name in fields.items():
        n = re.fullmatch(r"File Name (\d+)", key)
        if n and name.lower().endswith(".pdf"):
            desc = clean(fields.get(f"File Description {n.group(1)}", ""))
            url = FILE_PAGE.format(urllib.parse.quote(name.replace(" ", "_")))
            refs.append(
                FileRef(url=url, name=name, description=desc, part=part_name(desc))
            )
    if not refs:
        return None
    instr, arranger = arr if arr else (instrumentation, "")
    label = (
        arranger
        or clean(fields.get("Editor", ""))
        or clean(fields.get("Publisher Information", ""))
    )
    return Edition(
        label=label,
        arrangement=arr[0] if arr else "",
        category=classify(instr),
        files=refs,
    )


def parse_wikitext(wikitext: str) -> tuple[str, list[Edition]]:
    m = re.search(r"^\|Instrumentation=(.*)$", wikitext, re.MULTILINE)
    instrumentation = m.group(1).strip() if m else ""
    files = wikitext.split("*****FILES*****", 1)[-1].split("*****WORK INFO*****", 1)[0]
    editions: list[Edition] = []
    arr: tuple[str, str] | None = None
    in_arrangements = False
    block: list[str] | None = None
    for line in files.splitlines():
        s = line.strip()
        if block is not None:
            if s == "}}":
                ed = _edition(block, arr, instrumentation)
                if ed:
                    editions.append(ed)
                block = None
            else:
                block.append(s)
            continue
        if s.startswith("{{#fte:imslpfile"):
            block = []
            continue
        h = HEADING.match(s)
        if not h:
            continue
        level, title = len(h.group(1)), h.group(2)
        f = FOR.match(title)
        if f:
            arr = (f.group(1), f.group(2) or "")
        elif level <= 3:
            in_arrangements = "arrangement" in title.lower()
            arr = None
        else:
            # A sub-heading inside the arrangements section without "For ..." is an unnamed arrangement.
            arr = ("unknown", "") if in_arrangements else None
    return instrumentation, editions


class Imslp:
    name = "imslp"

    def __init__(
        self,
        downloads: Path,
        timeout: float = 120.0,
        opener=browser.open_url,
        wait=browser.wait_for_download,
    ):
        self.downloads = downloads
        self.timeout = timeout
        self.opener = opener
        self.wait = wait

    def sync(self, http):
        start = 0
        while True:
            works, more = parse_worklist(
                json.loads(http.get(WORKLIST.format(start), max_age=DAY))
            )
            yield from works
            if not more or not works:
                return
            start += len(works)

    def resolve(self, work: Work, http) -> list[Edition]:
        data = json.loads(
            http.get(PARSE.format(urllib.parse.quote(work.source_id)), max_age=30 * DAY)
        )
        if "parse" not in data:
            return []
        return parse_wikitext(data["parse"]["wikitext"]["*"])[1]

    def download(self, work, edition, http, dest, midi=False):
        out = []
        for ref in edition.files:
            before = browser.snapshot(self.downloads)
            print(
                f"Opening {ref.url}\nClick the download button for: {ref.description}"
            )
            self.opener(ref.url)
            got = self.wait(self.downloads, before, self.timeout)
            if got is None:
                raise DownloadTimeout(ref.url)
            path = dest(ref.part, ".pdf")
            shutil.move(got, path)
            out.append(path)
        return out
