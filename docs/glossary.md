# Glossary

The terms these notes use without re-defining each time. Sorted alphabetically;
where a term belongs to one format, the note that covers it in depth is named.

| Term | Meaning |
| --- | --- |
| **ABI** | Application Binary Interface: calling convention, register use, struct layout, symbol naming. Two objects can be valid and still not link if their ABIs differ. See `calling-conventions.md`. |
| **AOT** | Ahead-of-time compilation to native code at build time. Dart (Flutter), Unity and Go all do this, which is why their shipped code has no bytecode left to decompile. |
| **ASLR** | Address space layout randomisation. The loader places segments at a random base per run, so absolute addresses from one session do not apply to the next. Record offsets and rebase. |
| **Base address / load address** | Where an image is mapped at runtime. Static analysis works in preferred (link-time) addresses; a debugger reports runtime ones. The difference is the same constant for the whole image. |
| **Basic block** | A straight-line run of instructions with one entry and one exit. The nodes of a control-flow graph, and the unit most diffing and signature tools work in. |
| **.bss** | Writable data that has no file image: zero-initialised globals. Its section header has a size but no useful `sh_offset`. |
| **Bytecode** | Instructions for a virtual machine rather than a CPU: JVM, DEX, CIL, WebAssembly, Python. Portable, and usually carrying more metadata than native code. See `other-containers.md`. |
| **CFG / CFI** | Control-flow guard (Windows) and control-flow integrity (Clang): indirect-call targets are checked against a table. Usually visible in the disassembly as a call through `__guard_check_icall`. |
| **COFF** | The object format PE inherited its header from. `objcopy` and `dumpbin` still use the name. |
| **Constant folding** | The compiler evaluates a constant expression at build time and emits the result. Why a key can appear as immediates and why an inlined function leaves no call site. |
| **Dead code** | Code present in the image but not reachable from the entry point. An exported function whose only caller was inlined is the common case, and it looks identical to a function that runs. |
| **Disassembler vs decompiler** | A disassembler turns bytes into instructions; a decompiler turns instructions into C-like pseudo-code. The decompiler is a hypothesis, the disassembly is the evidence. |
| **Entry point** | Where the loader starts executing. Not the same as `main`: the C runtime runs first, and constructors/TLS callbacks run before `main` in some cases. |
| **Epilogue / prologue** | The stack-frame setup and teardown around a function. Their presence or absence is a quick signal of inlining and optimisation level. |
| **FDE / CIE** | Frame description entry and common information entry in `.eh_frame`: the start address, length and unwind recipe for one function. A function-boundary source that survives stripping. |
| **Fixup / relocation** | A placeholder that the loader or linker rewrites once the final address is known. In Mach-O, modern binaries store these as *chained* fixups in `__LINKEDIT`. |
| **FLIRT** | IDA's library-signature scheme: a byte pattern per function, generated from a known library, used to name library code inside a stripped binary. Ghidra and rizin have equivalents. |
| **Function boundary** | Where one function starts and ends. Recoverable from unwind tables even without symbols: `.pdata` on PE x64, `LC_FUNCTION_STARTS` on Mach-O, `.eh_frame` on ELF. |
| **GOT / PLT** | Global offset table and procedure linkage table. Indirect calls and data accesses that make position-independent code work; a very common place to set breakpoints. |
| **Hardened runtime** | macOS code-signing mode that refuses `DYLD_INSERT_LIBRARIES` and unsigned pages. Blocks the easy `LD_PRELOAD`-style hooking. |
| **IAT / ILT** | Import address table and import lookup table in PE. The loader fills the IAT with resolved addresses; the ILT usually survives in the file and names the functions. |
| **Inline hook** | Overwriting the first bytes of a function with a jump. Detected by comparing the on-disk bytes with the in-memory ones. |
| **Interposition** | Replacing a library function by arranging for your implementation to be resolved first: `LD_PRELOAD`, `DYLD_INSERT_LIBRARIES`. A non-destructive alternative to patching. |
| **Jump table** | An array indexed by a switch value, holding code addresses or (on arm64) the results themselves. Dense, contiguous cases produce one; sparse cases produce a compare chain. |
| **LC_ command** | A Mach-O load command: the format has no file-level section table, everything hangs off this list. |
| **mangling** | Encoding of type information into symbol names (`_Z3fooi`). Needed for C++/Rust symbols; `nm -C` or `c++filt` reverses it. |
| **Overlay** | Data appended after the last section of a PE or ELF file. Not mapped by the loader, so it is a common place for installers and droppers to hide a payload. |
| **Packer** | A wrapper that compresses or encrypts the real executable and unpacks it in memory. Tells: high entropy, a tiny import table, a writable executable section. |
| **Pclntab** | Go's program-counter line table, holding function names and source file paths. Why a stripped Go binary is still readable with `go tool nm`. |
| **PDB** | Windows program database: debug information in a separate file, referenced by a path that often survives in the PE debug directory. |
| **PIE** | Position-independent executable. `ET_DYN` in ELF, `MH_PIE` in Mach-O, `/DYNAMICBASE` in PE. Default almost everywhere, which is why addresses move. |
| **PT_ / segment** | A loader-visible region described by a program header. Permissions (R/W/X) live at this level. See `elf-format.md`. |
| **RTTI** | Run-time type information. C++ type names and class hierarchies that survive stripping, and the anchor for recovering vtables and method names. |
| **RVA** | Relative virtual address: an address minus the image base. PE stores RVAs in the headers, so they must be translated to file offsets through the section table, not used directly. |
| **Section** | A link-time region with a name and type (`.text`, `.rodata`). A section table can be absent at runtime; segments cannot. |
| **Shellcode** | Position-independent machine code intended to be injected rather than loaded as a file. Found by looking for `P`/`E` prologues in non-code sections. |
| **Signature matching** | Identifying a function by comparing its bytes or a structural hash against a known build, rather than by reading it. Strongest when the compiler version matches. |
| **Stack canary** | A random value placed before the return address and checked before returning (`__stack_chk_guard`). A reference to `__stack_chk_fail` marks a function that owns a local buffer. |
| **Stack frame** | The region of stack a function owns, addressed through `rbp`/`x29`. Optimised code often omits it and uses `rsp`/`sp` offsets instead. |
| **Stub / thunk** | A short trampoline that jumps to the real target: a PLT entry, an import thunk, or a packer's jump into its own unpacked code. |
| **syscall** | The transition into the kernel. In static analysis, `syscall`/`svc`/`int 0x80` with a constant register setup is the most reliable label you get in a stripped binary. |
| **TLS callback** | A function the loader runs for thread-local storage setup, before and independently of the entry point. A known anti-analysis hiding place. |
| **Unpacking** | Running (or emulating) a packed sample until the original code is in memory, then dumping and fixing up the image. |
| **Unwind info** | Metadata that tells an unwinder how to restore registers and frames: `.eh_frame`/`.eh_frame_hdr` on ELF, `.pdata` on PE x64, `__unwind_info` on Mach-O. Also a function map. |
| **vtable** | Array of function pointers used for C++ dynamic dispatch. In a decompiler it appears as repeated loads of `[obj+0x0]` followed by indirect calls. |
| **WASM** | WebAssembly: a stack-machine bytecode with an explicit import list. The imports are its whole interface with the host, which makes triage straightforward. |
| **White-box crypto** | An implementation that folds the key into large lookup tables so no key exists in memory as bytes. Recognisable by table-driven rounds in a small number of functions. |
| **Xref** | Cross reference: an instruction or data entry that refers to a given address, string or symbol. The link between a string and the code that uses it. |
| **YARA** | A rule language for matching byte patterns and strings in files, with conditions and metadata. Used to encode and test what a sample has in common with others. |

## Reading the notes

- Format details: `elf-format.md`, `pe-format.md`, `macho-format.md`.
- Instruction level: `x86-64-basics.md`, `calling-conventions.md`,
  `disassembly-idioms.md`.
- Behaviour and evasion: `dynamic-analysis.md`, `anti-analysis.md`,
  `compiler-optimizations.md`.
- Trying it on a new file: `static-triage.md`, `symbol-recovery.md`.
- Other containers and platforms: `other-containers.md`, `mobile-apps.md`.
- Changing behaviour: `patching-binaries.md`, `dynamic-analysis.md`.
- Wire formats and algorithms: `network-protocols.md`, `crypto-in-binaries.md`.
- Hostile samples: `malware-analysis.md`, `ethics-and-legal.md`.
