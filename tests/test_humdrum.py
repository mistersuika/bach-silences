import unittest
from fractions import Fraction

from bach_silences.humdrum import ScoreError, kern_duration, kern_pitch, parse_kern
from helpers import SAMPLE


class PitchAndDurationTest(unittest.TestCase):
    def test_pitches(self):
        self.assertEqual(kern_pitch("c", ""), 60)
        self.assertEqual(kern_pitch("cc", ""), 72)
        self.assertEqual(kern_pitch("C", ""), 48)
        self.assertEqual(kern_pitch("CC", ""), 36)
        self.assertEqual(kern_pitch("f", "#"), 66)
        self.assertEqual(kern_pitch("B", "-"), 58)
        self.assertEqual(kern_pitch("a", "n"), 69)
        with self.assertRaises(ScoreError):
            kern_pitch("cd", "")

    def test_durations(self):
        self.assertEqual(kern_duration("4", ""), Fraction(1))
        self.assertEqual(kern_duration("8", ""), Fraction(1, 2))
        self.assertEqual(kern_duration("2", "."), Fraction(3))
        self.assertEqual(kern_duration("4", ".."), Fraction(7, 4))
        self.assertEqual(kern_duration("1", ""), Fraction(4))
        self.assertEqual(kern_duration("0", ""), Fraction(8))


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.c = parse_kern(SAMPLE, key="test")

    def test_voices_in_order(self):
        self.assertEqual(list(self.c.voices), ["soprano", "alto", "tenor", "bass"])
        self.assertEqual(self.c.voices["soprano"][0].pitch, 67)
        self.assertEqual(self.c.voices["bass"][0].pitch, 48)
        self.assertEqual(self.c.title, "Test chorale")
        self.assertEqual(self.c.meter, "4/4")

    def test_length_and_rests(self):
        self.assertEqual(self.c.length, Fraction(8))
        alto = self.c.voices["alto"]
        self.assertTrue(alto[1].is_rest)
        self.assertEqual((alto[1].start, alto[1].end), (Fraction(1), Fraction(2)))

    def test_ties_merge(self):
        tenor = self.c.voices["tenor"]
        self.assertEqual(tenor[1].pitch, 59)
        self.assertEqual((tenor[1].start, tenor[1].end), (Fraction(1), Fraction(3)))

    def test_fermata(self):
        self.assertTrue(self.c.voices["soprano"][3].fermata)
        self.assertFalse(self.c.voices["soprano"][2].fermata)

    def test_refuses_spine_splits(self):
        bad = SAMPLE.replace("*M4/4\t*M4/4\t*M4/4\t*M4/4", "*^\t*\t*\t*")
        with self.assertRaises(ScoreError):
            parse_kern(bad)

    def test_refuses_wrong_voice_count(self):
        three = "\n".join("\t".join(line.split("\t")[1:]) for line in SAMPLE.splitlines() if not line.startswith("!"))
        with self.assertRaises(ScoreError):
            parse_kern(three)

    def test_refuses_garbage_and_size(self):
        with self.assertRaises(ScoreError):
            parse_kern(SAMPLE.replace("4D\t", "zz\t"))
        with self.assertRaises(ScoreError):
            parse_kern("x" * (600 * 1024))
        with self.assertRaises(ScoreError):
            parse_kern("hello")

    def test_continuo_is_left_out(self):
        lines = []
        for line in SAMPLE.splitlines():
            if line.startswith("!"):
                lines.append(line)
            elif line.startswith("**"):
                lines.append("**kern\t**fb\t" + line)
            elif line.startswith("*I"):
                lines.append('*I"Continuo\t*\t' + line)
            elif line.startswith("*") or line.startswith("="):
                first = line.split("\t")[0]
                lines.append(first + "\t" + first + "\t" + line)
            else:
                lines.append("1CC\t6\t" + line if line.startswith("4C\t4c\t4e\t4g") else ".\t.\t" + line)
        c = parse_kern("\n".join(lines))
        self.assertEqual(c.voices["bass"][0].pitch, 48)


if __name__ == "__main__":
    unittest.main()
