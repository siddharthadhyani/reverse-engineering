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
| `docs/other-containers.md` | Java, DEX, .NET, WebAssembly, Python bytecode, firmware |
| `docs/mobile-apps.md` | APK/DEX/smali, JNI, Frida, IPA, Swift and ObjC metadata |

### Analysis

| File | Covers |
| --- | --- |
| `docs/static-triage.md` | the first hour: four questions, time boxes, escalation |
| `docs/glossary.md` | the vocabulary used across every other note |
| `docs/x86-64-basics.md` | registers, flags, addressing modes, `lea`, syscall |
| `docs/calling-conventions.md` | System V vs Microsoft x64 vs AArch64 |
| `docs/disassembly-idioms.md` | loops, switches, string routines, vtables, hand-written tells |
| `docs/symbol-recovery.md` | what survives stripping: exports, unwind tables, RTTI, signatures |
| `docs/compiler-optimizations.md` | what `-O2` and `-s` remove, and how to reproduce it |
| `docs/anti-analysis.md` | anti-debug, timing checks, VM detection, packing |
| `docs/crypto-in-binaries.md` | algorithm constants, modes, key sources, hand-rolled crypto |
| `docs/patching-binaries.md` | branch patches, address-to-offset, signatures, checksums |
| `docs/dynamic-analysis.md` | gdb/lldb sessions, tracing, preload hooks, Frida |
| `docs/network-protocols.md` | capture, framing, protobuf/gRPC, replay and mock servers |

### Practice

| File | Covers |
| --- | --- |
| `docs/tooling-cheatsheet.md` | the commands worth memorising, by phase |
| `docs/radare2-workflow.md` | r2/rizin navigation, analysis, patching, batch use |
| `docs/ghidra-workflow.md` | import, decompiler discipline, scripting, headless |
| `docs/learning-path.md` | staged study order with checkpoints |
| `docs/python-for-re.md` | writing and extending the scripts, and how they are tested |
| `docs/notes-template.md` | the per-target notes shape used here |
| `docs/ethics-and-legal.md` | scope, authorisation, sample handling, disclosure |
| `docs/malware-analysis.md` | lab isolation, static/dynamic passes, YARA, reporting |
| `notes/ls.md` | worked case study: `/bin/ls` on macOS, using the notes template |
| `notes/practice-target.md` | case study of `practice/hello.c`, with the recovered key |
| `notes/idioms-target.md` | case study of `practice/idioms.c`: jump table, `cinc`, folding |
| `practice/hello.c` | key-check target to disassemble at `-O0` and `-O2` |
| `practice/idioms.c` | jump tables, byte loops, vectorised string code |
| `scripts/practice_solution.md` | the walkthrough: real arm64 `-O0` and `-O2` disassembly |

## Scripts

Standard library only, Python 3.9+.

| Script | Purpose |
| --- | --- |
| `scripts/elf_header.py` | ELF header and section table |
| `scripts/elf_segments.py` | program headers: `PT_LOAD` permissions, sizes, `GNU_STACK` |
| `scripts/elf_symbols.py` | `.dynsym` / `.symtab` with bind, type, size, undefined flag |
| `scripts/section_entropy.py` | Shannon entropy per ELF section, a packer heuristic |
| `scripts/macho_header.py` | Mach-O header, load commands, optional sections, fat slices |
| `scripts/pe_header.py` | PE32/PE32+ headers, data directories, section permissions |
| `scripts/pe_imports.py` | import descriptors, DLLs, function names and ordinals |
| `scripts/hexdump.py` | offset / hex / ASCII dump with byte ranges |
| `scripts/byte_histogram.py` | byte frequency and whole-file entropy, optional sliding window |
| `scripts/entropy_map.py` | entropy per block, to find where a file stops looking like code |
| `scripts/search_bytes.py` | hex/ASCII/UTF-16 pattern search with offsets and context |
| `scripts/strings_extract.py` | ASCII and UTF-16LE string extraction |

The scripts that produce numbers or tables take `--json` (`byte_histogram`,
`section_entropy`, `entropy_map`, `elf_symbols`, `elf_segments`, `pe_imports`),
so results can be piped into `jq` instead of scraped from fixed-width columns.

```bash
python3 scripts/elf_header.py /bin/ls          # macOS: use scripts/macho_header.py
python3 scripts/elf_segments.py /bin/ls        # segments, not sections
python3 scripts/macho_header.py /bin/ls --sections
python3 scripts/section_entropy.py ./firefox --min-size 0x1000
python3 scripts/pe_header.py ./setup.exe
python3 scripts/pe_imports.py ./setup.exe
python3 scripts/entropy_map.py ./sample --block 0x1000 --threshold 7.0
python3 scripts/search_bytes.py ./sample --hex "7f 45 ?? 46" --context 8
python3 scripts/hexdump.py ./sample --offset 0x400 --collapse
python3 scripts/strings_extract.py ./sample --unique --min-length 6
```

## Tests

The parser tests build synthetic ELF, PE and Mach-O fixtures in a temp directory,
then run each script as a subprocess, so no binaries are committed.

```bash
make test          # python3 -m unittest discover -s tests -v
make check         # compile every script without running it
```

`.github/workflows/tests.yml` runs both targets on push and pull request, on
Linux with Python 3.9 and 3.12 and on macOS with 3.12.

## Practice target

```bash
make practice       # build/hello-O0, with symbols
make practice-opt   # build/hello-O2, optimised and stripped
make practice-idioms # build/idioms and build/idioms-O2
objdump -d -M intel build/hello-O0 | sed -n '/<check>:/,/^$/p'
```

`check` exists as a function at `-O0` and is inlined away at `-O2`. Diff the two
listings and note where the key constants end up; `notes/practice-target.md`
records one pass through the exercise, including the key.

`practice/idioms.c` covers the patterns in `docs/disassembly-idioms.md`: a dense
`switch`, a byte-counting loop and a branch-free copy, built at `-O0` and `-O2`.

## Scope

This is a study repo, not a toolkit. The scripts exist to make binary structure
visible, so that when Ghidra or r2 shows the same thing the mental model already
exists. See `docs/ethics-and-legal.md` for what is in scope.
