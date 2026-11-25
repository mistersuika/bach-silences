"""Plates: one chorale, the atlas of all of them, and notes beside silences."""

from __future__ import annotations

from typing import Callable

from .font import draw_centered, draw_text, text_width
from .humdrum import Chorale
from .render import Canvas, notes_ring, silence_ring
from .silence import summarize

LABEL = (176, 162, 140)
FAINT = (110, 100, 88)


def plate(chorale: Chorale, size: int = 1600) -> Canvas:
    """A single chorale, its silences only, with a quiet label underneath."""
    margin = size // 14
    ring_size = size - 2 * margin
    canvas = Canvas.blank(size, size + margin // 2)
    canvas.paste(silence_ring(chorale, ring_size), margin, margin)
    scale = max(1, size // 520)
    y = size - margin // 2 + (margin // 2 - 7 * scale) // 2
    draw_centered(canvas, chorale.key, size // 2, y, scale, LABEL, 0.85)
    return canvas


def by_silence(chorales: list[Chorale]) -> list[Chorale]:
    """Most silent first: written rests weigh most, then breaths at fermatas."""
    def weight(c: Chorale) -> tuple[float, float, str]:
        s = summarize(c)
        return (-(s.silent_share + 0.002 * s.breaths / max(1.0, s.length / 16.0)), -s.breaths, c.key)
    return sorted(chorales, key=weight)


def atlas(chorales: list[Chorale], columns: int = 13, tile: int = 220,
          progress: Callable[[int, int], None] | None = None) -> Canvas:
    """Every chorale as a small ring of silence, in BWV order."""
    rows = (len(chorales) + columns - 1) // columns
    gap = tile // 16
    label_h = max(12, tile // 9)
    margin = tile // 3
    width = 2 * margin + columns * tile + (columns - 1) * gap
    height = 2 * margin + rows * (tile + label_h) + (rows - 1) * gap
    canvas = Canvas.blank(width, height)
    scale = 1 if tile < 300 else 2
    for n, chorale in enumerate(chorales):
        r, c = divmod(n, columns)
        x = margin + c * (tile + gap)
        y = margin + r * (tile + label_h + gap)
        canvas.paste(silence_ring(chorale, tile, exposure=2.0, glow=1.0, space=0.45, lead=0.3, tail=0.9), x, y)
        draw_centered(canvas, chorale.key, x + tile // 2, y + tile + (label_h - 7 * scale) // 2, scale, FAINT, 0.9)
        if progress:
            progress(n + 1, len(chorales))
    return canvas


def notes_and_silences(chorale: Chorale, size: int = 1100) -> Canvas:
    """Left: the notes of a chorale. Right: the same chorale with only its silences."""
    gap = size // 8
    margin = size // 10
    label_h = max(30, size // 22)
    width = 2 * margin + 2 * size + gap
    height = 2 * margin + size + label_h
    canvas = Canvas.blank(width, height)
    canvas.paste(notes_ring(chorale, size), margin, margin)
    canvas.paste(silence_ring(chorale, size, exposure=1.6), margin + size + gap, margin)
    scale = max(1, size // 360)
    y = margin + size + (label_h - 7 * scale) // 2
    draw_centered(canvas, "WHAT IS SUNG", margin + size // 2, y, scale, LABEL, 0.85)
    draw_centered(canvas, "WHAT IS NOT", margin + size + gap + size // 2, y, scale, LABEL, 0.85)
    draw_centered(canvas, chorale.key, width // 2, margin // 2 - 4 * scale, scale, FAINT, 0.9)
    return canvas
