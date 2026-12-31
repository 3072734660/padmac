"""Convert an explicit, saved BGRA8 frame file to PNG (offline, no capture).

    python3 misc/macws_frame_to_png.py INPUT_FRAME OUTPUT_PNG

Input contains a 16-byte little-endian header followed by padded BGRA rows.
Valid conversions atomically replace an existing distinct output file.
"""

import binascii
import os
import stat
import struct
import sys
import tempfile
import zlib

MAGIC = 0x564E4346
MAX_EDGE = 32768
MAX_PIXELS = 32_000_000
MAX_PAYLOAD = 256 * 1024 * 1024


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(
        ">I", binascii.crc32(body) & 0xFFFFFFFF
    )


def read_png(input_path):
    if not os.path.isfile(input_path):
        raise ValueError("input must be a regular frame file")
    with open(input_path, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("input must be a regular frame file")
        header = source.read(16)
        if len(header) != 16:
            raise ValueError("frame header is incomplete")
        magic, width, height, stride = struct.unpack("<IIII", header)
        if (magic != MAGIC or not width or not height or
                width > MAX_EDGE or height > MAX_EDGE or
                width * height > MAX_PIXELS or stride < width * 4 or
                stride * height > MAX_PAYLOAD):
            raise ValueError("invalid or oversized frame header")
        if info.st_size < 16 + stride * height:
            raise ValueError("frame payload is incomplete")
        compressed = bytearray()
        encoder = zlib.compressobj(level=6)
        for _ in range(height):
            bgra = bytearray(source.read(stride))
            if len(bgra) != stride:
                raise ValueError("frame payload is incomplete")
            rgba = bgra[:width * 4]
            blue = rgba[0::4]
            rgba[0::4] = rgba[2::4]
            rgba[2::4] = blue
            compressed.extend(encoder.compress(b"\x00" + rgba))
        compressed.extend(encoder.flush())
        after = os.fstat(source.fileno())
        if (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("frame changed during reading; save a stable copy")

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr)
    png += png_chunk(b"IDAT", compressed)
    png += png_chunk(b"IEND", b"")
    return png, width, height


def convert(input_path, output_path):
    if os.path.exists(output_path) and os.path.samefile(input_path, output_path):
        raise ValueError("input and output must be distinct files")
    png, width, height = read_png(input_path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", prefix=".frame-png-",
                dir=os.path.dirname(os.path.abspath(output_path)), delete=False) as dest:
            temporary = dest.name
            dest.write(png)
        os.replace(temporary, output_path)
        temporary = None
    finally:
        if temporary is not None:
            os.unlink(temporary)
    return width, height


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if len(argv) != 2:
        print("usage: python3 misc/macws_frame_to_png.py INPUT_FRAME OUTPUT_PNG", file=sys.stderr)
        return 2
    try:
        width, height = convert(argv[0], argv[1])
    except (OSError, ValueError) as error:
        print(f"frame conversion failed: {error}", file=sys.stderr)
        return 1
    print(f"wrote {argv[1]}: {width}x{height} RGBA")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
