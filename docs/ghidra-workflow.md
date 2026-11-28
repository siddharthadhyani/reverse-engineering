# Ghidra workflow

Ghidra is free, scriptable, and its decompiler is good enough that the limiting
factor becomes your notes, not the tool.

## Getting to a first useful view

1. **New project → non-shared project**, one project per investigation.
2. **Import** the file. Ghidra auto-detects ELF/Mach-O/PE. Leave the format
   options alone unless it guessed wrong (check the language/compiler spec in the
   import dialog).
3. **Auto-analyse** with defaults. Time-box it: for a 2 MB binary the defaults
   take a while, and you rarely need every analyser on the first pass.
4. Open the **CodeBrowser**. The decompiler pane is the right-hand side.

## The four panes that matter

| Pane | Use |
| --- | --- |
| Program Trees | segments and memory blocks; confirms what is mapped executable |
| Symbol Tree | functions, imports, exports, labels |
| Listing | disassembly, with comments you add |
| Decompiler | C-like output, live-updates as you rename things |

## Working a target

- **Start from strings.** Search → For Strings, then cross-reference (`Ctrl+Shift+F`
  for references) the message you care about. Output strings sit next to the logic
  that decides them.
- **Follow imports** (`Ctrl+Shift+G` on the symbol) to see call sites. `strcmp`,
  `memcmp` and `strlen` call sites are where input checks live.
- **Rename aggressively.** `param_1` → `key`, `local_18` → `candidate_len`.
  Decompiler output improves immediately, and your notes stay readable.
- **Retype.** Right-click a variable → Retype, or `Ctrl+L` for the variable editor.
  Setting a parameter to `char *` turns `*(char*)(param_1+4)` into `param_1[4]`.
- **Fix signatures** on thunks and indirect calls: a wrong prototype hides the
  real arguments, which is the most common reason decompiled code looks wrong.

## Reading the decompiler honestly

The pseudocode is a guess, and a confident one. Verify against the Listing when:

- A loop variable looks uninitialised (the decompiler lost the initial store).
- A call takes impossible arguments (bad prototype).
- A switch has a `default` that the disassembly does not have.
- Types are wrong: `undefined8` everywhere means no type information survived.

`Ctrl+Shift+E` jumps from a decompiled line to the matching instructions, which
is how you check a claim in seconds.

## Scripting

Ghidra ships Python (Jython) and Java script support. Script Manager → New →
Python is the fast path for one-off questions:

```python
# list functions whose names look auto-generated, with their entry points
fm = currentProgram.getFunctionManager()
for f in fm.getFunctions(True):
    name = f.getName()
    if name.startswith("FUN_"):
        print("%s  %s" % (name, f.getEntryPoint()))
```

Common uses: bulk-rename by pattern, dump all string references with addresses,
export a call graph as text, or apply a batch of struct definitions.

## Headless analysis

`analyzeHeadless` is how you process many samples without the GUI:

```bash
$GHIDRA/support/analyzeHeadless /tmp/ghidra-proj Proj \
    -import ./sample \
    -postScript DumpStringsRefs.py \
    -scriptPath ./ghidra-scripts \
    -deleteProject
```

Useful flags: `-processor` to force an architecture, `-noanalysis` to skip auto
analysis, `-readOnly` to analyse an existing import without modifying it.

## Version tracking and diffing

For "what changed between build A and build B", Version Tracking (Tools → Version
Tracking) matches functions across two imports and shows unmatched ones. That is
usually how a patch reveals the fixed bug. It is slow but far better than
eyeballing two listings.

## Practical limits

- Ghidra's decompiler struggles with heavy C++ templates and hand-written
  obfuscation. Fall back to the disassembly rather than fighting the pseudocode.
- Very large firmware images need the correct base address and loader; setting it
  wrong makes every cross-reference useless.
- Auto-analysis on hostile input can be slow or memory-hungry. Give the JVM more
  heap (`-Xmx4g` in `analyzeHeadless` args) for anything big.

## Exporting your findings

Keep a short written summary per function you understand: entry address, purpose,
arguments, side effects, and what you verified it against. Ghidra loses nothing
if it crashes, but your reasoning is not stored anywhere unless you write it down.
