"""Stock macOS AppKit checks for an ordinary, operator-selected local file."""
import platform
import re
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(platform.system() == "Darwin", "requires macOS AppKit and SDK")
class FileIconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.cli = cls.root / "file_icon"
        source = Path(__file__).with_name("macws_file_icon_probe.m")
        subprocess.run(["/usr/bin/clang", "-fobjc-arc", "-framework", "AppKit",
                        str(source), "-o", str(cls.cli)], check=True, timeout=120)

    def invoke(self, *args):
        return subprocess.run([str(self.cli), *map(str, args)], capture_output=True,
                              text=True, timeout=15)

    def test_missing_file_never_returns_generic_icon_success(self):
        output = self.root / "missing-output.png"
        result = self.invoke(self.root / "nonexistent.txt", output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("selected file does not exist or path is invalid", result.stderr)
        self.assertFalse(output.exists())

    def test_selected_file_renders_png_and_never_overwrites(self):
        source = self.root / "ordinary 文档.txt"
        source.write_bytes(b"file icon fixture")
        output = self.root / "icon.png"
        first = self.invoke(source, output)
        self.assertEqual(first.returncode, 0, first.stderr + first.stdout)
        visible = re.search(r"visible=(\d+)", first.stdout)
        self.assertIsNotNone(visible)
        self.assertGreater(int(visible.group(1)), 0)
        image = output.read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", image[16:24]), (64, 64))
        second = self.invoke(source, output)
        self.assertEqual(second.returncode, 4, second.stderr + second.stdout)
        self.assertEqual(output.read_bytes(), image)
        self.assertEqual(source.read_bytes(), b"file icon fixture")
