# Bach Silences

Bach's four-part chorales, drawn by their silences alone. Every note is taken away. What remains is the space the four voices leave unsung: the pitches between and around them, the rests, and the breaths at the ends of phrases.

![The silences of BWV 506](docs/silence.png)

## The idea

Music is also made of what is not played. A four-part chorale seems to be the opposite of silence: soprano, alto, tenor and bass sing almost without pause from the first chord to the last. Across the 104 chorales bundled here, written rests take only about half a percent (0.53%) of the voices' time.

This piece looks only at that remainder. It draws a chorale the way light would pass through a cut sheet of paper: the voices are the cuts that stop the light, and everything else glows. A chorale that is nearly all sound becomes a fine lace of voids, opened here and there by a rest or a breath.

## How it is drawn

A chorale is laid out on a ring. Time turns clockwise from the top. Low pitches lie near the centre and high pitches near the rim, so the bass runs around the inside and the soprano around the outside.

- **The unsung pitches.** The ring is filled with fine concentric threads of light, a few per semitone. Wherever a voice is singing, its thread is missing, so the four melodies appear only as dark breaks in the lace. Each band of space between two voices takes on their colours: soprano gold, alto rose, tenor verdigris, bass lapis.
- **The wake of a note.** A pitch that has just been sung is dimmer and slowly regains its light, as if the silence had to close over it again.
- **Rests.** When one voice rests while the others sing, its whole register brightens in its own colour. When every voice rests, the ring opens into a pale wedge of light.
- **Breaths.** Where a phrase ends on a fermata, a thin luminous spoke crosses the ring. The score marks the fermata, not a breath; reading it as the moment the singers breathe is an interpretation.
- **Before and after.** The silence before the first chord and the silence after the last meet at the top of the ring.

Everything is derived from the score. There is no randomness apart from a fixed, deterministic texture in the threads, so the same chorale always gives the same image.

## Notes and silences

The same chorale drawn twice: on the left every note in its voice's colour, on the right only what is not sung.

![Notes and silences of BWV 40.3](docs/notes-and-silence.png)

## Atlas

All 104 bundled chorales, ordered from the most silent to the least. The first ones, with written rests, open into wedges of light; most of the others are almost entirely sung and keep only their breaths.

![Atlas of 104 chorales](docs/atlas.png)

## The data

The chorales come from the **Bach Chorales Figured Bass dataset (BCFB), version 2.0**, an encoding of Bach's chorales after the Neue Bach-Ausgabe, published under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Bach's music itself is in the public domain. 104 of its 143 `**kern` files are bundled unmodified in `src/bach_silences/chorales/`; see [NOTICE.md](NOTICE.md) for the full attribution, the source and what was selected.

This dataset was chosen because it encodes each of the four voices separately, with its own written rests, fermatas and ties, under a licence that allows the files to be redistributed with attribution. Datasets that reduce a chorale to a sequence of chords do not say which voice is silent, and several other encodings of the chorales carry non-commercial or unclear terms.

Other four-voice chorales in the Humdrum `**kern` format can be read from a folder you have downloaded yourself with `--source`. Files with split spines, more than four vocal lines or unreadable tokens are skipped. Please respect the licence of any files you use this way.

## What the images do not show

- Rests are very rare in these chorales, and most of them sit in a handful of pieces. In most chorales the only silences in time are the breaths, which are read from fermatas rather than written in the score.
- Some encodings do not mark fermatas at all (BWV 8.6, for example), so those chorales show no breaths.
- Repeats are not expanded: a repeated section is drawn once.
- The short glide between consecutive notes, the colours and the thread texture are aesthetic choices, not musical information.

## Running it

Requires Python 3.10 or newer. There are no dependencies to install.

List the bundled chorales with their rests, breaths and share of silence:

```sh
PYTHONPATH=src python3 -m bach_silences list
```

Render one chorale and the atlas:

```sh
PYTHONPATH=src python3 -m bach_silences render --chorale "BWV 506" --atlas -o out
```

This writes `silence.png`, `notes-and-silence.png` and `atlas.png` to `out/`. `--size` sets the plate size in pixels (default 1600). The plate takes a few seconds and the atlas about twenty.

Open the local viewer to browse every chorale:

```sh
PYTHONPATH=src python3 -m bach_silences serve
```

Then open http://127.0.0.1:8771/ in a browser.

Regenerate the images in `docs/`:

```sh
PYTHONPATH=src python3 -m bach_silences docs
```

The project can also be installed with `pip install .`, which provides the `bach-silences` command.

## Tests

```sh
PYTHONPATH=src:tests python3 -m unittest discover -s tests
```

## Privacy and security

Rendering reads only the bundled chorales, or `.krn` files in a folder you name, and writes only PNG files that contain image data and no metadata. Nothing is fetched from the network. The viewer listens on `127.0.0.1` only, is read-only, uses no JavaScript, no forms and no cookies, and keeps no logs. See [SECURITY.md](SECURITY.md) for details.

## Project layout

```
src/bach_silences/
  humdrum.py     a strict reader for four-voice **kern chorales
  corpus.py      the bundled chorales and folders of your own
  silence.py     rests, breaths and the time since each pitch was sung
  render.py      the strip of silences, the ring, and the notes for comparison
  sheets.py      plate, atlas, and notes beside silences
  font.py        small pixel font for labels
  pngutil.py     PNG encoding with the standard library
  server.py      local read-only viewer
  pages.py       HTML for the viewer
  cli.py         command line
  chorales/      104 bundled **kern files (CC BY 4.0, see NOTICE.md)
tests/           unit tests
docs/            images used in this README
```
