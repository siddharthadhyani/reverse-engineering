#!/usr/bin/env python3
"""Extract ASCII and UTF-16LE strings from any file, with offsets.

`strings` already does this; the point of the script is that the extraction
rule is visible and adjustable, which matters when you need to change what
counts as printable.

Usage:
    python3 scripts/strings_extract.py sample.bin --min-length 6
    python3 scripts/strings_extract.py sample.bin --encoding both --grep token
    python3 scripts/strings_extract.py sample.bin --unique --min-length 6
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
    parser.add_argument(
        "--encoding",
        choices=("ascii", "utf16", "both"),
        default="ascii",
        help="which encodings to scan (default: ascii)",
    )
    parser.add_argument(
        "--utf16",
        action="store_true",
        help="shorthand for --encoding both",
    )
    parser.add_argument("--grep", help="only print strings containing this text")
    parser.add_argument(
        "--unique",
        action="store_true",
        help="collapse duplicates, keeping the first offset and a count",
    )
    args = parser.parse_args(argv)

    if args.min_length < 1:
        print("error: --min-length must be at least 1", file=sys.stderr)
        return 1

    data = args.file.read_bytes()
    encodings = {"both"} if args.utf16 else {args.encoding}
    hits: list[tuple[int, str]] = []
    if encodings & {"ascii", "both"}:
        hits += ascii_runs(data, args.min_length)
    if encodings & {"utf16", "both"}:
        hits += utf16_runs(data, args.min_length)
    hits.sort()

    if args.grep:
        needle = args.grep.lower()
        hits = [(offset, text) for offset, text in hits if needle in text.lower()]

    shown = 0
    if args.unique:
        first: dict[str, list[int]] = {}
        for offset, text in hits:
            if text in first:
                first[text][1] += 1
            else:
                first[text] = [offset, 1]
        for text, (offset, count) in sorted(first.items(), key=lambda item: item[1][0]):
            suffix = f"  (x{count})" if count > 1 else ""
            print(f"0x{offset:08x}  {text}{suffix}")
            shown += 1
    else:
        for offset, text in hits:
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
