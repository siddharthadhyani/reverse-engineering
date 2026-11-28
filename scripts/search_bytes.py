#!/usr/bin/env python3
"""Find byte or text patterns in a binary, with offsets and context.

Useful when a string reference or a known opcode sequence has to be located
without a disassembler.

Usage:
    python3 scripts/search_bytes.py sample.bin --hex 7f454c46
    python3 scripts/search_bytes.py sample.bin --hex "48 8b ?? 24"
    python3 scripts/search_bytes.py sample.bin --ascii "http://" --context 16
    python3 scripts/search_bytes.py sample.bin --utf16 "error" --ignore-case
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PRINTABLE = set(range(0x20, 0x7F))


def parse_hex(text: str) -> tuple[bytes, str]:
    """Turn a hex pattern into regex source, with ?? matching any byte.

    Accepts both `7f454c46` and `7f 45 ?? 46`, so a masked signature can be
    pasted in the shape it was found rather than rewritten byte by byte.
    """
    tokens = text.split()
    if len(tokens) <= 1:
        compact = re.sub(r"[^0-9a-fA-F?]", "", text)
        if len(compact) % 2:
            raise ValueError("hex pattern needs an even number of digits")
        tokens = [compact[i : i + 2] for i in range(0, len(compact), 2)]

    parts: list[bytes] = []
    for token in tokens:
        if token == "??":
            parts.append(b".")
        elif re.fullmatch(r"[0-9a-fA-F]{2}", token):
            # Escape literals: 0x2e would otherwise become a wildcard itself.
            parts.append(re.escape(bytes([int(token, 16)])))
        else:
            raise ValueError(f"bad hex byte {token!r}: use two hex digits or ??")
    return b"".join(parts), " ".join(tokens)


def build_pattern(args: argparse.Namespace) -> tuple[bytes, str]:
    """Return (regex source, label for the summary line)."""
    if args.hex:
        return parse_hex(args.hex)
    if args.ascii:
        literal = args.ascii.encode("utf-8")
        return re.escape(literal), literal.hex()
    literal = args.utf16.encode("utf-16-le")
    return re.escape(literal), literal.hex()


def context_bounds(start: int, end: int, before: int, after: int, size: int) -> tuple[int, int]:
    return max(0, start - before), min(size, end + after)


def context_text(data: bytes, lo: int, hi: int) -> str:
    text = "".join(chr(b) if b in PRINTABLE else "." for b in data[lo:hi])
    return f"[{text}]"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--hex", help="hex byte pattern, spaces allowed, ?? matches any byte"
    )
    group.add_argument("--ascii", help="ASCII text")
    group.add_argument("--utf16", help="UTF-16LE text")
    parser.add_argument("--ignore-case", action="store_true")
    parser.add_argument("--context", type=int, default=0, help="bytes of context")
    parser.add_argument(
        "--context-hex",
        action="store_true",
        help="print the context bytes as hex too (needs --context)",
    )
    parser.add_argument("--max", type=int, default=50, help="stop after N matches")
    args = parser.parse_args(argv)

    data = args.file.read_bytes()
    pattern, label = build_pattern(args)
    if not pattern:
        print("error: empty pattern", file=sys.stderr)
        return 1

    flags = re.IGNORECASE if args.ignore_case else 0
    flags |= re.DOTALL  # a ?? wildcard must be allowed to match 0x0a
    regex = re.compile(pattern, flags)

    hits = 0
    for match in regex.finditer(data):
        suffix = ""
        lo = hi = 0
        if args.context:
            lo, hi = context_bounds(
                match.start(), match.end(), args.context, args.context, len(data)
            )
            suffix = "  " + context_text(data, lo, hi)
        print(f"0x{match.start():08x}{suffix}")
        if args.context and args.context_hex:
            print(f"{'':<11}{data[lo:hi].hex()}")
        hits += 1
        if hits >= args.max:
            print(f"stopped at --max {args.max}", file=sys.stderr)
            break

    print(f"\n{hits} match(es) for {label}", file=sys.stderr)
    return 0 if hits else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
