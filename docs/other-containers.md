# Other containers

Not every target is native code in ELF, PE or Mach-O. A large share of the files
worth reading are bytecode for a managed runtime, a firmware image, or an archive
with an executable inside it. The method does not change; the header layout and
the tooling do.

## Identify first

Read the first bytes and match the magic, not the file extension. Extensions lie,
and several formats share a beginning.

| Magic (hex or ASCII) | Format | First thing to try |
| --- | --- | --- |
| `ca fe ba be` + version pair | Java class file | `javap -p -c` |
| `ca fe ba be` + arch count | Mach-O universal binary | `lipo -info`, `scripts/macho_header.py` |
| `de 78 0a` (`dex\n`) + version | Android DEX | `dexdump -d`, jadx |
| `50 4b 03 04` (`PK`) | ZIP, APK, JAR, IPA, XAPK, OOXML | `unzip -l`, then recurse |
| `4d 5a` (`MZ`) | PE, but check for a CLI header | `python3 scripts/pe_header.py` |
| `00 61 73 6d` (`\0asm`) | WebAssembly module | `wasm-objdump -x`, `wasm2wat` |
| `1b 4c 75 61` (`\x1bLua`) | Lua bytecode | `luac -l`, version-matched |
| `46 4f 52 31` (`FOR1`) | Erlang BEAM (IFF) | `beam_lib`, `:beam_disasm` |
| `1f 8b` | gzip stream | `gzip -dc`, `binwalk` |
| `37 7a bc af 27 1c` | 7-Zip archive | `7z l`, `7z x` |
| `fd 37 7a 58 5a 00` | xz stream | `xz -dc` |
| `68 73 71 73` (`hsqs`) | squashfs (little-endian) | `unsquashfs -l` |
| `27 05 19 56` | U-Boot uImage | `dumpimage -l`, then strip 64-byte header |
| `85 19` at a node offset | JFFS2 erase block | `jefferson`, `binwalk -e` |
| `!<arch>` | Unix `ar` archive | `ar t`, `ar x` |

Two formats deserve a warning:

- **`CAFEBABE` is overloaded.** A Java class file follows it with a minor and a
  major version (`00 00 00 34` is Java 8, `00 00 00 3d` is 13). A universal Mach-O
  follows it with a big-endian count of architectures, usually a small number such
  as `00 00 00 02`. The bytes after the magic are the discriminator.
- **PE is a container for more than native code.** A .NET assembly is a valid PE
  whose optional header points at a CLI header, which in turn points at metadata
  starting with `BSJB`. If `scripts/pe_header.py` shows a data directory at index
  14 (the COM descriptor) that is non-zero, switch tools.

## Managed runtimes

### Java class files and JARs

A class file is a constant pool followed by methods whose bodies are stack-machine
bytecode. The constant pool is the interesting part: it holds every string,
method and field name the class refers to, even when the code is obfuscated.

```bash
javap -p -c -constants Foo.class      # members, disassembly, constants
unzip -l app.jar                      # what is inside, before extracting
javap -p -c -classpath app.jar com.example.Main
```

Decompilers (CFR, Procyon, jadx for DEX) produce readable Java, but treat their
output as a hypothesis: exception tables and `finally` blocks are reconstructed,
and obfuscators exploit exactly that ambiguity.

### Android DEX

An APK is a ZIP with `classes*.dex`, native libraries under `lib/<abi>/`, and
`resources.arsc`. The manifest is binary XML, not text.

```bash
unzip -l app.apk
apkanalyzer manifest print app.apk   # or: aapt2 dump xmltree app.apk --file AndroidManifest.xml
jadx -d out app.apk                  # resources + Java-like output
dexdump -d classes.dex | less        # smali-level truth, no decompiler
```

`RegisterNatives` in JNI hides the link between a Java method and its native
implementation: the names live in a table built at runtime, so the shared library
shows only `JNI_OnLoad` and a registration array. That is a static-analysis wall,
not a packer.

### .NET assemblies

The CLI header locates metadata: type definitions, method signatures, and IL
bodies. `BSJB` at the metadata root is the signature to search for.

```bash
# Windows: ildasm /out=out.il app.exe
# cross-platform:
ilspycmd -p -o out app.dll
monodis --output=out.il app.exe
```

Obfuscators rename types to unprintable characters and encrypt strings. The
metadata still has to describe every call site, so method references and import
tables usually survive.

### Python, Lua and other bytecode

Python `.pyc` files start with a four-byte magic whose first two bytes change per
version, then four flag bytes and a timestamp or source hash. Version mismatch is
the most common failure: a decompiler built for 3.8 will produce nonsense on 3.11.

```bash
python3 -c "import dis, marshal, sys; f=open('app.pyc','rb'); f.read(16); dis.dis(marshal.load(f))"
pycdc app.pyc            # or decompyle3 / uncompyle6 for older versions
luac -l -l app.luac      # Lua listing with constants
```

`co_filename` and docstrings survive in `.pyc`, which is often more useful than
the bytecode itself.

## WebAssembly

`\0asm` plus a version, then sections: types, imports, functions, memory, globals,
exports, code, data. Names are optional and usually stripped in release builds.

```bash
wasm-objdump -x module.wasm    # sections, imports, exports, function sizes
wasm2wat module.wasm           # text form
wasm-decompile module.wasm     # C-like output
```

A wasm module's imports are its entire interface with the host: `env.memory`,
`wasi_snapshot_preview1.fd_write`, and so on. That import list is the triage
answer, in the same way a PE import table is.

## Archives, installers and self-extractors

Recurse until the contents stop changing format:

```bash
unzip -l installer.exe
binwalk installer.exe                       # embedded signatures and offsets
binwalk -e --run-as=root installer.exe      # extract, on a copy
7z l installer.exe                          # many installers are 7z or cab inside
```

A ZIP with one `stored` (uncompressed) member is the usual self-extracting
layout; the member is often the real PE. Overlay data after the last section of a
PE is the same idea without a container header.

## Firmware images

Firmware is a sequence of containers, each with its own header and checksum. Work
from the outside in and record offsets at every layer.

```bash
binwalk -e firmware.bin                     # squashfs, cramfs, JFFS2, uImage
unsquashfs -l -d /tmp/rootfs squashfs.img   # list before extracting
dumpimage -l uImage                         # header fields: load/entry address, type
```

Two practical notes: squashfs is usually little-endian but big-endian variants
exist, and U-Boot headers add 64 bytes before the payload, so every offset inside
the image is shifted by that amount when you switch tools.

## Bytecode is still code

The habits transfer unchanged:

- Recover strings and constants before reading control flow; bytecode makes this
  easier than machine code, because constants are a table, not an addressing mode.
- Cross references are explicit in most bytecode formats. Use them.
- Treat decompiler output as a claim. Check the disassembly when a construct looks
  too clean, especially around exception handling, `switch`, and dead code.
- Record the runtime version. Bytecode is not portable across versions, and a
  one-version mismatch explains most "decompiler is broken" results.

What does not transfer: calling conventions, stack frames, and instruction
selection. Those are replaced by the runtime's own conventions, which are usually
documented and easier to learn than an ABI.

## What leaks source

| Container | Leak | Why it survives |
| --- | --- | --- |
| Java class | `LineNumberTable`, `LocalVariableTable`, source file name | debug info is optional but often left on |
| .NET | PDB path, method names, string literals | metadata is needed at runtime |
| Python `.pyc` | `co_filename`, docstrings, variable names | part of the code object |
| WebAssembly | name section, if not stripped | toolchains emit it by default |
| Kotlin | `kotlin.Metadata` annotation | required for reflection |
| Swift | mangled names containing module and type | required for runtime dispatch |
| Go | `runtime.pclntab` with file paths and function names | needed for stack traces |

None of these are guaranteed. Their absence is a signal too: a Java class with no
line numbers, a .NET assembly with unprintable type names, or a Go binary with a
scrubbed pclntab has been deliberately prepared for you.
