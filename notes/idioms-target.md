# Practice target: `practice/idioms.c`

A second worked case study, answering the three questions in the source comment
with the disassembly of a real local build. Where `practice-target.md` is about
constants and inlining, this one is about shapes: jump tables, pointer walks and
what "constant folding" does to an entire call tree.

## `idioms`

**Hash**: `sha256:2bff45ec...` (`-O0` build), `sha256:540ee9fe...` (`-O2` build)
**Size**: 34152 bytes (`-O0`), 33704 bytes (`-O2`)
**Type**: Mach-O 64-bit executable, arm64, PIE
**Source**: `practice/idioms.c`, built by `practice/Makefile`
**Analysed on**: 2026-11-29, macOS, Clang; tools: this repo's scripts, `otool`,
`nm`

### Objective

Answer the three questions in the source file from the disassembly alone:
whether `classify` becomes a jump table, what `count_char` looks like once the
compiler has had its way with the loop, and whether `copy_upper` survives as a
loop at all.

### First look

```
file        Mach-O 64-bit executable arm64
imports     /usr/lib/libSystem.B.dylib (printf, __stack_chk_fail)
symbols     -O0: _classify 0x100000460, _count_char 0x100000560,
                 _copy_upper 0x1000005c8, _main 0x100000664
            -O2: _classify 0x1000004b0, _count_char 0x1000004d0,
                 _copy_upper 0x100000504, _main 0x100000538
```

`-O2` is built with `-s`, yet the symbols are present. That is not a contradiction:
`-s` removes the local symbol table, and these four functions have external
linkage, so they are exported and keep their names. A function that was inlined
away can still be exported, which is the trap this exercise sets.

### Layout

From `python3 scripts/macho_header.py build/idioms-O2 --sections`:

| Segment | Prot | vmaddr | File offset | Sections |
| --- | --- | --- | --- | --- |
| `__PAGEZERO` | `---` | 0x0 | 0x0 | — |
| `__TEXT` | `r-x` | 0x100000000 | 0x0 | `__text` 0x128, `__stubs` 0x18, `__const` 0x30, `__cstring` 0xb, `__unwind_info` 0x60 |
| `__DATA_CONST` | `rw-` | 0x100004000 | 0x4000 | `__got` 0x18 |
| `__LINKEDIT` | `r--` | 0x100008000 | 0x8000 | — |

Entropy from `python3 scripts/entropy_map.py build/idioms-O2 --block 0x2000`:
overall 0.487, maximum 5.053 in the `__LINKEDIT` block. The 48 bytes of
`__const` hold the jump table and the folded string; nothing here is compressed.

### Entry point and control flow

- Entry: `LC_MAIN` file offset `0x538`, which is `_main`.
- Constructors or TLS callbacks: none.
- At `-O0`: `_main` -> `_copy_upper`, `_classify`, `_count_char`, `printf`.
- At `-O2`: `_main` -> `printf` only. Everything else was folded.

### The `-O0` shape

`classify` is a linear compare chain, one `subs` and one branch per case, with a
block per return value:

```asm
_classify:
100000470  cbz   w8, 0x1000004e8       ; case 0
10000047c  subs  w8, w8, #0x1
100000480  b.eq  0x1000004f4           ; case 1
10000048c  subs  w8, w8, #0x2
100000490  b.eq  0x100000500           ; case 2
...
1000004e8  mov   w8, #0xb              ; 11
1000004ec  str   w8, [sp, #0xc]
```

Nine blocks, and the argument is loaded from and stored back to the stack between
every test. `count_char` and `copy_upper` are similarly literal: every pointer and
counter lives in a stack slot, the loop condition reloads `[sp, #0x18]`, and the
character comparisons are `ldrsb` plus `subs` pairs.

### The `-O2` shape

**`classify` becomes a jump table**, as the source comment predicted:

```asm
_classify:
1000004b0  cmp   w0, #0x7
1000004b4  b.hi  0x1000004c8          ; default, out of range
1000004b8  adrp  x8, 0                ; 0x100000000
1000004bc  add   x8, x8, #0x600       ; table at 0x100000600
1000004c0  ldr   w0, [x8, w0, uxtw #2]
1000004c4  ret
1000004c8  mov   w0, #-0x1
1000004cc  ret
```

The range check is a single unsigned compare, and the table is eight 32-bit
entries in `__const`:

| Index | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Value | 0x0b | 0x17 | 0x25 | 0x29 | 0x3b | 0x43 | 0x4f | 0x58 |
| Decimal | 11 | 23 | 37 | 41 | 59 | 67 | 79 | 88 |

Dense, ordered cases are exactly what the switch-to-table transformation wants.
Shifting the case values apart, or adding holes, would put the compare chain back.

**`count_char` becomes a pointer walk with a branch-free increment**:

```asm
_count_char:
1000004d0  ldrb  w10, [x0]
1000004d4  cbz   w10, 0x1000004fc      ; empty string
1000004d8  mov   x8, x0
1000004dc  mov   x0, #0x0
1000004e0  and   w9, w1, #0xff
1000004e4  add   x8, x8, #0x1
1000004e8  cmp   w10, w9
1000004ec  cinc  x0, x0, eq            ; count += (c == needle)
1000004f0  ldrb  w10, [x8], #0x1       ; load and advance
1000004f4  cbnz  w10, 0x1000004e8
```

There is no stack traffic at all: two registers hold the pointer and the count,
the needle is masked to a byte once, and `cinc` removes the branch that `count++`
would otherwise need. The exit test is `cbnz` on the loaded byte, so the
terminator is consumed as part of the loop.

**`copy_upper` is branch-free but still scalar**:

```asm
_copy_upper:
100000504  ldrb  w9, [x1]
100000508  cbz   w9, 0x100000530
10000050c  add   x8, x1, #0x1
100000510  sub   w10, w9, #0x61        ; c - 'a'
100000514  and   w10, w10, #0xff
100000518  sub   w11, w9, #0x20        ; c - 32
10000051c  cmp   w10, #0x1a            ; <= 'z' - 'a'
100000520  csel  w9, w11, w9, lo       ; select, no branch
100000524  strb  w9, [x0], #0x1
100000528  ldrb  w9, [x8], #0x1
10000052c  cbnz  w9, 0x100000510
```

The `&&` in the source became a single unsigned range test, and the ternary
became `csel`. No NEON instructions: this loop was not vectorised.

### Why `-O2` `main` is nearly empty

`main` calls `copy_upper` with a string literal, then `count_char` with a literal
needle. Both are pure and both inputs are constants, so Clang evaluated them at
compile time. The disassembly of `main` loads the already-uppercased result from
`__const`:

```asm
_main:
100000558  adrp  x9, 0
10000055c  ldr   d0, [x9, #0x5f0]      ; "MISSISSI"
100000560  str   d0, [sp, #0x18]
100000564  adrp  x9, 0
100000568  ldr   d0, [x9, #0x5f8]      ; "PPI\0" + padding
10000056c  str   s0, [sp, #0x20]
100000570  mov   w10, #0x4d            ; 'M'
100000574  mov   w9, #0x1
...
10000057c  cmp   w10, #0x53            ; count 'S'
100000580  cinc  x8, x8, eq
...
100000598  mov   w9, #0x29             ; classify(3) folded to 41
```

`__const` at `0x1000005f0` holds `MISSISSIPPI\0` followed by the jump table at
`0x100000600`. The only call left in `main` is `printf`, and the only imported
functions are `printf` and `__stack_chk_fail`.

The four exported functions are therefore still in `__text` and still named, but
nothing in the program calls three of them. In a stripped third-party binary that
is indistinguishable from dead code left by a linker, and it is the reason "the
symbol exists" is not evidence that the code runs.

### Answers to the source's questions

1. **Is `classify` a jump table at `-O2`?** Yes: one range check, one indexed load,
   eight entries. At `-O0` it is a nine-block compare chain. Density and
   contiguity of the case values are what decide it.
2. **What does `count_char` look like once optimised?** A register-only pointer
   walk with `cinc`. It was not vectorised: the loop stops at the first NUL, so
   vectorising it needs a length first, and the compiler did not add one.
3. **Does `copy_upper` survive as a loop?** As a function, yes, with `csel` and no
   branches. As a call from `main`, no: the literal input let the compiler compute
   the result and store it in `__const` instead.

### Dynamic observations

| Observation | Method | Result |
| --- | --- | --- |
| `-O0` output | `./build/idioms` | `41 4 MISSISSIPPI`, exit 0 |
| `-O2` output | `./build/idioms-O2` | `41 4 MISSISSIPPI`, exit 0 |

Identical output, from programs that share only `printf`. The behaviour is a
useful check on the static reading, and a reminder that "same output" says nothing
about "same code".

### Hypotheses

- **H1**: `classify` compiles to a jump table at `-O2` — confirmed, indexed load
  from `0x100000600`.
- **H2**: `count_char` is vectorised at `-O2` — rejected, the loop body is scalar
  `ldrb`/`cmp`/`cinc`; no `ld1`/`cmeq` anywhere in `__text`.
- **H3**: `copy_upper` is called from `main` at `-O2` — rejected, `main` has no
  `bl` to it and the uppercased string is a constant in `__const`.

### Patches applied

None.

### Open questions

- Does `count_char` vectorise if the compiler knows the length (`strlen` first,
  then a bounded loop)? That would answer whether the blocker is the terminator or
  the optimisation level.
- Why is the folded string `MISSISSIPPI` stored twice, as an 8-byte and a 4-byte
  load, rather than as one 16-byte `stp`? Alignment and constant-pool layout
  probably explain it, but the `-O3` build would settle it.
- What does the jump table look like with a `default` that shares a case body?
  Duplicate entries and a smaller range check would confirm the table builder's
  heuristics.

### Ethics and scope

- Authorisation: the binary is built from source in this repository.
- Network used: none.
- Sample committed: no. `build/` is gitignored.
