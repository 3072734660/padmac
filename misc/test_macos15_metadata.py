"""Isolated tests for macOS 15 metadata, not for the jailbreak/runtime."""
import contextlib
import io
import json
import plistlib
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from macos15_metadata import check_metadata, main, live_metadata


def sample(**fields):
    return dict(ProductName="macOS", ProductVersion="15.4.1",
                ProductBuildVersion="24E263") | fields


class MetadataTests(unittest.TestCase):
    def test_matching_version_and_no_runtime_claim(self):
        result = check_metadata(sample(), "fixture")
        self.assertTrue(result["metadata_match"])
        self.assertIsNone(result["runtime_compatible"])

    def test_major_15_minor_variants(self):
        for version in ("15.0", "15.1", "15.7.2"):
            with self.subTest(version=version):
                self.assertTrue(check_metadata(sample(ProductVersion=version), "fixture")["metadata_match"])

    def test_old_and_other_majors(self):
        for version in ("13.4", "14.6", "16.0", "150.0"):
            with self.subTest(version=version):
                self.assertEqual(check_metadata(sample(ProductVersion=version), "fixture")["reason"],
                                 "target_major_mismatch")

    def test_malformed_versions(self):
        for version in ("15", "15.x", "15.0beta", " 15.0", "15.0.1.2", "015.0", "15.00", "15." + "1" * 40, 15, None):
            with self.subTest(version=version):
                self.assertFalse(check_metadata(sample(ProductVersion=version), "fixture")["metadata_match"])

    def test_ios_version_is_not_macos(self):
        self.assertEqual(check_metadata(sample(ProductName="iPhone OS"), "fixture")["reason"],
                         "not_macos_product")

    def test_missing_or_invalid_build(self):
        for build in ("", "unknown", "24A" + "1" * 40, None, 123):
            with self.subTest(build=build):
                self.assertEqual(check_metadata(sample(ProductBuildVersion=build), "fixture")["reason"],
                                 "invalid_build_label")

    def test_non_dictionary(self):
        self.assertEqual(check_metadata(["15.0"], "fixture")["reason"], "metadata_not_dictionary")

    def cli(self, argv):
        result = io.StringIO()
        with contextlib.redirect_stdout(result):
            rc = main(argv)
        return rc, json.loads(result.getvalue())

    def test_xml_and_binary_files_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            for fmt in (plistlib.FMT_XML, plistlib.FMT_BINARY):
                p = Path(td) / "version.plist"
                original = plistlib.dumps(sample(), fmt=fmt)
                p.write_bytes(original)
                rc, result = self.cli(["--plist", str(p)])
                self.assertEqual(rc, 0)
                self.assertTrue(result["metadata_match"])
                self.assertEqual(p.read_bytes(), original)

    def test_wrong_major_cli_status(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "version.plist"
            p.write_bytes(plistlib.dumps(sample(ProductVersion="13.4")))
            rc, result = self.cli(["--plist", str(p)])
            self.assertEqual(rc, 1)
            self.assertEqual(result["reason"], "target_major_mismatch")

    def test_missing_and_malformed_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "version.plist"
            self.assertEqual(self.cli(["--plist", str(p)])[0], 1)
            p.write_bytes(b"not a plist")
            self.assertEqual(self.cli(["--plist", str(p)])[0], 1)
            p.write_bytes(b'<?xml version="1.0"?><plist><dict>')
            self.assertEqual(self.cli(["--plist", str(p)])[0], 1)

    def test_size_bound(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "version.plist"
            p.write_bytes(b"x" * 65537)
            rc, result = self.cli(["--plist", str(p)])
            self.assertEqual(rc, 1)
            self.assertEqual(result["reason"], "metadata_read_error")

    def test_live_refuses_non_mac(self):
        with patch("macos15_metadata.platform.system", return_value="Linux"):
            rc, result = self.cli(["--live"])
        self.assertEqual(rc, 1)
        self.assertFalse(result["metadata_match"])

    def test_live_wrong_major_stays_negative(self):
        with patch("macos15_metadata.live_metadata", return_value=sample(ProductVersion="13.4")):
            rc, result = self.cli(["--live"])
        self.assertEqual(rc, 1)
        self.assertFalse(result["metadata_match"])

    def test_conflicting_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ambiguous.plist"
            p.write_bytes(b'<?xml version="1.0"?><plist version="1.0"><dict>'
                          b'<key>ProductName</key><string>macOS</string>'
                          b'<key>ProductVersion</key><string>13.4</string>'
                          b'<key>ProductVersion</key><string>15.4.1</string>'
                          b'<key>ProductBuildVersion</key><string>24E263</string>'
                          b'</dict></plist>')
            rc, result = self.cli(["--plist", str(p)])
            self.assertEqual(rc, 1)
            self.assertEqual(result["reason"], "metadata_read_error")
            self.assertIsNone(result["runtime_compatible"])

    def test_live_uses_only_official_sw_vers_and_keeps_labels(self):
        outputs = [subprocess.CompletedProcess([], 0, stdout=value + "\n")
                   for value in ("macOS", "15.4.1", "24E263")]
        with patch("macos15_metadata.platform.system", return_value="Darwin"), \
                patch("macos15_metadata.subprocess.run", side_effect=outputs) as run:
            result = live_metadata()
        self.assertEqual(result, sample())
        self.assertEqual([x.args[0] for x in run.call_args_list],
                         [["/usr/bin/sw_vers", "-productName"],
                          ["/usr/bin/sw_vers", "-productVersion"],
                          ["/usr/bin/sw_vers", "-buildVersion"]])
        self.assertTrue(all(x.kwargs["check"] and x.kwargs["timeout"] == 5
                            for x in run.call_args_list))

    def test_live_errors_do_not_produce_success(self):
        for error in (subprocess.TimeoutExpired(["sw_vers"], 5),
                      subprocess.CalledProcessError(1, ["sw_vers"]),
                      FileNotFoundError("sw_vers")):
            with self.subTest(error=type(error).__name__):
                with patch("macos15_metadata.platform.system", return_value="Darwin"), \
                        patch("macos15_metadata.subprocess.run", side_effect=error):
                    rc, result = self.cli(["--live"])
                self.assertEqual(rc, 1)
                self.assertEqual(result["reason"], "metadata_read_error")
                self.assertIsNone(result["runtime_compatible"])

    def test_actual_cli_exit_code_json_and_unchanged_input(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "version.plist"
            program = Path(__file__).with_name("macos15_metadata.py")
            for meta, expected in ((sample(), 0), (sample(ProductVersion="13.4"), 1)):
                with self.subTest(expected=expected):
                    original = plistlib.dumps(meta, fmt=plistlib.FMT_BINARY)
                    p.write_bytes(original)
                    result = subprocess.run([sys.executable, str(program), "--plist", str(p)],
                                            text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    self.assertEqual(result.stderr, "")
                    receipt = json.loads(result.stdout)
                    self.assertEqual(receipt["metadata_match"], expected == 0)
                    self.assertIsNone(receipt["runtime_compatible"])
                    self.assertEqual(p.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
