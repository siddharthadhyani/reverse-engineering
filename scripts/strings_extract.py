#!/usr/bin/env python3
"""Extract ASCII and UTF-16LE strings from any file, with offsets.

`strings` already does this; the point of the script is that the extraction
rule is visible and adjustable, which matters when you need to change what
counts as printable.

Usage:
    python3 scripts/strings_extract.py sample.bin --min-length 6
    python3 scripts/strings_extract.py sample.bin --utf16 --grep token
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

UTF16LE = re.compile(rb"(?:[\x20-\x7e]\x00){4,}")


def ascii_runs(data: bytes, min_length: int) -> list[tuple[int, str]]:
    found = []
    run_start = None
    for i, byte in enumerate(data):
        printable = 0x20 <= byte <= 0x7E or byte in (0x09, 0x0A, 0x0D)
        if printable:
            if run_start is None:
                run_start = i
        elif run_start is not None:
            if i - run_start >= min_length:
                found.append((run_start, data[run_start:i].decode("latin-1")))
            run_start = None
    if run_start is not None and len(data) - run_start >= min_length:
        found.append((run_start, data[run_start:].decode("latin-1")))
    return found


def utf16_runs(data: bytes, min_length: int) -> list[tuple[int, str]]:
    found = []
    for match in UTF16LE.finditer(data):
        text = match.group().decode("utf-16-le", "replace").strip()
        if len(text) >= min_length:
            found.append((match.start(), text))
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--min-length", type=int, default=4)
    parser.add_argument("--utf16", action="store_true", help="also extract UTF-16LE")
    parser.add_argument("--grep", help="only print strings containing this text")
    args = parser.parse_args(argv)

    data = args.file.read_bytes()
    hits = ascii_runs(data, args.min_length)
    if args.utf16:
        hits += utf16_runs(data, args.min_length)
    hits.sort()

    shown = 0
    for offset, text in hits:
        if args.grep and args.grep.lower() not in text.lower():
            continue
        print(f"0x{offset:08x}  {text}")
        shown += 1

    print(f"\n{shown} string(s) from {len(data)} bytes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
