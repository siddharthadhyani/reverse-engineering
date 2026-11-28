# Practice target: `practice/hello.c`

A worked case study on the repository's own target, using the notes template.
The point is to practice the static method on a binary whose answer is known,
so that a wrong conclusion is obvious.

## `hello`

**Hash**: `sha256:bb2897b6...` (`-O0` build), `sha256:b451fba0...` (`-O2` build)
**Size**: 33912 bytes (`-O0`), 33512 bytes (`-O2`)
**Type**: Mach-O 64-bit executable, arm64, PIE
**Source**: `practice/hello.c` in this repository, built by `practice/Makefile`
**Analysed on**: 2026-11-29, macOS, Clang; tools: this repo's scripts, `otool`,
`nm`

### Objective

Recover the accepted key from the `-O2` binary without reading `hello.c`, and
record what optimisation and stripping removed along the way.

### First look

```
file        Mach-O 64-bit executable arm64
strings     usage: %s <key>  @0x550
            accepted         @0x566
            nope             @0x561
imports     /usr/lib/libSystem.B.dylib (puts, fprintf, stderr)
symbols      -O0: _main 0x1000004b0, _check 0x10000055c
             -O2: _main 0x100000460 only, _check is gone
```

`-O2` is built with `-s`, so the local symbol table is absent. `_main` survives
because it is exported; `_check` does not, which is already a hint that it no
longer exists as a function.

### Layout

From `python3 scripts/macho_header.py build/hello-O2 --sections`:

| Segment | Prot | vmaddr | File offset | Sections |
| --- | --- | --- | --- | --- |
| `__PAGEZERO` | `---` | 0x0 | 0x0 | — |
| `__TEXT` | `r-x` | 0x100000000 | 0x0 | `__text` 0xd8, `__stubs` 0x18, `__cstring` 0x1f, `__unwind_info` 0x58 |
| `__DATA_CONST` | `rw-` | 0x100004000 | 0x4000 | `__got` 0x18 |
| `__LINKEDIT` | `r--` | 0x100008000 | 0x8000 | — |

`__text` is 216 bytes for the whole program. Entropy from
`python3 scripts/entropy_map.py build/hello-O2 --block 0x2000`: overall 0.410,
highest block 5.029. Nothing packed, nothing appended; the file is mostly
padding and signing data (`__LINKEDIT` is 744 bytes of 16384 mapped).

### Entry point and control flow

- Entry: `LC_MAIN` gives file offset `0x460`, which is `_main`.
- Constructors or TLS callbacks: none besides libSystem setup.
- Call chain at `-O0`: `_main` -> `_check` (direct `bl _check` at 0x100000514)
  -> `puts`. At `-O2`: `_main` -> `puts`, with the comparison inline.

### The `-O0` shape

`_check` at 0x10000055c is a textbook loop, and the key material is visible as
an array it indexes:

```asm
_check:
10000056c  ldr   x8, [sp, #0x8]        ; i
100000570  subs  x8, x8, #0x8          ; i - KEY_LEN
100000574  b.hs  0x1000005c8           ; exit loop when i >= 8
10000057c  ldr   x8, [sp, #0x10]       ; candidate
100000584  ldrb  w8, [x8, x9]
100000588  mov   w9, #0x2a             ; the XOR constant
10000058c  eor   w8, w8, w9
100000594  adrp  x9, 0                 ; 0x100000000
100000598  add   x9, x9, #0x623        ; static KEY[8]
10000059c  ldrb  w9, [x9, x10]
1000005a0  subs  w8, w8, w9
1000005a4  b.eq  0x1000005b4           ; equal -> next character
1000005ac  str   wzr, [sp, #0x1c]      ; return 0
```

Three things to take from it: the loop bound is an immediate (`#0x8`), the XOR
mask is an immediate (`#0x2a`), and the comparison target is a static array at
a fixed address. Dumping that array and XORing gives the key directly.

### The `-O2` shape

`_check` is inlined and the loop unrolled into eight compare-and-branch pairs:

```asm
_main:
10000046c  cmp   w0, #0x2              ; argc != 2
100000470  b.ne  0x1000004f4
100000474  ldr   x8, [x1, #0x8]        ; argv[1]
100000478  ldrb  w9, [x8]
10000047c  cmp   w9, #0x72             ; 'r'
100000480  b.ne  0x1000004e0
100000484  ldrb  w9, [x8, #0x1]
100000488  cmp   w9, #0x33             ; '3'
...
1000004d8  ldrb  w8, [x8, #0x8]
1000004dc  cbz   w8, 0x100000524       ; the trailing NUL check
1000004e0  adrp  x0, 0                 ; "nope"
1000004e8  bl    0x100000544           ; puts
1000004ec  mov   w0, #0x1
```

The obfuscation did not survive. `(c ^ 0x2a) == KEY[i]` was folded to
`c == KEY[i] ^ 0x2a`, so the key appears as eight immediates in the instruction
stream:

| Immediate | `0x72` | `0x33` | `0x76` | `0x33` | `0x72` | `0x73` | `0x33` | `0x21` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ASCII | `r` | `3` | `v` | `3` | `r` | `s` | `3` | `!` |

Recovering a key from `-O2` was easier than from `-O0`, which is the general
lesson: optimisation removes the code, and often removes the obfuscation with it.

### Dynamic observations

| Observation | Method | Result |
| --- | --- | --- |
| wrong key | `./build/hello-O2 wrong` | prints `nope`, exit status 1 |
| recovered key | `./build/hello-O0 'r3v3rs3!'` | prints `accepted`, exit status 0 |
| argument count | run with no argument | prints usage, exit status 2 |

### Hypotheses

- **H1**: the key is 8 bytes — confirmed, `subs x8, x8, #0x8` bounds the loop
  and the `-O2` code reads offsets 0..7 plus a terminator.
- **H2**: the XOR obfuscation protects the key at `-O2` — rejected, the
  comparison was constant-folded, as the immediates show.
- **H3**: the array at 0x100000623 is the key table (untested without a
  debugger; not needed once the inlined constants were read).

### Patches applied

None. The goal was reading, not bypassing.

### Open questions

- Why does the trailing-NUL test compile to `ldrsb`/`suds` at `-O0` and `cbz`
  at `-O2`? Both are worth tracing once in `lldb` to see the sign-extension.
- What does the `-O0` build look like with `-fno-inline`? It should be the same,
  which would confirm the transformation was inlining rather than a separate
  constant-propagation pass.

### Ethics and scope

- Authorisation: the binary is built from source in this repository.
- Network used: none.
- Sample committed: no. `practice/Makefile` writes to `build/`, which is
  gitignored.
