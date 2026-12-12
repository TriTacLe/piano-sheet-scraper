from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class Work:
    source: str
    source_id: str
    composer: str
    title: str
    opus: str = ""
    instrumentation: str = ""
    category: str | None = None
    arrangement: str = ""
    edition: str = ""
    url: str = ""
    data: dict = field(default_factory=dict)


@dataclass
class FileRef:
    url: str
    name: str
    description: str
    part: str


@dataclass
class Edition:
    label: str
    arrangement: str
    category: str | None
    files: list[FileRef]


Dest = Callable[[str, str], Path]


class DownloadTimeout(Exception):
    pass


class Source(Protocol):
    name: str

    def sync(self, http) -> Iterator[Work]: ...

    def resolve(self, work: Work, http) -> list[Edition]: ...

    def download(
        self, work: Work, edition: Edition, http, dest: Dest, midi: bool = False
    ) -> list[Path]: ...
