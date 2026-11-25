"""What is not sung: rests, breaths and the pitches nobody holds.

Three kinds of silence are taken from a chorale:

* rests, written in the score for one voice or for all of them;
* breaths, the moment a phrase ends on a fermata (an interpretation: the
  score marks the fermata, not the breath);
* the unsung pitch space around and between the four voices.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction

from . import VOICES
from .humdrum import Chorale, Event


@dataclass(frozen=True)
class Rest:
    voice: str
    start: float
    end: float


@dataclass(frozen=True)
class Summary:
    length: float
    rests: int
    rest_time: dict[str, float]
    tutti_rest_time: float
    breaths: int

    @property
    def silent_share(self) -> float:
        """Share of the four voices' combined time that is written as rest."""
        if self.length <= 0:
            return 0.0
        return sum(self.rest_time.values()) / (4 * self.length)


class Timeline:
    """Fast lookups of what each voice does at a given time, in quarter notes."""

    def __init__(self, chorale: Chorale) -> None:
        self.chorale = chorale
        self.length = float(chorale.length)
        self._starts = {v: [float(e.start) for e in chorale.voices[v]] for v in VOICES}
        self._events = {v: chorale.voices[v] for v in VOICES}
        self.low, self.high = chorale.pitch_range()
        self.breaths = breaths(chorale)
        self.rests = rests(chorale)
        self.tutti = tutti_rests(chorale)
        self._sung = _sung_by_pitch(chorale)

    def event_at(self, voice: str, t: float) -> Event | None:
        starts = self._starts[voice]
        i = bisect_right(starts, t) - 1
        if i < 0:
            return None
        ev = self._events[voice][i]
        if t >= float(ev.end):
            return None
        return ev

    def pitch_at(self, voice: str, t: float) -> int | None:
        ev = self.event_at(voice, t)
        return None if ev is None else ev.pitch

    def since_sung(self, pitch: int, t: float, cap: float = 64.0) -> float:
        """Quarter notes since any voice last sang ``pitch`` (0 while it is sung, ``cap`` if never)."""
        spans = self._sung.get(pitch)
        if not spans:
            return cap
        i = bisect_right(spans, (t, float("inf"))) - 1
        if i < 0:
            return cap
        start, end = spans[i]
        if t < end:
            return 0.0
        return min(cap, t - end)


def rests(chorale: Chorale) -> list[Rest]:
    out = []
    for v in VOICES:
        for e in chorale.voices[v]:
            if e.pitch is None:
                out.append(Rest(v, float(e.start), float(e.end)))
    return out


def tutti_rests(chorale: Chorale) -> list[tuple[float, float]]:
    """Spans in which no voice is sounding."""
    points = sorted({float(e.start) for v in VOICES for e in chorale.voices[v]}
                    | {float(e.end) for v in VOICES for e in chorale.voices[v]})
    timeline_events = {v: chorale.voices[v] for v in VOICES}
    spans: list[tuple[float, float]] = []
    for a, b in zip(points, points[1:]):
        mid = (a + b) / 2
        silent = True
        for v in VOICES:
            for e in timeline_events[v]:
                if float(e.start) <= mid < float(e.end):
                    if e.pitch is not None:
                        silent = False
                    break
            if not silent:
                break
        if silent:
            if spans and abs(spans[-1][1] - a) < 1e-9:
                spans[-1] = (spans[-1][0], b)
            else:
                spans.append((a, b))
    return spans


def breaths(chorale: Chorale) -> list[float]:
    """Times at which a phrase closes on a fermata, excluding the very end."""
    ends: dict[Fraction, int] = {}
    for v in VOICES:
        for e in chorale.voices[v]:
            if e.fermata and e.pitch is not None:
                ends[e.end] = ends.get(e.end, 0) + 1
    end = chorale.length
    return sorted(float(t) for t, n in ends.items() if n >= 2 and t < end)


def _sung_by_pitch(chorale: Chorale) -> dict[int, list[tuple[float, float]]]:
    spans: dict[int, list[tuple[float, float]]] = {}
    for v in VOICES:
        for e in chorale.voices[v]:
            if e.pitch is not None:
                spans.setdefault(e.pitch, []).append((float(e.start), float(e.end)))
    for p, s in spans.items():
        s.sort()
        merged: list[tuple[float, float]] = []
        for a, b in s:
            if merged and a <= merged[-1][1] + 1e-9:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        spans[p] = merged
    return spans


def summarize(chorale: Chorale) -> Summary:
    rs = rests(chorale)
    time = {v: 0.0 for v in VOICES}
    for r in rs:
        time[r.voice] += r.end - r.start
    tutti = sum(b - a for a, b in tutti_rests(chorale))
    return Summary(float(chorale.length), len(rs), time, tutti, len(breaths(chorale)))
