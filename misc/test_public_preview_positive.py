"""Positive public-API acceptance using synthetic, ordinary local files only."""
import json
import math
import platform
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat


def text_fixture(root):
    regular = Image.new("RGB", (900, 500), "white")
    ImageDraw.Draw(regular).text((95, 115), "PADMAC 1527",
                                 font=ImageFont.load_default(size=84), fill="black")
    upright = root / "upright.jpg"
    rotated = root / "rotated.jpg"
    regular.save(upright, quality=95)
    exif = Image.Exif()
    exif[274] = 6  # stored pixels rotate clockwise to display upright
    regular.transpose(Image.Transpose.ROTATE_90).save(rotated, quality=95, exif=exif)
    return upright, rotated


def colors_fixture(path):
    image = Image.new("RGB", (240, 240), (225, 30, 25))
    ImageDraw.Draw(image).rectangle((120, 0, 239, 239), fill=(20, 40, 230))
    image.save(path)


class FixtureTests(unittest.TestCase):
    def test_exif_fixture_dimensions(self):
        with tempfile.TemporaryDirectory() as td:
            upright, rotated = text_fixture(Path(td))
            with Image.open(upright) as a, Image.open(rotated) as b:
                self.assertEqual(b.getexif()[274], 6)
                self.assertEqual(b.size, (500, 900))
                self.assertEqual(ImageOps.exif_transpose(b).size, a.size)
            p = Path(td) / "colors.png"
            colors_fixture(p)
            with Image.open(p) as image:
                self.assertGreater(image.getpixel((50, 120))[0], 200)
                self.assertGreater(image.getpixel((180, 120))[2], 200)


@unittest.skipUnless(platform.system() == "Darwin", "requires macOS public SDK")
class MacPublicAPITestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.source = Path(__file__).parent

    def execute(self, tool, *args):
        return subprocess.run([str(tool), *map(str, args)], capture_output=True,
                              text=True, timeout=75)


class VisionPositiveTests(MacPublicAPITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ocr = cls.root / "ocr"
        subprocess.run(["/usr/bin/swiftc", str(cls.source / "vision_ocr.swift"),
                        "-o", str(cls.ocr)], check=True, timeout=120)

    def recognized_box(self, path):
        original = path.read_bytes()
        result = self.execute(self.ocr, "--json", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        observations = json.loads(result.stdout)
        recognized = " ".join(item["text"] for item in observations).upper()
        self.assertIn("PADMAC", recognized)
        self.assertIn("1527", recognized)
        relevant = [item for item in observations
                    if "PADMAC" in item["text"].upper() or "1527" in item["text"]]
        for item in relevant:
            for key in ("x", "y", "width", "height"):
                self.assertTrue(math.isfinite(item[key]))
                self.assertGreaterEqual(item[key], 0)
                self.assertLessEqual(item[key], 1)
        self.assertEqual(path.read_bytes(), original)
        return (min(r["x"] for r in relevant), min(r["y"] for r in relevant),
                max(r["x"] + r["width"] for r in relevant),
                max(r["y"] + r["height"] for r in relevant))

    def test_positive_ocr_upright_and_exif_rotated(self):
        normal, rotated = text_fixture(self.root)
        before, after = self.recognized_box(normal), self.recognized_box(rotated)
        for a, b in zip(before, after):
            self.assertAlmostEqual(a, b, delta=0.10)
        self.assertLess(before[0], 0.35)
        self.assertGreater(before[2] - before[0], 0.25)


class ThumbnailContentTests(MacPublicAPITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preview = cls.root / "preview"
        subprocess.run(["/usr/bin/clang", "-fobjc-arc", "-framework", "AppKit",
                        "-framework", "QuickLookThumbnailing",
                        str(cls.source / "macos15_public_thumbnail.m"), "-o",
                        str(cls.preview)], check=True, timeout=120)

    def verify_thumbnail(self, ext):
        path = self.root / ("colors." + ext)
        out = self.root / ("thumbnail-" + ext + ".png")
        colors_fixture(path)
        original = path.read_bytes()
        result = self.execute(self.preview, path, out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("content-thumbnail", result.stdout)
        with Image.open(out) as image:
            rgb = image.convert("RGB")
            w, h = rgb.size
            self.assertGreater(w, 16)
            self.assertGreater(h, 16)
            left = ImageStat.Stat(rgb.crop((w//8, h//4, 3*w//8, 3*h//4))).mean
            right = ImageStat.Stat(rgb.crop((5*w//8, h//4, 7*w//8, 3*h//4))).mean
            self.assertGreater(left[0] - left[2], 70)
            self.assertGreater(right[2] - right[0], 70)
        self.assertEqual(path.read_bytes(), original)
        old = out.read_bytes()
        self.assertNotEqual(self.execute(self.preview, path, out).returncode, 0)
        self.assertEqual(out.read_bytes(), old)

    def test_content_thumbnail_png(self):
        self.verify_thumbnail("png")

    def test_content_thumbnail_pdf(self):
        self.verify_thumbnail("pdf")

    def test_thumbnail_missing_file(self):
        out = self.root / "missing.png"
        result = self.execute(self.preview, self.root / "not-exists.pdf", out)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertFalse(out.exists())
