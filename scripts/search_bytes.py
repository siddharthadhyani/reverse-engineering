#!/usr/bin/env python3
"""Find byte or text patterns in a binary, with offsets and context.

Useful when a string reference or a known opcode sequence has to be located
without a disassembler.

Usage:
    python3 scripts/search_bytes.py sample.bin --hex 7f454c46
    python3 scripts/search_bytes.py sample.bin --ascii "http://" --context 16
    python3 scripts/search_bytes.py sample.bin --utf16 "error" --ignore-case
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PRINTABLE = set(range(0x20, 0x7F))


def build_pattern(args: argparse.Namespace) -> bytes | None:
    if args.hex:
        cleaned = re.sub(r"[^0-9a-fA-F]", "", args.hex)
        if len(cleaned) % 2:
            raise ValueError("hex pattern needs an even number of digits")
        return bytes.fromhex(cleaned)
    if args.ascii:
        return args.ascii.encode("utf-8")
    if args.utf16:
        return args.utf16.encode("utf-16-le")
    return None


def context_text(data: bytes, start: int, end: int, before: int, after: int) -> str:
    lo = max(0, start - before)
    hi = min(len(data), end + after)
    chunk = data[lo:hi]
    text = "".join(chr(b) if b in PRINTABLE else "." for b in chunk)
    return f"[{text}]"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--hex", help="hex byte pattern, spaces allowed")
    group.add_argument("--ascii", help="ASCII text")
    group.add_argument("--utf16", help="UTF-16LE text")
    parser.add_argument("--ignore-case", action="store_true")
    parser.add_argument("--context", type=int, default=0, help="bytes of context")
    parser.add_argument("--max", type=int, default=50, help="stop after N matches")
    args = parser.parse_args(argv)

    data = args.file.read_bytes()
    pattern = build_pattern(args)
    if pattern is None or not pattern:
        print("error: empty pattern", file=sys.stderr)
        return 1

    flags = re.IGNORECASE if args.ignore_case else 0
    regex = re.compile(re.escape(pattern), flags)

    hits = 0
    for match in regex.finditer(data):
        suffix = ""
        if args.context:
            suffix = "  " + context_text(
                data, match.start(), match.end(), args.context, args.context
            )
        print(f"0x{match.start():08x}{suffix}")
        hits += 1
        if hits >= args.max:
            print(f"stopped at --max {args.max}", file=sys.stderr)
            break

    print(f"\n{hits} match(es) for {pattern.hex()}", file=sys.stderr)
    return 0 if hits else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
