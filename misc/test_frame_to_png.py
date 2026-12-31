"""Offline synthetic frame checks: no access to the runtime or a device."""
import binascii
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from macws_frame_to_png import MAGIC, MAX_EDGE, MAX_PAYLOAD, convert


def frame(width, height, stride, payload, magic=MAGIC):
    return struct.pack("<IIII", magic, width, height, stride) + payload


class FrameConversionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name) / "input.bin"
        self.output = Path(self.tmp.name) / "output.png"

    def test_pixels_padding_alpha_and_crc(self):
        payload = bytes([1, 2, 3, 4, 5, 6, 7, 8, 99, 99, 99, 99,
                         9, 10, 11, 12, 13, 14, 15, 16, 88, 88, 88, 88])
        original = frame(2, 2, 12, payload)
        self.source.write_bytes(original)
        self.assertEqual(convert(self.source, self.output), (2, 2))
        image = self.output.read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        position, chunks = 8, {}
        while position < len(image):
            size = struct.unpack_from(">I", image, position)[0]
            kind = image[position+4:position+8]
            data = image[position+8:position+8+size]
            crc = struct.unpack_from(">I", image, position+8+size)[0]
            self.assertEqual(crc, binascii.crc32(kind + data) & 0xffffffff)
            chunks[kind] = data
            position += size + 12
        self.assertEqual(struct.unpack(">IIBBBBB", chunks[b"IHDR"]), (2, 2, 8, 6, 0, 0, 0))
        self.assertEqual(zlib.decompress(chunks[b"IDAT"]),
                         bytes([0, 3, 2, 1, 4, 7, 6, 5, 8,
                                0, 11, 10, 9, 12, 15, 14, 13, 16]))
        self.assertEqual(self.source.read_bytes(), original)

    def test_invalid_inputs_preserve_existing_output(self):
        self.output.write_bytes(b"previous image")
        for value in (b"short", frame(1, 1, 4, b"", magic=0),
                      frame(0, 1, 4, b""), frame(2, 1, 4, b"1234"),
                      frame(1, 1, 4, b"123"),
                      frame(MAX_EDGE + 1, 1, (MAX_EDGE + 1) * 4, b""),
                      frame(1, 2, MAX_PAYLOAD, b"")):
            with self.subTest(value=value):
                self.source.write_bytes(value)
                with self.assertRaises(ValueError):
                    convert(self.source, self.output)
                self.assertEqual(self.output.read_bytes(), b"previous image")

    def test_same_file_and_hardlink_do_not_destroy_input(self):
        data = frame(1, 1, 4, b"1234")
        self.source.write_bytes(data)
        self.output.hardlink_to(self.source)
        for target in (self.source, self.output):
            with self.assertRaises(ValueError):
                convert(self.source, target)
        self.assertEqual(self.source.read_bytes(), data)

    def test_actual_cli_succeeds_and_reports_errors(self):
        source = Path(__file__).with_name("macws_frame_to_png.py")
        self.source.write_bytes(frame(1, 1, 4, b"1234"))
        cmd = [sys.executable, str(source), str(self.source), str(self.output)]
        valid = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        old = self.output.read_bytes()
        self.source.write_bytes(b"short")
        invalid = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("frame conversion failed", invalid.stderr)
        self.assertEqual(self.output.read_bytes(), old)
