# Reverse Engineering

A hands-on notebook for learning reverse engineering: executable formats, static
and dynamic analysis, and the small tools that make both less tedious.

Everything here is written against files I own or software that ships under a
permissive licence, and the scripts use only the Python standard library.

## Contents

### Formats

| File | Covers |
| --- | --- |
| `docs/elf-format.md` | ELF: `e_ident`, header fields, sections vs segments |
| `docs/pe-format.md` | PE: DOS/NT headers, `e_lfanew`, section table, imports |
| `docs/macho-format.md` | Mach-O: magics, fat binaries, load commands, `LC_MAIN` |

### Analysis

| File | Covers |
| --- | --- |
| `docs/x86-64-basics.md` | registers, flags, addressing modes, `lea`, syscall |
| `docs/calling-conventions.md` | System V vs Microsoft x64 vs AArch64 |
| `docs/disassembly-idioms.md` | loops, switches, string routines, vtables, hand-written tells |
| `docs/compiler-optimizations.md` | what `-O2` and `-s` remove, and how to reproduce it |
| `docs/anti-analysis.md` | anti-debug, timing checks, VM detection, packing |
| `docs/dynamic-analysis.md` | gdb/lldb sessions, tracing, preload hooks, Frida |

### Practice

| File | Covers |
| --- | --- |
| `docs/tooling-cheatsheet.md` | the commands worth memorising, by phase |
| `docs/radare2-workflow.md` | r2/rizin navigation, analysis, patching, batch use |
| `docs/ghidra-workflow.md` | import, decompiler discipline, scripting, headless |
| `docs/learning-path.md` | staged study order with checkpoints |
| `docs/notes-template.md` | the per-target notes shape used here |
| `docs/ethics-and-legal.md` | scope, authorisation, sample handling, disclosure |
| `notes/ls.md` | worked case study: `/bin/ls` on macOS, using the notes template |
| `practice/hello.c` | key-check target to disassemble at `-O0` and `-O2` |
| `scripts/practice_solution.md` | the walkthrough: real arm64 `-O0` and `-O2` disassembly |

## Scripts

Standard library only, Python 3.9+.

| Script | Purpose |
| --- | --- |
| `scripts/elf_header.py` | ELF header and section table |
| `scripts/elf_symbols.py` | `.dynsym` / `.symtab` with bind, type, size, undefined flag |
| `scripts/section_entropy.py` | Shannon entropy per ELF section, a packer heuristic |
| `scripts/macho_header.py` | Mach-O header, load commands, optional sections, fat slices |
| `scripts/pe_header.py` | PE32/PE32+ headers, data directories, section permissions |
| `scripts/hexdump.py` | offset / hex / ASCII dump with byte ranges |
| `scripts/byte_histogram.py` | byte frequency and whole-file entropy, optional sliding window |
| `scripts/search_bytes.py` | hex/ASCII/UTF-16 pattern search with offsets and context |
| `scripts/strings_extract.py` | ASCII and UTF-16LE string extraction |

```bash
python3 scripts/elf_header.py /bin/ls          # macOS: use scripts/macho_header.py
python3 scripts/macho_header.py /bin/ls --sections
python3 scripts/section_entropy.py ./firefox
python3 scripts/pe_header.py ./setup.exe
python3 scripts/search_bytes.py ./sample --hex 7f454c46 --context 8
```

## Tests

The parser tests build synthetic ELF and PE fixtures in a temp directory, then run
each script as a subprocess, so no binaries are committed.

```bash
make test          # python3 -m unittest discover -s tests -v
```

`.github/workflows/tests.yml` runs the same target on push and pull request
(Python 3.9 and 3.12).

## Practice target

```bash
make practice       # build/hello-O0, with symbols
make practice-opt   # build/hello-O2, optimised and stripped
objdump -d -M intel build/hello-O0 | sed -n '/<check>:/,/^$/p'
```

`check` exists as a function at `-O0` and is inlined away at `-O2`. Diff the two
listings and note where the key constants end up.

## Scope

This is a study repo, not a toolkit. The scripts exist to make binary structure
visible, so that when Ghidra or r2 shows the same thing the mental model already
exists. See `docs/ethics-and-legal.md` for what is in scope.
