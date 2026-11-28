# Dynamic analysis workflow

Static reading tells you what *can* happen. Running it tells you what *does*.

## Prepare

```bash
cp "$BIN" /tmp/work/sample && cd /tmp/work
chmod +x sample
sha256sum sample > sample.sha256      # shasum -a 256 on macOS
```

Work in a throwaway directory, and for anything untrusted, a throwaway VM with
no network. Note the tool versions you use; behaviour differences between
debugger versions are real.

## A gdb session that answers questions

```bash
gdb -q ./sample
```

```gdb
set disassembly-flavor intel
info functions                 # what survived stripping
break main
run arg1 arg2
x/12i $pc                      # current instructions
info registers
x/s $rdi                       # first argument as a string
x/32bx $rdi                    # as bytes, when it is not a string
```

Useful patterns:

- **Break on a library call**: `break strcmp`, then `x/s $rdi` and `x/s $rsi`
  on every hit. The fastest way to find an input check.
- **Break on a syscall**: `catch syscall openat` (Linux). Shows file access
  without reading the code first.
- **Watch memory**: `watch *(int*)0x...` stops when the value changes, which
  answers "who writes this flag".
- **Conditional break**: `break *main+0x40 if $rax == 0` avoids a thousand
  iterations of the same hit.
- **Skip a check**: at the branch, `set $eflags |= (1 << 6)` forces `ZF` (and
  therefore `je`) to be taken without editing the binary.
- **Step over vs into**: `nexti` vs `stepi`. Use `finish` to run to the return
  of the current function, then `info registers rax` for the result.

pwndbg and gef add `vmmap`, `telescope`, `heap`, and better stack context; they
are worth installing for Linux work. `lldb` is the macOS equivalent, with `p/x`,
`register read`, and `memory read`.

## Tracing without stopping

```bash
strace -f -e trace=openat,read,write,connect ./sample 2>&1 | head -40
ltrace -f -e 'strcmp+strlen' ./sample
```

System call traces show what the program touches regardless of obfuscation. A
`connect` to an IP literal, or an `openat` of `/proc/self/status`, is a strong
lead that static analysis then confirms.

On macOS, `dtruss` needs `sudo` and SIP relaxation; `fs_usage` and
`log stream --predicate 'process == "sample"'` often suffice.

## Interposing library calls

Linux, with a preload library:

```c
/* hook.c: log and forward strcmp */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>

int strcmp(const char *a, const char *b) {
    static int (*real)(const char *, const char *);
    if (!real) real = dlsym(RTLD_NEXT, "strcmp");
    int r = real(a, b);
    fprintf(stderr, "strcmp(%s, %s) = %d\n", a, b, r);
    return r;
}
```

```bash
cc -shared -fPIC -o hook.so hook.c -ldl
LD_PRELOAD=./hook.so ./sample guess
```

macOS: `DYLD_INSERT_LIBRARIES=./hook.dylib`, subject to SIP and code signing.
Modern hardened binaries refuse both, which is itself information.

Frida does the same at runtime without rebuilding:

```bash
frida-trace -f ./sample -i "strcmp" -i "recv*"
```

## Input-driven iteration

Feed the program structured input and watch which branch changes:

```bash
for c in a A 0 '\x00'; do printf '%s' "$c" | ./sample | head -1; done
```

Then set a breakpoint on the comparison that flipped. This turns a blind
fuzzing loop into a targeted one.

## Correlating back to static analysis

After a dynamic session, record:

| Finding | Evidence |
| --- | --- |
| Check location | `0x4011a2`, `cmp byte ptr [rax], 0x2a` |
| Input length expected | break on `strlen`, saw 8 |
| Failure path | prints `nope`, returns 1 |
| Bypass used | patched `je` at `0x4011a5` to `jmp` |

That table is the deliverable. A transcript alone is not, because it does not
say what you concluded.

## Safety habits

- No network in the analysis VM unless the behaviour under study needs it, and
  then a monitored, isolated network.
- Snapshots before running anything. Roll back instead of cleaning up.
- Do not install analysis tools into a VM the sample can detect as a generic
  sandbox if the sample is the kind that checks; use a realistic image.
- Keep samples out of git. `.gitignore` in this repo excludes `samples/*.bin`
  for that reason.
