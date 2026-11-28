#!/usr/bin/env python3
"""Byte frequency table and whole-file entropy.

Entropy close to 8.0 bits/byte over a whole file means compressed or encrypted
content. A histogram that is flat everywhere and a large file size together are
the usual signature of an embedded archive or an encrypted blob.

Usage:
    python3 scripts/byte_histogram.py sample.bin
    python3 scripts/byte_histogram.py sample.bin --top 20 --sliding 0x1000
    python3 scripts/byte_histogram.py sample.bin --json | jq .entropy
    python3 scripts/byte_histogram.py sample.bin --fail-over 7.5  # exit 2 if packed
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path


def number(text: str) -> int:
    return int(text, 0)


def entropy(counts: Counter, total: int) -> float:
    if total == 0:
        return 0.0
    value = -sum((n / total) * math.log2(n / total) for n in counts.values())
    # A single distinct value sums to -0.0, which formats as "-0.000".
    return value if value > 0.0 else 0.0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--top", type=int, default=12, help="how many bytes to list")
    parser.add_argument(
        "--sliding",
        type=number,
        default=None,
        help="also report entropy of each block of this size",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit the same numbers as JSON, for triage scripts",
    )
    parser.add_argument(
        "--fail-over",
        type=float,
        default=None,
        metavar="BITS",
        help="exit 2 when entropy is at or above BITS (default: never fail)",
    )
    args = parser.parse_args(argv)

    data = args.file.read_bytes()
    if not data:
        print("error: empty file", file=sys.stderr)
        return 1

    counts = Counter(data)
    total = len(data)
    score = entropy(counts, total)
    packed = args.fail_over is not None and score >= args.fail_over

    if args.json:
        report: dict[str, object] = {
            "file": str(args.file),
            "size": total,
            "entropy": round(score, 6),
            "distinct": len(counts),
            "zeros": counts.get(0, 0),
            "top": [
                {"byte": value, "count": count, "share": count / total}
                for value, count in counts.most_common(args.top)
            ],
        }
        if args.sliding:
            blocks = []
            for start in range(0, total, args.sliding):
                chunk = data[start : start + args.sliding]
                blocks.append(
                    {
                        "offset": start,
                        "entropy": round(entropy(Counter(chunk), len(chunk)), 6),
                    }
                )
            report["blocks"] = blocks
        print(json.dumps(report, indent=2))
        return 2 if packed else 0

    print(f"file        {args.file} ({total} bytes)")
    print(f"entropy     {score:.3f} bits/byte "
          f"(max 8.000, {len(counts)} distinct values)")
    print(f"zeros       {counts.get(0, 0)} ({counts.get(0, 0) / total:.1%})")

    print(f"\n{'byte':<8}{'count':>10}{'share':>9}  histogram")
    for value, count in counts.most_common(args.top):
        bar = "#" * max(1, round(40 * count / total))
        shown = chr(value) if 0x20 <= value <= 0x7E else "."
        print(f"0x{value:02x} {shown:>3} {count:>10}{count / total:>9.2%}  {bar}")

    if args.sliding:
        block = args.sliding
        print(f"\n{'offset':<10}{'entropy':>9}")
        for start in range(0, total, block):
            chunk = data[start : start + block]
            print(f"0x{start:08x}{entropy(Counter(chunk), len(chunk)):>9.3f}")

    if packed:
        print(
            f"entropy {score:.3f} is at or above --fail-over {args.fail_over}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
