import re
import shutil
from pathlib import Path


def surname(composer: str) -> str:
    c = composer.strip()
    if not c:
        return "Unknown"
    return c.split(",")[0].strip() if "," in c else c.split()[-1]


def _safe(s: str, limit: int = 80) -> str:
    s = re.sub(r'[/\\:*?"<>|\x00-\x1f]', "_", s).strip(" .")
    # Cap in UTF-8 bytes since filenames are limited to 255 bytes, not chars.
    return s.encode()[:limit].decode(errors="ignore") or "Untitled"


def target(
    root: Path, composer: str, title: str, part: str, source: str, suffix: str = ".pdf"
) -> Path:
    folder = root / _safe(surname(composer)) / _safe(title)
    folder.mkdir(parents=True, exist_ok=True)
    base = f"{_safe(title)} [{_safe(part)}] [{_safe(source, 60)}]"
    path = folder / f"{base}{suffix}"
    n = 2
    while path.exists():
        path = folder / f"{base} ({n}){suffix}"
        n += 1
    return path


def add(root: Path, src: Path, composer: str, title: str, part: str = "score") -> Path:
    path = target(root, composer, title, part, "import", src.suffix or ".pdf")
    shutil.copy2(src, path)
    return path
