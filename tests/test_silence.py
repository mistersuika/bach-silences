import unittest

from bach_silences.corpus import bundled, find_bundled
from bach_silences.humdrum import parse_kern
from bach_silences.silence import Timeline, breaths, rests, summarize, tutti_rests
from helpers import SAMPLE


class SilenceTest(unittest.TestCase):
    def setUp(self):
        self.c = parse_kern(SAMPLE, key="test")

    def test_rests(self):
        found = sorted((r.voice, r.start, r.end) for r in rests(self.c))
        self.assertIn(("alto", 1.0, 2.0), found)
        self.assertEqual(len(found), 5)

    def test_tutti(self):
        self.assertEqual(tutti_rests(self.c), [(4.0, 5.0)])

    def test_breaths_skip_the_end(self):
        self.assertEqual(breaths(self.c), [4.0])

    def test_summary(self):
        s = summarize(self.c)
        self.assertEqual(s.rests, 5)
        self.assertEqual(s.tutti_rest_time, 1.0)
        self.assertAlmostEqual(s.silent_share, 5.0 / 32.0)

    def test_timeline(self):
        tl = Timeline(self.c)
        self.assertEqual(tl.pitch_at("soprano", 0.5), 67)
        self.assertIsNone(tl.pitch_at("alto", 1.5))
        self.assertIsNone(tl.pitch_at("soprano", 4.5))
        self.assertIsNone(tl.event_at("soprano", 99.0))
        self.assertEqual(tl.since_sung(67, 0.5), 0.0)
        self.assertAlmostEqual(tl.since_sung(67, 1.5), 0.5)
        self.assertEqual(tl.since_sung(67, 2.0), 0.0)
        self.assertEqual(tl.since_sung(30, 2.0), 64.0)

    def test_real_chorale_with_staggered_entries(self):
        c = bundled(find_bundled("BWV 8.6"))
        voices = {r.voice for r in rests(c)}
        self.assertEqual(voices, {"soprano", "alto", "tenor", "bass"})
        self.assertGreater(summarize(c).silent_share, 0.1)


if __name__ == "__main__":
    unittest.main()
