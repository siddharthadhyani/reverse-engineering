# Writing these scripts

Every tool in `scripts/` follows the same shape, and the shape is the point:
the parsers are meant to be read while learning the format, not just run. This
note records the conventions so a new script looks like the others.

## Rules the scripts follow

1. **Standard library only, Python 3.9+.** No dependencies to install means the
   scripts run anywhere a Python does, including a target VM with no network.
2. **Read the file once, as bytes.** `Path.read_bytes()` then `struct.unpack_from`
   at offsets. Streaming adds state you do not need for a header, and slicing a
   `bytes` object is a copy you can live with.
3. **Decide class and endianness from the file, never from the extension.**
   `e_ident[4]`, the Mach-O magic, and the PE optional-header magic are the only
   trustworthy sources. A `.exe` can be a Mach-O and often is, in the middle of an
   exercise.
4. **Refuse what you cannot parse, and say why.** `ValueError("not an ELF file")`
   becomes `error: ...` on stderr and exit status 1. A parser that prints zeros
   for an unreadable file is worse than no parser.
5. **Check bounds before unpacking.** `struct.error` means the file is
   truncated or the offsets lie; both are findings, so catch it in `main` and
   report it rather than dumping a traceback.
6. **Trust the header's own sizes.** `e_shentsize`, `phentsize`, `SizeOfOptionalHeader`
   and `cmdsize` are what the format says to use. Hardcoded entry sizes are how
   the 64-bit and 32-bit paths silently swap, as the symbol table did before it
   was fixed.
7. **Two audiences, two outputs.** Human table by default, `--json` when the
   output feeds another tool. Diagnostics go to stderr so `... --json | jq` works.
8. **Exit status is part of the interface.** 0 success, 1 unusable input or
   nothing found, 2 reserved for a "found something you asked me to flag"
   answer such as `--fail-over`.

## Skeleton

```python
#!/usr/bin/env python3
"""One paragraph: what the structure is and why the tool exists.

Usage:
    python3 scripts/thing.py sample.bin
    python3 scripts/thing.py sample.bin --json
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path


def parse(data: bytes) -> list[dict]:
    if data[:4] != b"MAGIC":
        raise ValueError("not a Thing file")
    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    ...
    return [{"name": name, "offset": offset}]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    rows = parse(args.binary.read_bytes())
    if not rows:
        print("no entries found", file=sys.stderr)
        return 1

    print(f"{'name':<20}{'offset':>10}")
    for row in rows:
        print(f"{row['name'][:20]:<20}{row['offset']:>10x}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
```

`from __future__ import annotations` is there for the `list[dict]` hints on 3.9.

## Testing without committing samples

The suite does not need a real binary: `tests/fixtures.py` builds the smallest
file the parser will accept, as bytes, with `struct.pack`. Three rules for
fixtures:

- **Structurally valid, not runnable.** The ELF fixture has a header, a section
  table and a symbol table; it has never been executed and does not need to be.
- **Cover both classes when the parser branches.** A 64-bit-only fixture cannot
  catch a 32-bit field-order mistake, which is exactly what happened to
  `elf_symbols.py`.
- **Assert on the CLI, not the helper.** `tests/test_parsers.py` runs each script
  as a subprocess, so `argparse`, exit codes and stderr are covered along with the
  parsing.

```bash
make check        # every script compiles
make test         # subprocess tests over generated fixtures
```

## Where a new parser belongs

- Header or table of a known format: a new `scripts/<format>_<thing>.py`.
- A feature of an existing tool (a flag, a new sort order): extend that tool, and
  keep its json output in sync.
- Anything that inspects a running process: out of scope here. Dynamic analysis
  notes live in `docs/dynamic-analysis.md`; the scripts stay static and offline.
