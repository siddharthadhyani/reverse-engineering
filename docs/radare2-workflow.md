# radare2 / rizin workflow

r2 is a command-line toolbox: seek, print, analyse, patch, all with a consistent
one-letter grammar. rizin is the actively maintained fork with the same commands;
everything here works in both.

## Session start

```bash
r2 -A ./sample        # open and analyse
r2 -d -A ./sample     # open in debug mode and analyse
r2 -w ./sample        # open writable, for patching
r2 -n ./sample        # do not load symbols
```

`-A` runs `aaa` (auto-analysis). On big binaries that is slow; `aa` is shallower
and often enough.

## Navigation and printing

| Command | Does |
| --- | --- |
| `s main` / `s 0x4011a2` | seek |
| `s+ 8` / `s- 8` | seek relative |
| `pdf` | print disassembly of the current function |
| `pdf @ main` | same, without seeking |
| `pd 20` | 20 instructions from here |
| `pdc` | pseudo-decompile |
| `px 64` | hex dump 64 bytes |
| `psz` | print a zero-terminated string |
| `V` then `p` | visual mode with graph and pseudo views |

Graph view (`VV`) is the fastest way to see which branches matter. In visual mode,
`p` cycles through disassembly, debug, and decompiler-ish views.

## Analysis commands

| Command | Does |
| --- | --- |
| `aa` / `aaa` / `aaaa` | auto-analysis at increasing depth |
| `afl` | list functions |
| `aflj | jq` | the same as JSON, pipeable |
| `af` | analyse the function at the current address |
| `afi` | function info: args, locals, stack frame |
| `afn new_name` | rename the current function |
| `afvt var int` | set a variable's type |
| `axf` / `axt` | references *from* / *to* the current address |
| `axt @ sym.imp.strcmp` | who calls `strcmp` |

## Searching

```bash
/x 7f454c46               # hex pattern
/ hello                    # ascii string
/rz hello                  # case-insensitive, wider string search
/a jmp [rsp]               # assemble-and-search
/cmp eax, 0x2a             # find comparisons against a constant
```

`izz` lists all strings with virtual addresses; `iz` only data-section strings.
`axt @ <address>` then takes you to the code that uses them.

## Patching

```bash
r2 -w ./sample
s 0x4011a5
wx eb                     # short jump (1 byte)
wx 9090                   # nop nop
waf nop                   # assemble-and-write, easier to remember
```

Patching invalidates code signatures and breaks PIE-safe assumptions; work on a
copy and record the original bytes (`px 1 @ 0x4011a5` before writing).

## Debugging

```bash
r2 -d -A ./sample
db 0x4011a2               # breakpoint
db sym.imp.strcmp
dc                        # continue
ds                        # step one instruction
dso                       # step over
dbt                       # backtrace
dr                        # registers
dr rax=0                  # set a register
pxr 16 @ rsp              # print memory at rsp with references
```

`dce` continues until the next call; useful to skip over library code quickly.

## Flags, labels and your own map

Anything you learn should be recorded in r2's temporary flag space so later
commands can use it:

```bash
f myflag 0x4011a2         # define a flag
f myflag                  # read it back
fr myflag 0x401200        # rename/relocate
Cc my comment @ 0x4011a2  # add a comment
```

Flags disappear when you quit unless you save the project (`Ps`), which is why
notes in a file still matter more than state in a tool.

## Batch use

```bash
r2 -q -A -c 'axt @ sym.imp.strcmp' -c 'q' ./sample
```

`-c` runs commands in order and exits. Combined with `-j` (JSON) output and `jq`,
this is how you script r2 for many samples:

```bash
for f in samples/*; do
  echo "== $f"
  r2 -q -A -c 'aflj' -c q "$f" | jq -r '.[] | select(.size > 200) | .name' | head
done
```

## When to prefer r2 over Ghidra

- Quick structural questions in a terminal, or over SSH.
- Scripted triage across a directory of samples.
- Binary patching as part of a workflow.
- Any case where the decompiler lies and the disassembly is the answer.

Ghidra wins when you need a readable function body and want to rename types
across a whole program.
