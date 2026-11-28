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

## Sections worth measuring

- Entropy per section: packed or encrypted payloads sit near 8.0 bits/byte.
- Virtual size a lot smaller than raw size: padding someone did not remove.
- A section name that is not one the linker emits (`UPX0`, `.aspack`, random
  bytes): a packer stub left behind.

## Further reading

- Microsoft's PE format specification (the field tables are the same ones the
  Windows loader uses).
- `dumpbin /headers`, `objdump -x`, and PE-bear all print this structure.
