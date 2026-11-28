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
