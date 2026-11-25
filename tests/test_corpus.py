import os
import tempfile
import unittest

from bach_silences import corpus
from bach_silences.silence import summarize
from helpers import SAMPLE


class BundledTest(unittest.TestCase):
    def test_all_bundled_chorales_parse(self):
        chorales = corpus.all_bundled()
        self.assertEqual(len(chorales), 104)
        for c in chorales:
            ends = {v: ev[-1].end for v, ev in c.voices.items()}
            self.assertEqual(len(set(ends.values())), 1, c.key)
            low, high = c.pitch_range()
            self.assertTrue(30 <= low < high <= 90, c.key)

    def test_labels(self):
        self.assertEqual(corpus.label_for("BWV_10.07a_FB.musicxml.krn"), "BWV 10.7a")
        self.assertEqual(corpus.label_for("BWV_506_FB.musicxml.krn"), "BWV 506")
        self.assertEqual(corpus.bundled(corpus.find_bundled("BWV 506")).key, "BWV 506")
        self.assertEqual(corpus.find_bundled("8.6"), corpus.find_bundled("bwv 8.6"))
        with self.assertRaises(KeyError):
            corpus.find_bundled("BWV 9999")
        with self.assertRaises(IndexError):
            corpus.bundled(0)

    def test_rests_are_rare(self):
        chorales = corpus.all_bundled()
        total = sum(float(c.length) for c in chorales)
        rest = sum(sum(summarize(c).rest_time.values()) for c in chorales)
        share = rest / (4 * total)
        self.assertGreater(share, 0.0)
        self.assertLess(share, 0.01)

    def test_read_folder_skips_other_files(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "good.krn"), "w", encoding="utf-8") as f:
                f.write(SAMPLE)
            with open(os.path.join(d, "bad.krn"), "w", encoding="utf-8") as f:
                f.write("not a score")
            with open(os.path.join(d, "note.txt"), "w", encoding="utf-8") as f:
                f.write(SAMPLE)
            chorales, skipped = corpus.read_folder(d)
        self.assertEqual([c.key for c in chorales], ["good"])
        self.assertEqual(skipped, ["bad.krn"])


if __name__ == "__main__":
    unittest.main()
