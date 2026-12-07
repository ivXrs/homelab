#!/usr/bin/env python3
"""Strip metadata chunks (text, EXIF, timestamps) from PNG files.

PNG metadata can carry EXIF GPS coordinates, camera serials, author names and
editing history. This script rewrites a PNG keeping only the chunks needed to
render it (critical chunks plus colour/transparency/physical-size ancillaries)
and drops everything else. Pixel data (IDAT) is copied byte for byte, so the
image itself is unchanged.

Usage:
    python scripts/strip_png_metadata.py IN.png [OUT.png]   (OUT defaults to IN)
    python scripts/strip_png_metadata.py --check FILE.png ...   exit 1 if metadata found

`find_metadata_chunks()` is also used by scripts/build.py to refuse to build
when a PNG under shared/img/ still carries metadata.
"""
from __future__ import annotations

import hashlib
import struct
import sys
import zlib
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Chunks that must never be published: free text, EXIF and timestamps.
METADATA_CHUNKS = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}

# Chunks kept on rewrite: critical chunks plus those that affect rendering.
KEEP_CHUNKS = {
    b"IHDR", b"PLTE", b"IDAT", b"IEND",  # critical
    b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT",  # colour / transparency
    b"cICP", b"mDCV", b"cLLI",  # HDR colour signalling
    b"bKGD", b"pHYs",  # background, pixel aspect / DPI
    b"acTL", b"fcTL", b"fdAT",  # APNG animation
}


def iter_chunks(data: bytes):
    """Yield (type, raw_chunk_bytes) for every chunk, validating structure and CRC."""
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    pos = len(PNG_SIGNATURE)
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated chunk header")
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 12 + length
        if end > len(data):
            raise ValueError(f"truncated {ctype!r} chunk")
        body = data[pos + 8:pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length:end])
        if zlib.crc32(ctype + body) & 0xFFFFFFFF != crc:
            raise ValueError(f"bad CRC in {ctype!r} chunk")
        yield ctype, data[pos:end]
        pos = end
        if ctype == b"IEND":
            break


def find_metadata_chunks(path: Path) -> list[str]:
    """Return the names of metadata chunks present in a PNG (empty list if clean)."""
    return sorted({t.decode("latin-1") for t, _ in iter_chunks(path.read_bytes()) if t in METADATA_CHUNKS})


def idat_sha256(data: bytes) -> str:
    """SHA-256 over the concatenated IDAT payloads (the compressed pixel stream)."""
    h = hashlib.sha256()
    for ctype, raw in iter_chunks(data):
        if ctype == b"IDAT":
            h.update(raw[8:-4])
    return h.hexdigest()


def strip(data: bytes) -> tuple[bytes, list[str]]:
    """Return (clean_png_bytes, sorted names of dropped chunk types)."""
    out = [PNG_SIGNATURE]
    dropped: set[str] = set()
    for ctype, raw in iter_chunks(data):
        if ctype in KEEP_CHUNKS:
            out.append(raw)
        else:
            dropped.add(ctype.decode("latin-1"))
    return b"".join(out), sorted(dropped)


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--check":
        bad = 0
        for name in argv[1:]:
            found = find_metadata_chunks(Path(name))
            if found:
                bad += 1
                print(f"{name}: metadata chunks {', '.join(found)}")
            else:
                print(f"{name}: clean")
        return 1 if bad else 0
    if not 1 <= len(argv) <= 2:
        print(__doc__)
        return 2
    src = Path(argv[0])
    dst = Path(argv[1]) if len(argv) == 2 else src
    data = src.read_bytes()
    clean, dropped = strip(data)
    before, after = idat_sha256(data), idat_sha256(clean)
    if before != after:
        print("IDAT changed, refusing to write", file=sys.stderr)
        return 1
    dst.write_bytes(clean)
    print(f"{src} -> {dst}: {len(data)} -> {len(clean)} bytes")
    print(f"dropped chunk types: {', '.join(dropped) or 'none'}")
    print(f"IDAT sha256 before: {before}")
    print(f"IDAT sha256 after:  {after}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
