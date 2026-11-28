# Tooling cheatsheet

The commands I actually reach for, in the order I reach for them. Placeholders:
`$BIN` is the target, `$PID` is a running process.

## First look

```bash
file "$BIN"                  # container, architecture, stripped or not
ls -l "$BIN"                 # size, and whether permissions look odd
sha256sum "$BIN"             # record what you are looking at (shasum -a 256 on macOS)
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
4. Keep a notes file per target: entry point, imports, strings, hypotheses.
