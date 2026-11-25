import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from bach_silences.cli import main
from bach_silences.corpus import bundled, find_bundled
from bach_silences.font import text_width
from bach_silences.humdrum import parse_kern
from bach_silences.pngutil import encode_png
from bach_silences.render import Frame, INK, notes_ring, silence_ring, silence_strip
from bach_silences.sheets import atlas, by_silence, notes_and_silences, plate
from bach_silences.silence import Timeline
from helpers import SAMPLE, decode_png, read_png_chunks


def brightness(canvas, x, y):
    i = (y * canvas.width + x) * 3
    return sum(canvas.pixels[i:i + 3])


class StripTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = parse_kern(SAMPLE, key="test")
        cls.w, cls.h = 400, 160
        cls.strip = silence_strip(cls.c, cls.w, cls.h)
        cls.frame = Frame(Timeline(cls.c), cls.w, cls.h)

    def column_light(self, t, p_low, p_high):
        x = int(self.frame.x_of(t))
        ys = range(int(self.frame.y_of(p_high)), int(self.frame.y_of(p_low)))
        return sum(brightness(self.strip, x, y) for y in ys) / max(1, len(ys))

    def test_size(self):
        self.assertEqual(len(self.strip.pixels), self.w * self.h * 3)

    def test_sung_pitch_is_dark(self):
        # Soprano sings G4 (67) during the first beat: that thread is missing.
        x = int(self.frame.x_of(0.5))
        y_sung = round(self.frame.y_of(67))
        y_free = round(self.frame.y_of(65.5))
        sung = max(brightness(self.strip, x, y) for y in range(y_sung - 1, y_sung + 2))
        free = max(brightness(self.strip, x, y) for y in range(y_free - 2, y_free + 3))
        self.assertLess(sung, free * 0.6)

    def test_tutti_rest_is_bright(self):
        rest = self.column_light(4.5, 50, 70)
        sung = self.column_light(6.0, 50, 70)
        self.assertGreater(rest, sung * 1.2)

    def test_deterministic(self):
        again = silence_strip(self.c, self.w, self.h)
        self.assertEqual(again.pixels, self.strip.pixels)

    def test_dark_ground(self):
        corner = self.strip.pixels[0:3]
        for c, ink in zip(corner, INK):
            self.assertLess(abs(c - ink), 6)


class RingAndSheetTest(unittest.TestCase):
    def test_ring_has_empty_centre_and_corners(self):
        c = bundled(find_bundled("BWV 506"))
        ring = silence_ring(c, 160)
        self.assertEqual((ring.width, ring.height), (160, 160))
        self.assertLess(brightness(ring, 80, 80), 60)
        self.assertLess(brightness(ring, 2, 2), 60)
        lit = sum(1 for i in range(0, len(ring.pixels), 3) if sum(ring.pixels[i:i + 3]) > 150)
        self.assertGreater(lit, 500)

    def test_notes_ring(self):
        c = parse_kern(SAMPLE, key="test")
        ring = notes_ring(c, 120)
        self.assertEqual(len(ring.pixels), 120 * 120 * 3)

    def test_sheets(self):
        c = parse_kern(SAMPLE, key="test")
        p = plate(c, 240)
        self.assertEqual(p.width, 240)
        n = notes_and_silences(c, 200)
        self.assertGreater(n.width, 400)
        a = atlas([c, c, c], columns=2, tile=100)
        self.assertGreater(a.height, 200)

    def test_order_by_silence(self):
        chorales = [bundled(find_bundled(k)) for k in ("BWV 3.6", "BWV 506", "BWV 10.7a")]
        self.assertEqual([c.key for c in by_silence(chorales)], ["BWV 506", "BWV 10.7a", "BWV 3.6"])

    def test_font(self):
        self.assertGreater(text_width("BWV 506", 2), text_width("BWV 5", 2))
        self.assertEqual(text_width("", 2), 0)


class PngTest(unittest.TestCase):
    def test_only_three_chunks(self):
        data = encode_png(3, 2, bytes(range(18)))
        self.assertEqual(read_png_chunks(data), [b"IHDR", b"IDAT", b"IEND"])
        w, h, px = decode_png(data)
        self.assertEqual((w, h, px), (3, 2, bytes(range(18))))
        with self.assertRaises(ValueError):
            encode_png(3, 2, b"short")


class CommandLineTest(unittest.TestCase):
    def test_render_to_folder(self):
        with tempfile.TemporaryDirectory() as d:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["render", "--chorale", "BWV 9.7", "--size", "240", "-o", d]), 0)
            names = sorted(os.listdir(d))
            self.assertEqual(names, ["notes-and-silence.png", "silence.png"])
            for name in names:
                with open(os.path.join(d, name), "rb") as f:
                    self.assertEqual(read_png_chunks(f.read()), [b"IHDR", b"IDAT", b"IEND"])

    def test_render_from_source_folder(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            with open(os.path.join(src, "mine.krn"), "w", encoding="utf-8") as f:
                f.write(SAMPLE)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["render", "--source", src, "--size", "200", "-o", out]), 0)
            self.assertIn("silence.png", os.listdir(out))

    def test_unknown_chorale(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                main(["render", "--chorale", "BWV 99999", "-o", d])

    def test_size_is_bounded(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            import contextlib
            with contextlib.redirect_stderr(io.StringIO()):
                main(["render", "--size", "50000"])

    def test_list(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            main(["list"])
        self.assertIn("104 chorales", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
