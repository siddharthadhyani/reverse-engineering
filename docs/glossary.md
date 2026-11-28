# Glossary

The terms these notes use without re-defining each time. Sorted alphabetically;
where a term belongs to one format, the note that covers it in depth is named.

| Term | Meaning |
| --- | --- |
| **ABI** | Application Binary Interface: calling convention, register use, struct layout, symbol naming. Two objects can be valid and still not link if their ABIs differ. See `calling-conventions.md`. |
| **ASLR** | Address space layout randomisation. The loader places segments at a random base per run, so absolute addresses from one session do not apply to the next. Record offsets and rebase. |
| **Base address / load address** | Where an image is mapped at runtime. Static analysis works in preferred (link-time) addresses; a debugger reports runtime ones. The difference is the same constant for the whole image. |
| **.bss** | Writable data that has no file image: zero-initialised globals. Its section header has a size but no useful `sh_offset`. |
| **CFG / CFI** | Control-flow guard (Windows) and control-flow integrity (Clang): indirect-call targets are checked against a table. Usually visible in the disassembly as a call through `__guard_check_icall`. |
| **COFF** | The object format PE inherited its header from. `objcopy` and `dumpbin` still use the name. |
| **Disassembler vs decompiler** | A disassembler turns bytes into instructions; a decompiler turns instructions into C-like pseudo-code. The decompiler is a hypothesis, the disassembly is the evidence. |
| **Entry point** | Where the loader starts executing. Not the same as `main`: the C runtime runs first, and constructors/TLS callbacks run before `main` in some cases. |
| **Epilogue / prologue** | The stack-frame setup and teardown around a function. Their presence or absence is a quick signal of inlining and optimisation level. |
| **Fixup / relocation** | A placeholder that the loader or linker rewrites once the final address is known. In Mach-O, modern binaries store these as *chained* fixups in `__LINKEDIT`. |
| **GOT / PLT** | Global offset table and procedure linkage table. Indirect calls and data accesses that make position-independent code work; a very common place to set breakpoints. |
| **Hardened runtime** | macOS code-signing mode that refuses `DYLD_INSERT_LIBRARIES` and unsigned pages. Blocks the easy `LD_PRELOAD`-style hooking. |
| **IAT / ILT** | Import address table and import lookup table in PE. The loader fills the IAT with resolved addresses; the ILT usually survives in the file and names the functions. |
| **Inline hook** | Overwriting the first bytes of a function with a jump. Detected by comparing the on-disk bytes with the in-memory ones. |
| **LC_ command** | A Mach-O load command: the format has no file-level section table, everything hangs off this list. |
| **mangling** | Encoding of type information into symbol names (`_Z3fooi`). Needed for C++/Rust symbols; `nm -C` or `c++filt` reverses it. |
| **PIE** | Position-independent executable. `ET_DYN` in ELF, `MH_PIE` in Mach-O, `/DYNAMICBASE` in PE. Default almost everywhere, which is why addresses move. |
| **PT_ / segment** | A loader-visible region described by a program header. Permissions (R/W/X) live at this level. See `elf-format.md`. |
| **RVA** | Relative virtual address: an address minus the image base. PE stores RVAs in the headers, so they must be translated to file offsets through the section table, not used directly. |
| **Section** | A link-time region with a name and type (`.text`, `.rodata`). A section table can be absent at runtime; segments cannot. |
| **Shellcode** | Position-independent machine code intended to be injected rather than loaded as a file. Found by looking for `P`/`E` prologues in non-code sections. |
| **Stack frame** | The region of stack a function owns, addressed through `rbp`/`x29`. Optimised code often omits it and uses `rsp`/`sp` offsets instead. |
| **Stub / thunk** | A short trampoline that jumps to the real target: a PLT entry, an import thunk, or a packer's jump into its own unpacked code. |
| **syscall** | The transition into the kernel. In static analysis, `syscall`/`svc`/`int 0x80` with a constant register setup is the most reliable label you get in a stripped binary. |
| **TLS callback** | A function the loader runs for thread-local storage setup, before and independently of the entry point. A known anti-analysis hiding place. |
| **Unpacking** | Running (or emulating) a packed sample until the original code is in memory, then dumping and fixing up the image. |
| **vtable** | Array of function pointers used for C++ dynamic dispatch. In a decompiler it appears as repeated loads of `[obj+0x0]` followed by indirect calls. |

## Reading the notes

- Format details: `elf-format.md`, `pe-format.md`, `macho-format.md`.
- Instruction level: `x86-64-basics.md`, `calling-conventions.md`,
  `disassembly-idioms.md`.
- Behaviour and evasion: `dynamic-analysis.md`, `anti-analysis.md`,
  `compiler-optimizations.md`.
