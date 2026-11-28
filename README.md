# Reverse Engineering

A hands-on notebook for learning reverse engineering: executable formats, static
and dynamic analysis, and the small tools that make both less tedious.

Everything here is written against files I own or software that ships under a
permissive licence, and the scripts use only the Python standard library.

## Contents

| Path | What it covers |
| --- | --- |
| `docs/elf-format.md` | ELF layout: header, sections, segments |
| `docs/pe-format.md` | PE layout: DOS/NT headers, sections, imports |
| `docs/tooling-cheatsheet.md` | Commands for `file`, `strings`, `objdump`, `gdb`, `radare2`, `ghidra` |
| `docs/learning-path.md` | Suggested study order and practice targets |
| `scripts/elf_header.py` | Dump an ELF header and section table |
| `scripts/section_entropy.py` | Shannon entropy per section, a cheap packer heuristic |
| `scripts/strings_extract.py` | ASCII and UTF-16LE string extraction |
| `practice/hello.c` | Small key-check program to disassemble at `-O0` and `-O2` |

## Quick start

Python 3.9+, no third-party packages:

```bash
python3 scripts/elf_header.py /bin/ls
python3 scripts/section_entropy.py /bin/ls
python3 scripts/strings_extract.py /bin/ls --min-length 6
```

A target to practise on, built locally:

```bash
make -C practice && make -C practice opt
objdump -d -M intel build/hello-O2 | less
```

## Scope

This is a study repo, not a toolkit. The scripts exist to make binary structure
visible, so that when Ghidra or r2 shows the same thing the mental model already
exists.
