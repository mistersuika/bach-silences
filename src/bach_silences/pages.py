"""HTML for the local viewer. No scripts; every dynamic value is a number or an escaped string."""

from __future__ import annotations

import base64
from html import escape

STYLE = """
html { background: #100d0c; color: #d9ccb4; }
body { margin: 0; font-family: Georgia, "Times New Roman", serif; line-height: 1.55; }
main { max-width: 1180px; margin: 0 auto; padding: 40px 28px 56px; }
h1 { font-weight: normal; font-size: 26px; letter-spacing: 0.06em; margin: 0 0 6px; }
h2 { font-weight: normal; font-size: 19px; letter-spacing: 0.04em; margin: 0 0 4px; }
p { margin: 0 0 14px; color: #b3a790; max-width: 660px; }
a { color: #e6d8bd; }
.plate { display: flex; gap: 40px; align-items: flex-start; flex-wrap: wrap; }
.plate img, .wide img { display: block; max-width: 100%; height: auto; }
.side { flex: 1 1 260px; min-width: 240px; padding-top: 24px; }
.figures { color: #8e8470; font-size: 15px; }
.nav a { display: inline-block; margin: 0 14px 10px 0; padding: 8px 14px; border: 1px solid #4e463d;
  text-decoration: none; letter-spacing: 0.03em; }
.index { columns: 6 120px; margin: 28px 0 0; padding: 0; list-style: none; font-size: 14px; }
.index a { text-decoration: none; color: #a99d86; }
.index a.here { color: #f0e3c6; }
.muted { color: #8c826f; font-size: 14px; }
"""


def _img(png: bytes, size: tuple[int, int], alt: str) -> str:
    data = base64.b64encode(png).decode("ascii")
    return f'<img src="data:image/png;base64,{data}" width="{int(size[0])}" height="{int(size[1])}" alt="{escape(alt)}">'


def _page(title: str, body: str) -> bytes:
    return (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<meta name=\"referrer\" content=\"no-referrer\">"
        f"<title>{escape(title)}</title><link rel=\"stylesheet\" href=\"/style.css\"></head>"
        f"<body><main>{body}</main></body></html>\n"
    ).encode("utf-8")


def _index(labels: list[str], current: int) -> str:
    items = []
    for i, label in enumerate(labels, start=1):
        cls = ' class="here"' if i == current else ""
        items.append(f'<li><a{cls} href="/c/{i}">{escape(label)}</a></li>')
    return '<ul class="index">' + "".join(items) + "</ul>"


def chorale_page(index: int, labels: list[str], title: str, figures: dict, png: bytes,
                 size: tuple[int, int]) -> bytes:
    n = len(labels)
    prev_i = n if index == 1 else index - 1
    next_i = 1 if index == n else index + 1
    label = labels[index - 1]
    body = f"""
<h1>The silences of Bach</h1>
<p>Each four-part chorale is drawn by what is not sung. Time turns clockwise from the top; low voices lie
near the centre, high voices near the rim. Where a voice sings, the light is missing.</p>
<div class="plate">
{_img(png, size, f"The silences of {label}")}
<div class="side">
<h2>{escape(label)}</h2>
<p>{escape(title)}</p>
<p class="figures">{int(figures["rests"])} written rests, {int(figures["breaths"])} breaths at fermatas.<br>
Rests take {figures["share"]:.2f}% of the four voices' time.</p>
<p class="nav"><a href="/c/{prev_i}">Previous</a><a href="/c/{next_i}">Next</a>
<a href="/c/{index}/notes">Beside its notes</a></p>
<p class="muted">Nothing leaves this computer. Images are drawn on request and kept only in memory.</p>
</div>
</div>
{_index(labels, index)}
"""
    return _page(f"{label}: silences", body)


def notes_page(index: int, label: str, png: bytes, size: tuple[int, int]) -> bytes:
    body = f"""
<h1>{escape(label)}</h1>
<p>Left: every note, in the colour of its voice. Right: the same chorale with the notes taken away,
leaving only what is not sung.</p>
<div class="wide">{_img(png, size, f"Notes and silences of {label}")}</div>
<p class="nav"><a href="/c/{index}">Back</a></p>
"""
    return _page(f"{label}: notes and silences", body)
