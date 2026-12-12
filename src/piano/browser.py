import subprocess
import time
from pathlib import Path


def open_url(url: str) -> None:
    subprocess.Popen(
        ["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def snapshot(folder: Path) -> set[str]:
    return {p.name for p in folder.glob("*.pdf")}


def wait_for_download(
    folder: Path,
    before: set[str],
    timeout: float,
    poll: float = 1.0,
    clock=time.monotonic,
    sleep=time.sleep,
) -> Path | None:
    # Finished means non-empty, no .part/.crdownload sibling, and size unchanged across two polls.
    deadline = clock() + timeout
    sizes: dict[str, int] = {}
    while clock() < deadline:
        for p in folder.glob("*.pdf"):
            if p.name in before or any(
                (folder / f"{p.name}{ext}").exists() for ext in (".part", ".crdownload")
            ):
                continue
            size = p.stat().st_size
            if size > 0 and sizes.get(p.name) == size:
                return p
            sizes[p.name] = size
        sleep(poll)
    return None
