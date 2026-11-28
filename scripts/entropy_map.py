#!/usr/bin/env python3
"""Map Shannon entropy across a file, block by block.

Whole-file entropy hides the interesting shape: a normal executable with a
compressed payload appended is only slightly more random overall, but the
payload stands out as a solid run of high-entropy blocks. This is the cheap
version of the picture a packer-unpacking tool draws.

A block size around the section or page size (0x200 to 0x1000) is the useful
range. Smaller blocks find compressed literals; larger ones find archives.

Usage:
    python3 scripts/entropy_map.py sample.bin
    python3 scripts/entropy_map.py sample.bin --block 0x1000 --threshold 7.0
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path


def number(text: str) -> int:
    value = text.strip().lower()
    scale = 1
    for suffix, factor in (("kb", 1024), ("mb", 1024**2), ("k", 1024), ("m", 1024**2)):
        if value.endswith(suffix):
            value, scale = value[: -len(suffix)], factor
            break
    return int(value, 0) * scale


def shannon(data: bytes) -> float:
    if not data:
        return 0.0
    total = len(data)
    counts = Counter(data)
    value = -sum((n / total) * math.log2(n / total) for n in counts.values())
    return value if value > 0.0 else 0.0


def blocks(data: bytes, size: int) -> list[dict]:
    out = []
    for start in range(0, len(data), size):
        chunk = data[start : start + size]
        out.append(
            {"offset": start, "size": len(chunk), "entropy": round(shannon(chunk), 6)}
        )
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--block", type=number, default=0x200, help="block size")
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="only list blocks at or above this entropy",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    if args.block <= 0:
        print("error: --block must be positive", file=sys.stderr)
        return 1

    data = args.file.read_bytes()
    if not data:
        print("error: empty file", file=sys.stderr)
        return 1

    rows = blocks(data, args.block)
    overall = shannon(data)
    scores = [row["entropy"] for row in rows]
    peak = max(scores)
    mean = sum(scores) / len(scores)
    hot = [row for row in rows if row["entropy"] >= (args.threshold or 0.0)]

    if args.json:
        print(
            json.dumps(
                {
                    "file": str(args.file),
                    "size": len(data),
                    "block": args.block,
                    "overall": round(overall, 6),
                    "mean": round(mean, 6),
                    "max": round(peak, 6),
                    "blocks": hot,
                },
                indent=2,
            )
        )
        return 0

    print(f"file        {args.file} ({len(data)} bytes, {len(rows)} blocks of 0x{args.block:x})")
    print(f"entropy     overall {overall:.3f}  mean {mean:.3f}  max {peak:.3f}")
    if args.threshold is not None:
        print(f"blocks      {len(hot)} at or above {args.threshold:.3f}")

    print(f"\n{'offset':<12}{'size':>7}{'entropy':>9}  map")
    for row in hot:
        bar = "#" * max(1, round(40 * row["entropy"] / 8.0))
        print(
            f"0x{row['offset']:08x}{row['size']:>7}{row['entropy']:>9.3f}  {bar}"
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
