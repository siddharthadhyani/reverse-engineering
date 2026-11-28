# Tooling cheatsheet

The commands I actually reach for, in the order I reach for them. Placeholders:
`$BIN` is the target, `$PID` is a running process.

## First look

```bash
file "$BIN"                  # container, architecture, stripped or not
ls -l "$BIN"                 # size, and whether permissions look odd
sha256sum "$BIN"             # record what you are looking at (shasum -a 256 on macOS)
```

## This repo's scripts

Use them when the standard tool is missing from the box, or when you want the
parsing rule visible rather than trusted. All are standard library only.

| Question | Command |
| --- | --- |
| what container is this | `python3 scripts/macho_header.py "$BIN" --sections` (Mach-O) |
| ELF header and sections | `python3 scripts/elf_header.py "$BIN"` |
| what does the loader map | `python3 scripts/elf_segments.py "$BIN"` |
| what does this import | `python3 scripts/pe_imports.py "$BIN"` |
| which symbols are big | `python3 scripts/elf_symbols.py "$BIN" --sort size` |
| is a section packed | `python3 scripts/section_entropy.py "$BIN" --min-size 0x1000` |
| where does it stop being code | `python3 scripts/entropy_map.py "$BIN" --block 0x1000` |
| text of interest | `python3 scripts/strings_extract.py "$BIN" --unique --min-length 6` |
| find a masked signature | `python3 scripts/search_bytes.py "$BIN" --hex "48 8b ?? 24" --context 8 --context-hex` |
| look at bytes | `python3 scripts/hexdump.py "$BIN" --offset 0x1000 --collapse` |

The analysis scripts emit `--json` for the cases where you would otherwise be
regexing a table:

```bash
python3 scripts/entropy_map.py "$BIN" --json | jq '.blocks[] | select(.entropy > 7)'
python3 scripts/pe_imports.py "$BIN" --json | jq -r '.[].functions[].name' | sort -u
```

## Static: structure

```bash
readelf -h  "$BIN"           # ELF header
readelf -S  "$BIN"           # section table
readelf -l  "$BIN"           # program headers / segments
readelf -d  "$BIN"           # dynamic section: needed libraries, RPATH
readelf -sW "$BIN" | head    # symbols, wide output

objdump -d --no-show-raw-insn -M intel "$BIN" | less   # disassembly
objdump -x "$BIN"            # everything at once
nm -C "$BIN"                 # demangled names, if not stripped
```

Windows targets, from Linux or macOS:

```bash
objdump -x "$BIN"            # PE headers and section table
strings -el "$BIN"           # UTF-16LE strings, where Windows keeps text
```

For Mach-O on macOS: `otool -l` (load commands), `otool -L` (linked libraries),
`nm -m`, and `codesign -dvvv` for signing metadata.

## Static: content

```bash
strings -n 6 -a "$BIN"       # printable runs, length >= 6
strings -n 6 -t x "$BIN"     # with file offsets, to jump to them later
grep -a -o 'https\?://[^"]*' "$BIN"
xxd "$BIN" | less            # hex view, or `xxd -s 0x1000 -l 256`
binwalk "$BIN"               # embedded files and archives (optional install)
```

## Dynamic: debugging

```bash
gdb -q "$BIN"
  (gdb) info functions
  (gdb) break *main+16
  (gdb) run
  (gdb) x/16i $pc
  (gdb) x/s $rdi
  (gdb) info registers
  (gdb) vmmap            # only with pwndbg / gef loaded
```

Attach to something already running: `gdb -p $PID`, then `info proc mappings`.

Trace without a debugger:

```bash
strace -f -e trace=file,network "$BIN"    # syscalls, Linux
ltrace -f "$BIN"                          # library calls, if installed
dtruss -f "$BIN"                          # macOS equivalent, needs sudo
```

## Dynamic: instrumentation

- `LD_PRELOAD=./hook.so "$BIN"` to interpose libc calls (Linux).
- `DYLD_INSERT_LIBRARIES=./hook.dylib "$BIN"` on macOS, with SIP limits.
- `frida-trace -f "$BIN" -i "recv*"` to log calls without writing a harness.

## Decompilers

- **Ghidra**: free, scriptable, good decompiler. `analyzeHeadless` runs it
  without the GUI, which is how you batch a directory of samples.
- **radare2 / rizin**: `r2 -A "$BIN"`, then `afl` (functions), `pdf @ main`,
  `iz` (strings in data), `axt @ sym.imp.malloc` (cross references).
- **Binary Ninja**, **IDA Free**: commercial, both have good HLIL / pseudocode.
- **objdump -d** plus patience: still the ground truth when a decompiler lies.

## Comparing builds

```bash
diff <(objdump -d old) <(objdump -d new)
bindiff / diaphora      # structural diff of two binaries, GUI tools
```

## Habits

1. Snapshot hashes before and after analysis.
2. Work on copies; never analyse the only copy of a sample.
3. Record offsets, not just names: symbol tables disappear after stripping.
4. Keep a notes file per target: entry point, imports, strings, hypotheses
   (`docs/notes-template.md`).
5. Prefer offsets over addresses, and rebase when a debugger reports different
   ones.
