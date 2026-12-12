import hashlib
import os
import tempfile
import time
import urllib.request
from pathlib import Path

USER_AGENT = (
    "piano-sheet-scraper/0.1 (+https://github.com/TriTacLe/piano-sheet-scraper)"
)
MAX_BYTES = 200 * 1024 * 1024


def _urlopen(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"Response too large: {url}")
    return data


class Http:
    def __init__(
        self,
        cache_dir: Path,
        min_interval: float = 1.0,
        fetch=_urlopen,
        clock=time.monotonic,
        sleep=time.sleep,
    ):
        self.cache_dir = cache_dir
        self.min_interval = min_interval
        self.fetch = fetch
        self.clock = clock
        self.sleep = sleep
        self._last: float | None = None

    def get(self, url: str, max_age: float | None = None) -> bytes:
        path = self.cache_dir / hashlib.sha256(url.encode()).hexdigest()
        if (
            max_age is not None
            and path.exists()
            and time.time() - path.stat().st_mtime < max_age
        ):
            return path.read_bytes()
        if self._last is not None:
            wait = self.min_interval - (self.clock() - self._last)
            if wait > 0:
                self.sleep(wait)
        data = self.fetch(url)
        self._last = self.clock()
        if max_age is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.cache_dir)
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                os.replace(tmp, path)
            except BaseException:
                os.unlink(tmp)
                raise
        return data
