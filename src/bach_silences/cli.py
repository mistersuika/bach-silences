"""Command line: list the chorales, render plates, open the local viewer."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .corpus import all_bundled, bundled, find_bundled, read_folder
from .humdrum import Chorale
from .pngutil import write_png
from .sheets import atlas, by_silence, notes_and_silences, plate
from .silence import summarize

DEFAULT_CHORALE = "BWV 506"
DOCS_COMPARISON = "BWV 40.3"


def _write(canvas, folder: str, name: str) -> str:
    path = os.path.join(folder, name)
    write_png(path, canvas.width, canvas.height, canvas.pixels)
    return path


def _pick(chorales: list[Chorale], label: str) -> Chorale:
    wanted = label.strip().upper().replace("BWV", "").strip()
    for c in chorales:
        if c.key.upper().replace("BWV", "").strip() == wanted:
            return c
    raise SystemExit(f"No chorale called {label!r}. Use the list command to see the names.")


def _load(source: str | None) -> list[Chorale]:
    if source is None:
        return all_bundled()
    if not os.path.isdir(source):
        raise SystemExit(f"{source} is not a folder.")
    chorales, skipped = read_folder(source)
    if skipped:
        print(f"Skipped {len(skipped)} file(s) that are not four-voice chorales.", file=sys.stderr)
    if not chorales:
        raise SystemExit("No readable four-voice chorales in that folder.")
    return chorales


def _size(value: str) -> int:
    n = int(value)
    if not 200 <= n <= 4000:
        raise argparse.ArgumentTypeError("size must be between 200 and 4000")
    return n


def cmd_list(args) -> int:
    chorales = _load(args.source)
    print(f"{'#':>3}  {'chorale':<12} {'quarters':>8} {'rests':>5} {'breaths':>7} {'silent':>7}  title")
    for i, c in enumerate(chorales, start=1):
        s = summarize(c)
        print(f"{i:>3}  {c.key:<12} {s.length:>8.1f} {s.rests:>5} {s.breaths:>7} {s.silent_share * 100:>6.2f}%  {c.title[:40]}")
    total = sum(float(c.length) for c in chorales)
    rest = sum(sum(summarize(c).rest_time.values()) for c in chorales)
    print(f"\n{len(chorales)} chorales. Written rests take {rest / (4 * total) * 100:.2f}% of the voices' time.")
    return 0


def cmd_render(args) -> int:
    chorales = _load(args.source)
    chosen = _pick(chorales, args.chorale) if args.chorale else (
        _pick(chorales, DEFAULT_CHORALE) if args.source is None else chorales[0])
    os.makedirs(args.output, exist_ok=True)
    written = [
        _write(plate(chosen, args.size), args.output, "silence.png"),
        _write(notes_and_silences(chosen, max(200, args.size * 5 // 8)), args.output, "notes-and-silence.png"),
    ]
    if args.atlas:
        tile = max(120, args.size // 6)
        written.append(_write(atlas(by_silence(chorales), tile=tile), args.output, "atlas.png"))
    for path in written:
        print(path)
    return 0


def cmd_docs(args) -> int:
    folder = args.output
    os.makedirs(folder, exist_ok=True)
    chorales = all_bundled()
    print(_write(plate(bundled(find_bundled(DEFAULT_CHORALE)), 1600), folder, "silence.png"))
    print(_write(notes_and_silences(bundled(find_bundled(DOCS_COMPARISON)), 1000), folder, "notes-and-silence.png"))
    print(_write(atlas(by_silence(chorales), tile=260), folder, "atlas.png"))
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    serve(args.host, args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bach-silences", description="Bach's chorales, drawn by their silences alone.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="list the chorales and how much of each is silence")
    p.add_argument("--source", help="read .krn files from this folder instead of the bundled chorales")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("render", help="render one chorale, and optionally the atlas")
    p.add_argument("--chorale", help=f"chorale to draw, for example 'BWV 8.6' (default {DEFAULT_CHORALE})")
    p.add_argument("--source", help="read .krn files from this folder instead of the bundled chorales")
    p.add_argument("--size", type=_size, default=1600, help="plate size in pixels (default 1600)")
    p.add_argument("--atlas", action="store_true", help="also render the atlas of every chorale")
    p.add_argument("-o", "--output", default="out", help="output folder (default out)")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("docs", help="regenerate the images in docs/")
    p.add_argument("-o", "--output", default="docs")
    p.set_defaults(func=cmd_docs)

    from .server import DEFAULT_HOST, DEFAULT_PORT
    p = sub.add_parser("serve", help="open the local viewer")
    p.add_argument("--host", default=DEFAULT_HOST)
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
