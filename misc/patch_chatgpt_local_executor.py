"""Patch the packaged Electron asar for the iPadOS chroot keychain surface.

The native remote-control-device-key.node addon stores the Local Work executor
installation id with SecItem* (data-protection keychain). That API returns
errSecNotAvailable (-25291) in this Ventura-on-iPadOS environment even after
the legacy login keychain and securityd are working. The JavaScript caller
already has a file-persisted UUID fallback for platforms without a Mac
keychain; use it only when the native keychain call fails.

Keep the replacement exactly the same byte length so the asar header/offsets
and ElectronAsarIntegrity hash remain unchanged. This does not touch signing
keys, real account credentials, or any conversation/database content.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path


ORIGINAL = (
    b'getOrCreateMacInstallationId(e,t){let r=this.getAddon().getOrCreateMacInstallationId;'
    b'if(null==r)throw Error("Mac installation ID storage is unavailable");return r(e,t)}'
)

# Native keychain unavailable/denied/rejected -> return the caller-provided
# persistent UUID. Any unexpected failure is contained in this one method.
REPLACEMENT_CODE = (
    b'getOrCreateMacInstallationId(e,t){try{let r=this.getAddon().getOrCreateMacInstallationId;'
    b'if(!r)return t;let n=r(e,t);return n&&n.catch?n.catch(()=>t):n}catch{return t}}'
)


def main(src: str, dst: str) -> int:
    src_path, dst_path = Path(src), Path(dst)
    b = src_path.read_bytes()
    assert len(ORIGINAL) >= len(REPLACEMENT_CODE)
    replacement = REPLACEMENT_CODE + b" " * (len(ORIGINAL) - len(REPLACEMENT_CODE))
    assert len(replacement) == len(ORIGINAL)
    assert b.count(ORIGINAL) == 1, b.count(ORIGINAL)
    out = b.replace(ORIGINAL, replacement)
    assert len(out) == len(b)

    # Electron verifies both the header hash in Info.plist and each packed
    # file's SHA-256/4-MiB blocks. Update only the metadata of the one JS file.
    _, header_pickle_size, _, header_string_size = struct.unpack_from("<4I", b, 0)
    assert header_string_size == struct.unpack_from("<4I", out, 0)[3]
    old_header = b[16 : 16 + header_string_size]
    old_header_hash = hashlib.sha256(old_header).hexdigest()
    assert old_header_hash == "4538c9cd0e42216f2a016284f6307093cc5482885120371618ed785d599bd893"
    parsed = json.loads(old_header)
    serialized_old = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False).encode("ascii")
    assert serialized_old == old_header, (len(serialized_old), len(old_header))
    base = 8 + header_pickle_size
    entry = parsed["files"][".vite"]["files"]["build"]["files"]["early-bootstrap-601-123723b3f74b8be0.js"]
    assert int(entry["offset"]) == 10927697 and entry["size"] == 5344244
    data = out[base + int(entry["offset"]) : base + int(entry["offset"]) + entry["size"]]
    blocks = entry["integrity"].pop("blocks", None)
    assert blocks is not None and entry["integrity"]["blockSize"] == 4194304
    entry["integrity"]["hash"] = hashlib.sha256(data).hexdigest()
    entry["integrity"]["blocks"] = [
        hashlib.sha256(data[i : i + 4194304]).hexdigest()
        for i in range(0, len(data), 4194304)
    ]
    header = json.dumps(parsed, separators=(",", ":"), ensure_ascii=False).encode("ascii")
    assert len(header) == len(old_header)
    out = out[:16] + header + out[16 + len(old_header):]
    assert len(out) == len(b)
    header_hash = hashlib.sha256(header).hexdigest()
    print("old_asarsha256", hashlib.sha256(b).hexdigest())
    print("new_asarsha256", hashlib.sha256(out).hexdigest())
    print("old_integrity_header_sha256", old_header_hash)
    print("new_integrity_header_sha256", header_hash)
    print("modified_entry_hash", entry["integrity"]["hash"])
    print("modified_entry_blocks", entry["integrity"]["blocks"])
    print("files", len(parsed["files"]))
    print("replacement_bytes", len(ORIGINAL), "padding", len(ORIGINAL) - len(REPLACEMENT_CODE))
    dst_path.write_bytes(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
