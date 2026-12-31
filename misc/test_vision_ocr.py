"""Actual stock-Mac command-line checks; never run the project's native runtime."""
import json
import platform
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path


def blank_png(width=128, height=128):
    def chunk(name, body):
        return (struct.pack(">I", len(body)) + name + body +
                struct.pack(">I", zlib.crc32(name + body) & 0xffffffff))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    scanlines = (b"\x00" + b"\xff" * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


class FixtureTests(unittest.TestCase):
    def test_blank_png_dimensions(self):
        data = blank_png(32, 64)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (32, 64))


@unittest.skipUnless(platform.system() == "Darwin",
                     "requires Apple Vision and Swift SDK on a Mac")
class VisionOCRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.cli = cls.root / "vision_ocr"
        source = Path(__file__).with_name("vision_ocr.swift")
        subprocess.run(["swiftc", str(source), "-o", str(cls.cli)], check=True, timeout=120)

    def run_cli(self, *args):
        return subprocess.run([str(self.cli), *map(str, args)], capture_output=True,
                              text=True, timeout=60)

    def test_help_and_argument_errors(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("--json").returncode, 2)
        self.assertEqual(self.run_cli("--unknown").returncode, 2)

    def test_missing_and_non_image_files(self):
        self.assertEqual(self.run_cli(self.root / "missing.png").returncode, 3)
        invalid = self.root / "invalid.png"
        invalid.write_text("not an image")
        self.assertEqual(self.run_cli("--json", invalid).returncode, 3)
        self.assertEqual(self.run_cli(self.root).returncode, 3)

    def test_blank_png_json_and_text_are_read_only(self):
        image = self.root / "blank image.png"
        original = blank_png()
        image.write_bytes(original)
        result = self.run_cli("--json", image)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])
        result = self.run_cli(image)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(image.read_bytes(), original)
