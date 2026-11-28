# Mach-O format notes

Mach-O is the macOS and iOS container. Compared with ELF it has no section table
at the file level: everything hangs off a list of **load commands**, and sections
live inside segments.

## Magic numbers

| Magic (hex) | Meaning |
| --- | --- |
| `feedface` | 32-bit, big-endian |
| `cefaedfe` | 32-bit, little-endian |
| `feedfacf` | 64-bit, big-endian |
| `cffaedfe` | 64-bit, little-endian |
| `cafebabe` | fat / universal binary (big-endian header) |
| `bebafeca` | fat binary, little-endian header |

A universal binary is a small table of architecture slices, each of which is a
complete Mach-O. Any tool that stops after the fat header tells you nothing
useful: pick a slice and analyse that.

## mach_header_64

```c
uint32_t magic;        // 0xfeedfacf
int32_t  cputype;      // 0x01000007 x86-64, 0x0100000c ARM64
int32_t  cpusubtype;
uint32_t filetype;     // 2 MH_EXECUTE, 6 MH_DYLIB, 8 MH_BUNDLE
uint32_t ncmds;        // number of load commands
uint32_t sizeofcmds;   // total bytes of all load commands
uint32_t flags;        // 0x1 NOUNDEFS, 0x20000 PIE
uint32_t reserved;
```

Load commands follow immediately, each starting with `cmd` and `cmdsize`. Walk
them by size, never by a fixed stride.

## Load commands worth knowing

| Command | Purpose |
| --- | --- |
| `LC_SEGMENT_64` (0x19) | a segment plus the sections inside it |
| `LC_SYMTAB` (0x2) | offsets of the symbol and string tables |
| `LC_DYSYMTAB` (0xb) | dynamic symbol table ranges |
| `LC_LOAD_DYLIB` (0xc) | linked library, with its path inline |
| `LC_LOAD_DYLINKER` (0xe) | which dynamic linker loads it |
| `LC_MAIN` (0x80000028) | entry point as a *file offset*, not a virtual address |
| `LC_UNIXTHREAD` (0x5) | older entry-point form, with an initial register state |
| `LC_CODE_SIGNATURE` (0x1d) | offset and size of the code signature |
| `LC_RPATH` (0x8000001c) | runtime search path |

`LC_MAIN` giving a file offset is the detail that surprises people coming from
ELF: there `e_entry` is a virtual address.

## Segments and sections

Segment names are prefixed with two underscores and are conventionally uppercase;
sections inside them are lowercase without the prefix:

| Segment | Sections | Contents |
| --- | --- | --- |
| `__TEXT` | `__text`, `__cstring`, `__const` | code, string literals, constants |
| `__DATA` | `__data`, `__bss`, `__objc_*` | writable data, Objective-C metadata |
| `__DATA_CONST` | `__got`, `__const` | read-only after fixups (hardened runtimes) |
| `__LINKEDIT` | — | symbol tables, signature, fixup chains |

`__LINKEDIT` is usually the last segment and holds what tools need but the
program does not map: symbol tables, the code signature, and dyld info.

PIE is the default (`MH_PIE` in `flags`), so virtual addresses shift per run.
Record file offsets when you want a stable reference.

## Symbols and strings

```bash
nm -m "$BIN"          # symbols with sizes and types
nm -nm "$BIN" | head  # values with declared types
strings -a "$BIN" | grep -i http
otool -L "$BIN"       # linked libraries
otool -l "$BIN"       # load commands
```

A dylib's exported names (`LC_DYSYMTAB`) survive stripping better than locals,
which is the same asymmetry as `.dynsym` vs `.symtab` in ELF.

## Signing and the shared cache

- `codesign -dvvv "$BIN"` shows the identity, the team identifier, and the
  hardened-runtime flag. Signed code cannot be patched in place without
  re-signing (`codesign -f -s -`), and hardened binaries refuse `DYLD_INSERT`.
- System binaries are not individual files on disk: they live in the dyld shared
  cache. `otool -l /bin/ls` still describes the load commands, but most of the
  code is elsewhere, which is why static analysis of Apple's own binaries looks
  odd.
- `dyld_info -fixups` (or `jtool2`) is needed to resolve chained fixups on
  modern binaries; older tools report no relocation data.

## Typical first pass on macOS

```bash
file "$BIN"                 # architecture, PIE, dynamic linker
otool -hv "$BIN"            # header: filetype, flags, command count
otool -l "$BIN" | grep -A4 LC_SEGMENT_64 | head -40
otool -L "$BIN"             # what it links against
nm -m "$BIN" | grep ' T '   # exported text symbols
```

Then the same static and dynamic workflow as on Linux, with `lldb` instead of
`gdb`.
