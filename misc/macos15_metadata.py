#!/usr/bin/env python3
"""Read-only macOS 15 metadata audit. This is not a boot or compatibility test."""
from __future__ import annotations

import argparse
import json
import platform
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

TARGET_MAJOR = 15
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:\.(0|[1-9][0-9]*))?\Z")
BUILD = re.compile(r"[0-9]+[A-Z][0-9]+[a-z]?\Z")
PRODUCTS = {"macOS", "Mac OS X"}


def check_metadata(meta: object, source: str) -> dict:
    """Validate labels only; never treat a matching label as runtime evidence."""
    result = {
        "target_major": TARGET_MAJOR,
        "source": source,
        "metadata_match": False,
        "runtime_compatible": None,
    }
    if not isinstance(meta, dict):
        return {**result, "reason": "metadata_not_dictionary"}
    name, version, build = (meta.get(k) for k in
                            ("ProductName", "ProductVersion", "ProductBuildVersion"))
    if not isinstance(name, str) or name not in PRODUCTS:
        return {**result, "reason": "not_macos_product"}
    if not isinstance(version, str) or len(version) > 32 or not VERSION.fullmatch(version):
        return {**result, "reason": "invalid_product_version"}
    if not isinstance(build, str) or len(build) > 32 or not BUILD.fullmatch(build):
        return {**result, "reason": "invalid_build_label"}
    result.update(product=name, product_version=version, product_build=build)
    if version.split(".")[0] != str(TARGET_MAJOR):
        return {**result, "reason": "target_major_mismatch"}
    return {**result, "metadata_match": True, "reason": "metadata_only"}


class UniqueKeysDict(dict):
    """Reject ambiguous plist dictionaries rather than silently accepting the last value."""

    def __setitem__(self, key, value):
        if key in self:
            raise ValueError("duplicate metadata key")
        super().__setitem__(key, value)


def read_plist(path: Path) -> object:
    # Accept one explicit metadata file; do not walk, modify, or mount a system.
    if not path.is_file():
        raise ValueError("input must be an existing metadata file")
    with path.open("rb") as f:
        data = f.read(65537)
    if len(data) > 65536:
        raise ValueError("metadata file exceeds 64 KiB")
    return plistlib.loads(data, dict_type=UniqueKeysDict)


def live_metadata() -> dict:
    if platform.system() != "Darwin":
        raise ValueError("live metadata requires a macOS host")
    keys = {"ProductName": "-productName", "ProductVersion": "-productVersion",
            "ProductBuildVersion": "-buildVersion"}
    return {k: subprocess.run(["/usr/bin/sw_vers", flag], check=True,
                              capture_output=True, text=True, timeout=5).stdout.strip()
            for k, flag in keys.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plist", type=Path, help="explicit, lawfully obtained metadata plist")
    mode.add_argument("--live", action="store_true", help="read official sw_vers on this Mac")
    args = parser.parse_args(argv)
    source = "live_macos_host" if args.live else "provided_plist"
    try:
        metadata = live_metadata() if args.live else read_plist(args.plist)
        result = check_metadata(metadata, source)
    except (OSError, ValueError, OverflowError, TypeError, plistlib.InvalidFileException,
            subprocess.SubprocessError, ExpatError, RecursionError) as exc:
        result = {"target_major": TARGET_MAJOR, "source": source, "metadata_match": False,
                  "runtime_compatible": None, "reason": "metadata_read_error",
                  "error_type": type(exc).__name__}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["metadata_match"] else 1


if __name__ == "__main__":
    sys.exit(main())
