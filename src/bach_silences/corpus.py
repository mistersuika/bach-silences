"""The bundled chorales, and chorales read from a folder chosen by the user."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from importlib import resources

from .humdrum import Chorale, ScoreError, parse_kern

MAX_FILES = 1000
_BWV = re.compile(r"^BWV_(\d+)(?:\.(\d+))?([a-z]?)_FB\.musicxml\.krn$")


def label_for(filename: str) -> str:
    """A short label such as ``BWV 10.7a`` for a bundled file name."""
    m = _BWV.match(filename)
    if not m:
        return os.path.splitext(os.path.basename(filename))[0][:24]
    work, movement, variant = m.groups()
    return f"BWV {int(work)}" + (f".{int(movement)}" if movement else "") + variant


def _sort_key(filename: str):
    m = _BWV.match(filename)
    if not m:
        return (10**6, filename)
    work, movement, variant = m.groups()
    return (int(work), int(movement or 0), variant)


@lru_cache(maxsize=1)
def bundled_names() -> tuple[str, ...]:
    folder = resources.files(__package__).joinpath("chorales")
    names = [p.name for p in folder.iterdir() if p.name.endswith(".krn")]
    return tuple(sorted(names, key=_sort_key))


@lru_cache(maxsize=256)
def bundled(index: int) -> Chorale:
    """The bundled chorale at a 1-based position in BWV order."""
    names = bundled_names()
    if not 1 <= index <= len(names):
        raise IndexError(index)
    name = names[index - 1]
    text = resources.files(__package__).joinpath("chorales", name).read_text(encoding="utf-8", errors="replace")
    return parse_kern(text, key=label_for(name))


def find_bundled(label: str) -> int:
    """Position of a bundled chorale given a label such as ``BWV 8.6`` or ``8.6``."""
    wanted = label.strip().upper().replace("BWV", "").strip()
    for i, name in enumerate(bundled_names(), start=1):
        if label_for(name).upper().replace("BWV", "").strip() == wanted:
            return i
    raise KeyError(label)


def all_bundled() -> list[Chorale]:
    return [bundled(i) for i in range(1, len(bundled_names()) + 1)]


def read_folder(folder: str) -> tuple[list[Chorale], list[str]]:
    """Read every ``.krn`` file directly inside ``folder``; files that are not four-voice chorales are skipped."""
    chorales: list[Chorale] = []
    skipped: list[str] = []
    names = sorted(n for n in os.listdir(folder) if n.lower().endswith(".krn"))[:MAX_FILES]
    for name in names:
        path = os.path.join(folder, name)
        if not os.path.isfile(path) or os.path.islink(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read(600 * 1024)
            chorales.append(parse_kern(text, key=label_for(name)))
        except ScoreError:
            skipped.append(name)
    return chorales, skipped
