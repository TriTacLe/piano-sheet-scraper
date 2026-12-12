from pathlib import Path

from .imslp import Imslp
from .mutopia import Mutopia


def all_sources(downloads: Path) -> dict:
    return {"mutopia": Mutopia(), "imslp": Imslp(downloads)}
