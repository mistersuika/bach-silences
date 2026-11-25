"""A small, strict reader for four-voice chorales in the Humdrum **kern format.

Only what a four-part chorale needs is understood: notes, rests, ties,
fermatas and barlines. Spine splits and joins are refused rather than guessed.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from fractions import Fraction

from . import VOICES

MAX_BYTES = 512 * 1024
MAX_LINE = 1024
MAX_EVENTS = 4000
MAX_LENGTH = Fraction(4000)

_TOKEN = re.compile(r"^[\[(]?(?P<dur>\d{1,2})(?P<dots>\.{0,3})(?:(?P<pitch>[a-gA-G]{1,5})(?P<acc>[#\-n]{0,2})|(?P<rest>r))")
_STEP = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_EXCLUDED_INSTRUMENTS = ("continuo", "organ", "orgel", "contrabass", "violone", "cembalo")


class ScoreError(ValueError):
    """The file is not a four-voice chorale this reader understands."""


@dataclass(frozen=True)
class Event:
    """A note (``pitch`` is a MIDI number) or a rest (``pitch`` is None), in quarter notes."""

    start: Fraction
    end: Fraction
    pitch: int | None
    fermata: bool = False

    @property
    def is_rest(self) -> bool:
        return self.pitch is None


@dataclass
class Chorale:
    key: str
    title: str
    meter: str
    voices: dict[str, list[Event]] = field(default_factory=dict)

    @property
    def length(self) -> Fraction:
        return max((ev[-1].end for ev in self.voices.values() if ev), default=Fraction(0))

    def pitch_range(self) -> tuple[int, int]:
        pitches = [e.pitch for ev in self.voices.values() for e in ev if e.pitch is not None]
        if not pitches:
            raise ScoreError("no notes")
        return min(pitches), max(pitches)


def kern_pitch(letters: str, accidentals: str) -> int:
    """MIDI number of a **kern pitch: ``c`` is middle C (60), ``cc`` an octave above, ``C`` an octave below."""
    if len(set(letters.lower())) != 1:
        raise ScoreError(f"bad pitch {letters!r}")
    step = _STEP[letters[0].lower()]
    if letters[0].islower():
        octave = 4 + (len(letters) - 1)
    else:
        octave = 3 - (len(letters) - 1)
    midi = 12 * (octave + 1) + step + accidentals.count("#") - accidentals.count("-")
    if not 0 <= midi <= 127:
        raise ScoreError("pitch out of range")
    return midi


def kern_duration(number: str, dots: str) -> Fraction:
    """Length in quarter notes of a **kern duration such as ``4``, ``8.`` or ``0`` (a breve)."""
    n = int(number)
    base = Fraction(8) if n == 0 else Fraction(4, n)
    total = base
    for i in range(1, len(dots) + 1):
        total += base / (2 ** i)
    return total


def _instrument_excluded(name: str) -> bool:
    low = name.lower()
    return any(word in low for word in _EXCLUDED_INSTRUMENTS)


def parse_kern(text: str, key: str = "chorale") -> Chorale:
    if len(text.encode("utf-8", "replace")) > MAX_BYTES:
        raise ScoreError("file too large")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    title = ""
    meter = ""
    spines: list[str] | None = None
    names: list[str] = []
    voice_cols: list[int] = []
    clock: list[Fraction] = []
    events: list[list[Event]] = []
    tie_open: list[bool] = []
    count = 0

    for raw in lines:
        if len(raw) > MAX_LINE:
            raise ScoreError("line too long")
        line = raw.rstrip()
        if not line:
            continue
        if line.startswith("!!!OTL") and ":" in line and not title:
            title = html.unescape(line.split(":", 1)[1].strip())[:120]
            continue
        if line.startswith("!"):
            continue
        cells = line.split("\t")
        if spines is None:
            if not line.startswith("**"):
                raise ScoreError("data before the exclusive interpretations")
            spines = cells
            names = [""] * len(cells)
            continue
        if len(cells) != len(spines):
            raise ScoreError("spine count changed")
        if line.startswith("*"):
            for i, cell in enumerate(cells):
                if cell in ("*^", "*v", "*+", "*x"):
                    raise ScoreError("spine manipulation is not supported")
                if cell.startswith('*I"'):
                    names[i] = cell[3:]
                if cell.startswith("*M") and "/" in cell and not meter and spines[i] == "**kern":
                    meter = cell[2:]
            continue
        if not voice_cols:
            kern = [
                i for i, s in enumerate(spines)
                if s == "**kern"
                and not _instrument_excluded(names[i])
                # A **kern spine carrying figures in the next spine is the continuo line.
                and not (i + 1 < len(spines) and spines[i + 1] == "**fb")
            ]
            if len(kern) != 4:
                raise ScoreError(f"expected four voices, found {len(kern)}")
            voice_cols = kern
            clock = [Fraction(0)] * 4
            events = [[] for _ in range(4)]
            tie_open = [False] * 4
        if line.startswith("="):
            continue
        for v, col in enumerate(voice_cols):
            cell = cells[col]
            if cell == ".":
                continue
            token = cell.split(" ")[0]
            if "q" in token or "Q" in token:
                continue  # grace notes take no time
            m = _TOKEN.match(token)
            if m is None:
                raise ScoreError(f"unreadable token {token!r}")
            dur = kern_duration(m.group("dur"), m.group("dots"))
            start = clock[v]
            end = start + dur
            clock[v] = end
            fermata = ";" in token
            if m.group("rest"):
                pitch = None
            else:
                pitch = kern_pitch(m.group("pitch"), m.group("acc"))
            prev = events[v][-1] if events[v] else None
            continues = tie_open[v] and prev is not None and prev.pitch == pitch and pitch is not None
            merge_rest = pitch is None and prev is not None and prev.pitch is None and prev.end == start
            if continues or merge_rest:
                events[v][-1] = Event(prev.start, end, pitch, prev.fermata or fermata)
            else:
                events[v].append(Event(start, end, pitch, fermata))
                count += 1
            if pitch is not None:
                if "[" in token or "_" in token:
                    tie_open[v] = True
                elif "]" in token:
                    tie_open[v] = False
                else:
                    tie_open[v] = False
            if count > MAX_EVENTS or end > MAX_LENGTH:
                raise ScoreError("score too long")

    if not voice_cols:
        raise ScoreError("no music found")
    # Humdrum lists the lowest staff first: bass, tenor, alto, soprano.
    ordered = list(reversed(events))
    chorale = Chorale(key=key, title=title, meter=meter or "4/4",
                      voices={name: ordered[i] for i, name in enumerate(VOICES)})
    if chorale.length <= 0:
        raise ScoreError("empty score")
    chorale.pitch_range()
    return chorale
