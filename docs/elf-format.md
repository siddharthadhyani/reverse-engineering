# ELF format notes

ELF (Executable and Linkable Format) is the container used by Linux, the BSDs,
and most embedded targets. A file is three things at once: a header that says how
to read it, a table of sections used by the linker, and a table of segments used
by the loader.

## e_ident

The first 16 bytes are the same in every ELF file.

| Offset | Size | Meaning |
| --- | --- | --- |
| 0 | 4 | Magic `\x7fELF` |
| 4 | 1 | EI_CLASS: 1 = 32-bit, 2 = 64-bit |
| 5 | 1 | EI_DATA: 1 = little-endian, 2 = big-endian |
| 6 | 1 | EI_VERSION, always 1 |
| 7 | 1 | EI_OSABI (0 = System V) |
| 8 | 8 | Padding |

Two fields decide how to decode everything after byte 16, which is why every
parser starts by checking class and data encoding. Getting that wrong is the
usual reason a hand-written parser reports nonsense.

## 64-bit header (after e_ident)

```c
uint16_t e_type;      // 1 REL, 2 EXEC, 3 DYN (PIE / shared object), 4 CORE
uint16_t e_machine;   // 0x3E x86-64, 0x28 ARM, 0xB7 AArch64
uint32_t e_version;
uint64_t e_entry;     // virtual address of the entry point
uint64_t e_phoff;     // file offset of the program header table
uint64_t e_shoff;     // file offset of the section header table
uint32_t e_flags;
uint16_t e_ehsize;    // sizeof(header), 64
uint16_t e_phentsize;
uint16_t e_phnum;
uint16_t e_shentsize;
uint16_t e_shnum;
uint16_t e_shstrndx;  // index of the section that holds section names
```

The 32-bit layout is the same sequence with narrower fields (`e_entry`,
`e_phoff`, `e_shoff` are `uint32_t`).

## Sections vs segments

- **Sections** are for linking. `.text` is code, `.rodata` is read-only data,
  `.data` is writable data with a file image, `.bss` is writable data with no
  file image, `.symtab` / `.dynsym` are symbol tables, `.shstrtab` holds the
  names used in the section table.
- **Segments** (program headers) are for loading. One `PT_LOAD` segment can
  cover several sections. Mapping permissions (R, W, X) live here, not in the
  section table.

Stripped binaries drop `.symtab` and keep `.dynsym`, which is why you still see
imported function names but no local ones.

## Program header, 64-bit

There are `e_phnum` entries of `e_phentsize` bytes at `e_phoff`. The 64-bit
layout is:

```c
uint32_t p_type;    // 1 PT_LOAD, 2 PT_DYNAMIC, 3 PT_INTERP, 4 PT_NOTE
uint32_t p_flags;   // 4 R, 2 W, 1 X
uint64_t p_offset;  // file offset
uint64_t p_vaddr;   // virtual address
uint64_t p_paddr;   // physical address, usually irrelevant
uint64_t p_filesz;  // bytes on disk
uint64_t p_memsz;   // bytes in memory
uint64_t p_align;
```

In ELF32 the same fields appear in a different order: `p_type`, `p_offset`,
`p_vaddr`, `p_paddr`, `p_filesz`, `p_memsz`, `p_flags`, `p_align`. `p_flags`
ends up near the end rather than in second place, so a 64-bit format string
applied to a 32-bit file reads permissions from the middle of an address.

| `p_type` | Meaning |
| --- | --- |
| `PT_LOAD` | mapped from file; the only kind that contains code or data |
| `PT_DYNAMIC` | the `.dynamic` array: needed libraries, `DT_INIT`, `DT_NEEDED` |
| `PT_INTERP` | path of the dynamic loader (`ld-linux-x86-64.so.2`) |
| `PT_NOTE` | notes: build ID, GNU ABI tags |
| `PT_PHDR` | describes the program header table itself |
| `PT_GNU_STACK` | stack permissions; `RWX` here means an executable stack |
| `PT_GNU_RELRO` | region made read-only after relocation |

`p_filesz` smaller than `p_memsz` is normal and meaningful: the difference is
zero-filled `.bss`-style memory with no file image. `p_filesz` larger than
`p_memsz` is a malformation, and some packers use it to smuggle data past a
loader that trusts one size and a scanner that trusts the other.

A `PT_LOAD` that is both writable and executable is worth a second look; the
shell checks for it:

```bash
python3 scripts/elf_segments.py ./sample
```

## Section header, 64-bit

```c
uint32_t sh_name;      // offset into .shstrtab
uint32_t sh_type;      // 1 PROGBITS, 2 SYMTAB, 3 STRTAB, 8 NOBITS
uint64_t sh_flags;
uint64_t sh_addr;
uint64_t sh_offset;
uint64_t sh_size;
uint32_t sh_link;
uint32_t sh_info;
uint64_t sh_addralign;
uint64_t sh_entsize;
```

`SHT_NOBITS` sections such as `.bss` occupy memory but no file space, so reading
`sh_size` bytes at `sh_offset` is wrong for them. This is the second classic
parser bug.

## Things worth inspecting first

1. `e_type` and `e_machine`: what am I even looking at.
2. `e_entry` and the `PT_INTERP` segment: dynamically linked or static.
3. Section sizes: a tiny `.text` with a huge `.data` often means a packed stub.
4. Symbol tables: imports hint at what the program does (`socket`, `ptrace`).
5. High entropy in an executable section: compressed or encrypted payload.

## Further reading

- `man 5 elf` for the full field list on Linux.
- The System V ABI, processor supplement for your target architecture.
- `elf.h` in glibc: the constants in one place.
