# PE format notes

PE (Portable Executable) is the Windows container. It is a DOS executable with a
pointer to a newer header bolted on the front, which is why every PE file still
starts with `MZ`.

## The three headers

| Header | Where | Purpose |
| --- | --- | --- |
| DOS header | offset 0 | `e_magic` = `MZ`; `e_lfanew` at offset 0x3C points to the NT headers |
| NT headers | `e_lfanew` | signature `PE\0\0`, then the COFF file header, then the optional header |
| Optional header | `e_lfanew + 24` | entry point, image base, section alignment, data directories |

`e_lfanew` is the field to trust when walking the file: nothing else has a fixed
offset once the DOS stub varies in size.

## COFF file header

```c
uint16_t Machine;              // 0x14C x86, 0x8664 x86-64, 0xAA64 ARM64
uint16_t NumberOfSections;
uint32_t TimeDateStamp;
uint32_t PointerToSymbolTable;
uint32_t NumberOfSymbols;
uint16_t SizeOfOptionalHeader;
uint16_t Characteristics;      // 0x0002 EXECUTABLE_IMAGE, 0x2000 DLL
```

## Why the section table needs `SizeOfOptionalHeader`

Section headers start at `e_lfanew + 24 + SizeOfOptionalHeader`. PE32 and PE32+
optional headers differ in size (and in image base width: 32-bit vs 64-bit), so
computing that offset by hand from a constant breaks on the other variant.

## Sections you will meet

- `.text` code, `.rdata` read-only data, `.data` initialised data, `.bss`
  uninitialised data.
- `.rsrc` resources: icons, manifests, version info, sometimes embedded payloads.
- `.reloc` base relocation table, present unless the image is linked `/FIXED`.
- `.tls` thread-local storage callbacks: a common place to hide early execution.

Each section header has `VirtualAddress`, `PointerToRawData`, and both a virtual
and raw size. The two size pairs are not interchangeable: `SizeOfRawData` is
padded to `FileAlignment` on disk, so the last bytes are filler, not data.

## Imports and exports

The optional header's data directories point at the import table (index 1) and
export table (index 0). Imports are the fastest summary of behaviour:

- `VirtualAlloc` + `VirtualProtect` + a jump is the shape of a shellcode loader.
- `CreateRemoteThread`, `WriteProcessMemory`, `OpenProcess` suggest injection.
- `IsDebuggerPresent`, `NtQueryInformationProcess`, `QueryPerformanceCounter`
  appear in anti-analysis code.

`LoadLibrary` + `GetProcAddress` with names built at runtime (or not in the
import table at all) means the real imports are resolved dynamically and static
tools will miss them.

### Walking the import table

The import directory is an array of 20-byte descriptors, terminated by an entry
of all zeros:

```c
uint32_t OriginalFirstThunk;  // RVA of the lookup table (ILT)
uint32_t TimeDateStamp;
uint32_t ForwarderChain;
uint32_t Name;                // RVA of the DLL name, ASCII, NUL-terminated
uint32_t FirstThunk;          // RVA of the address table (IAT)
```

For each descriptor, walk the thunk array at `OriginalFirstThunk`, falling back
to `FirstThunk` when it is zero. Entries are 8 bytes in PE32+ and 4 in PE32,
terminated by a zero entry. An entry with its top bit set imports by ordinal:
the low 16 bits are the ordinal and there is no name to find. Otherwise the
entry is an RVA of a hint/name record, which starts with two bytes of hint
followed by the NUL-terminated function name.

All of those values are RVAs, not file offsets, so each one has to be translated
through the section table: find the section that contains the RVA, subtract its
`VirtualAddress`, add its `PointerToRawData`. Reading at an RVA directly is the
most common way a hand-written PE parser produces plausible garbage, and it only
looks correct when the first section happens to start at the same file offset as
its virtual address.

```bash
python3 scripts/pe_imports.py ./sample.exe
```

Imports by ordinal (`GetProcAddress`-free, name-free) are normal against system
DLLs that export stable ordinals, and they hide intent from a name-based grep.
Cross-reference the ordinal against the DLL's export table before drawing
conclusions.

## Sections worth measuring

- Entropy per section: packed or encrypted payloads sit near 8.0 bits/byte.
- Virtual size a lot smaller than raw size: padding someone did not remove.
- A section name that is not one the linker emits (`UPX0`, `.aspack`, random
  bytes): a packer stub left behind.

## Further reading

- Microsoft's PE format specification (the field tables are the same ones the
  Windows loader uses).
- `dumpbin /headers`, `objdump -x`, and PE-bear all print this structure.
