"""Exercise the offline blur metric CLI using synthetic saved pixel bytes only."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WIDTH = 2388
HEIGHT = 4
TOOL = Path(__file__).with_name("analyze_blur_ab.py")


def stripe_fixture():
    frame = bytearray(WIDTH * HEIGHT * 4)
    for x in range(338, 2090):
        section = (x - 338) // 584
        period = (16, 64, 192)[section]
        high = x % period < period // 2
        sharp = 255 if high else 0
        effect = 0 if section == 0 else (150 if high else 106)
        for y, value in ((1, sharp), (3, effect)):
            offset = (y * WIDTH + x) * 4
            frame[offset:offset + 4] = bytes((value, value, value, 0))
    return bytes(frame)


class BlurAnalyzerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raw = Path(tmp.name) / "sample.raw"
        self.raw.write_bytes(stripe_fixture())

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(TOOL), str(self.raw),
             "--height", str(HEIGHT), "--sharp-y", "1:2",
             "--effect-y", "3:4", *args],
            capture_output=True, text=True, timeout=10)

    def assert_invalid(self, result, reason):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(reason, result.stderr)
        self.assertNotIn("BLUR_AB_RESULT", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_valid_stripes(self):
        original = self.raw.read_bytes()
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("pass=True", result.stdout)
        self.assertIn("suppression=inf dB", result.stdout)
        self.assertIn("suppression=15.26 dB", result.stdout)
        self.assertEqual(self.raw.read_bytes(), original)

    def test_next_row_alias_is_rejected(self):
        self.assert_invalid(self.run_cli(
            "--stripe-x", str(338 + WIDTH), "--effect-x", str(394 + WIDTH),
            "--sharp-y", "0:1", "--effect-y", "2:3"), "stripe x range")

    def test_invalid_bounds(self):
        for args, reason in (
            (("--width", "0"), "frame dimensions"),
            (("--height", "-4"), "frame dimensions"),
            (("--stripe-x", "-1"), "stripe x range"),
            (("--stripe-width", "0"), "stripe x range"),
            (("--effect-x", "1000"), "effect x range"),
            (("--effect-width", "-1"), "effect x range"),
            (("--sharp-y", "4:5"), "sharp y range"),
            (("--effect-y", "3:5"), "effect y range"),
        ):
            with self.subTest(args=args):
                self.assert_invalid(self.run_cli(*args), reason)

    def test_flat_frame_is_not_an_attenuation_measurement(self):
        for value in (0, 128, 255):
            with self.subTest(value=value):
                self.raw.write_bytes(bytes((value, value, value, 0)) * WIDTH * HEIGHT)
                self.assert_invalid(self.run_cli(), "no measurable sharp fundamental")

    def test_truncated_and_missing_file(self):
        self.raw.write_bytes(self.raw.read_bytes()[:-1])
        self.assert_invalid(self.run_cli(), "raw size")
        self.raw.unlink()
        self.assert_invalid(self.run_cli(), "unable to inspect raw frame")

    def test_valid_unfiltered_image_fails(self):
        frame = bytearray(stripe_fixture())
        frame[3 * WIDTH * 4:4 * WIDTH * 4] = frame[WIDTH * 4:2 * WIDTH * 4]
        self.raw.write_bytes(frame)
        result = self.run_cli()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("pass=False", result.stdout)


if __name__ == "__main__":
    unittest.main()
