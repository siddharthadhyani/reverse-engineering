# Recovering symbols

"Stripped" removes one table, not every name. Most real binaries still contain
several independent naming sources, and finding them is usually cheaper than
renaming functions one at a time.

## What stripping actually removes

| Platform | Removed | Kept |
| --- | --- | --- |
| ELF | `.symtab` and `.strtab` | `.dynsym` exports, imports, `.eh_frame`, `.init_array` |
| Mach-O | the local symbol table | exports in `LC_DYLD_EXPORTS_TRIE`, `LC_FUNCTION_STARTS`, ObjC/Swift metadata |
| PE | COFF symbol table | export directory, import directory, `.pdata` unwind entries, RTTI |

So the first question is not "what is this function called" but "which table is
still there". Dump all of them before starting to rename.

```bash
python3 scripts/elf_symbols.py sample          # dynsym, with sizes and binding
python3 scripts/macho_header.py sample         # commands: exports trie, function starts
python3 scripts/pe_imports.py sample           # imported names, by DLL
readelf -SW sample | grep -E 'symtab|eh_frame|init_array'
```

## Naming sources, strongest first

### Exported names

Exports exist for the loader, so they survive. A statically linked helper library
will therefore export everything it meant to share, even inside an otherwise
stripped executable.

```bash
nm -D --defined-only libfoo.so        # ELF
objdump -p app.exe | sed -n '/Export Table/,$p'
nm -gU app                            # Mach-O, external symbols only
```

### Unwind and function-start tables

These exist to let the runtime unwind the stack, which means they describe every
function that can throw, and often every function at all.

- **PE x64**: the `.pdata` section is an array of `RUNTIME_FUNCTION`
  (`begin`, `end`, `unwind info`). Every non-leaf function has one, so the array is
  a complete function boundary list even in a stripped binary.
- **ELF**: `.eh_frame` holds FDEs with start address and length. Compile with
  exceptions enabled (the default for C++) and almost everything appears.
- **Mach-O**: `LC_FUNCTION_STARTS` is a run of ULEB128 deltas from the text start.

Boundaries are not names, but they are the skeleton onto which everything else
attaches: string references, imports, and RTTI.

### RTTI and language metadata

C++ type information names classes, and virtual dispatch needs it.

| ABI | Marker | Recovery |
| --- | --- | --- |
| Itanium (GCC/Clang) | `_ZTI`, `_ZTS`, `_ZTV` | `c++filt` the symbols, then find vtables in `.data.rel.ro` |
| MSVC | `.?AV<Class>@@` type descriptors, `RTTICompleteObjectLocator` | search for `.?AV`, follow the locator to the vtable |
| Objective-C | `__objc_classlist`, `__objc_methname` | `class-dump`, `otool -ov` |
| Swift | `$s` mangled names, `__swift5_*` sections | `swift demangle`, `nm -nm` |
| Go | `runtime.pclntab` with file paths and function names | `go tool nm`, GoReSym |
| Rust | v0 mangling (`_RNv...`) | `rustfilt`, `c++filt` with a recent binutils |

Objective-C and Swift are the biggest win in practice: class names, method
selectors, and property names are all readable strings in a stripped iOS binary.

### String references

A message is usually referenced by exactly the function that prints it.

```bash
python3 scripts/search_bytes.py sample --hex "<address bytes>" --context 16
# or, in r2:
#   iz~usage
#   axt @ str.usage
```

Prefer the reference over the string. `"invalid key"` might be in a table of
unused messages; the code that loads its address is the function that prints it.

### Import stubs and thunks

Every `call` to a stub tells you the callee without needing a symbol for the
caller. Group functions by the imports they use: a function that calls
`recv`, `memcmp` and `free` is a protocol handler before you read a line of it.

## Library identification

When most of the binary is a known library, identify the library and inherit all
its names at once.

| Tool | Method | Note |
| --- | --- | --- |
| IDA FLIRT (`sigmake`, `.sig`) | byte-pattern signatures per function | strongest on static libc and common runtimes |
| Ghidra FID | function hashes from a known library | ships with some library databases |
| rizin `zign` / `zfs` | function signature database | command-line, scriptable |
| BinDiff, Diaphora | structural diff against a known build | also good for patch analysis |
| Lumina / public symbol servers | hash lookup | needs network, so not for isolated samples |

The cheap version needs no tool: build the likely library version yourself, match
function count and size distribution, and confirm a few by disassembly. That is
enough to name `memcpy` when the compiler inlined it everywhere.

Signatures fail on code compiled with a different optimisation level, and on the
parts a vendor patched. Expect to identify a library, not every function in it.

## Heuristics worth knowing

| Pattern | Likely meaning |
| --- | --- |
| `endbr64` (`f3 0f 1e fa`) at a function start | indirect-call target under CET; also a reliable function boundary |
| `push rbp; mov rbp, rsp` | frame setup, common at `-O0` and on older compilers |
| `sub rsp, imm` with no frame pointer | leaf or optimised function |
| `adrp`/`add` pair on arm64 | address of a global or string; the immediate is the page offset |
| reference to `__stack_chk_fail` | function has a local buffer, so it parses or copies |
| reference to `__cxa_throw`/`_Unwind_Resume` | C++ error path; the throw site names the error |
| `call [reg+offset]` after a load from an object | virtual call; the object's first field is the vtable |
| loop with a fixed small bound and byte loads | string or key comparison, see `disassembly-idioms.md` |

These narrow the search; they do not replace reading the code. A jump table also
looks like an indirect call until you check what is being indexed.

## Recovering signatures

A function's argument count is recoverable from its call sites and from what it
touches before its first branch:

1. Count the registers written immediately before the `call`: System V uses
   `rdi rsi rdx rcx r8 r9` for integers, Microsoft x64 uses `rcx rdx r8 r9` and a
   32-byte shadow space, AArch64 uses `x0` to `x7`.
2. Look for stack arguments above the return address (System V) or above the
   shadow space (Microsoft x64).
3. Check whether the return value in `rax`/`x0` is used. A function whose result is
   ignored may be `void`, or the caller may just discard it.
4. Variadic functions on System V set `al` to the number of vector registers used;
   a `mov al, 0` before a `call` is a strong hint of `printf`-style code.

Argument *types* are harder. Widths come from the instructions: `movzx`/`ldrb`
imply a byte, `movsxd` a signed int, `cbz w0` a 32-bit compare.

## Keeping the names

Auto-generated names (`sub_401000`, `fcn.00401000`) are placeholders, not
findings. Keep a mapping in the notes file:

| Address | Name | Evidence |
| --- | --- | --- |
| `0x4011a0` | `parse_header` | references `"bad magic"`, called once from entry |
| `0x401420` | `key_check` | loops 8 times, compares against immediates |

Rules that keep this honest:

- Rename only what you can justify in one line. "Looks like" is not evidence.
- Record the reason, not just the name; the reason is what a reviewer checks.
- Keep the address in the name when exporting to a decompiler, so a stale name
  after a new build is obvious rather than silently wrong.

## Verification

- Compile the suspected source at the same optimisation level and compare the
  function count and order. With the same compiler version the code is often
  near-identical, which is also how you confirm a candidate library version.
- Cross-check two naming sources. A string reference and an unwind-table boundary
  agreeing on one function is much stronger than either alone.
- Treat a recovered name as a hypothesis until the function's behaviour matches
  it. A function called `decrypt` that never writes memory is not decrypting.
