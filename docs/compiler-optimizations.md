# Reading optimised code

Most binaries you meet are optimised and stripped. That removes the two crutches
you start with: named locals and a clean one-statement-per-instruction mapping.

## What `-O2` actually removes

| Source | At `-O0` | At `-O2` |
| --- | --- | --- |
| Local variables | on the stack, `[rbp-0x8]` | in registers, sometimes gone |
| Small functions | separate `call` | inlined, no symbol left |
| Constant expressions | computed at runtime | folded into an immediate |
| Redundant loads | repeated | hoisted and reused |
| Frame pointer | always used | often omitted |
| Bounds checks in simple loops | present | unrolled or vectorised away |

This is why "find the function, then read it" fails on stripped optimised code:
the function may only exist as a block of instructions inside its caller.

## Reproducing it locally

```bash
make -C practice            # build/hello-O0, with -g symbols
make -C practice opt        # build/hello-O2, stripped
objdump -d -M intel ../build/hello-O0 | sed -n '/<check>:/,/^$/p'
objdump -d -M intel ../build/hello-O2 | sed -n '/<main>:/,/^$/p'
```

At `-O0`, `main` calls `check` and passes `argv[1]`. At `-O2`, `check` is gone
and `main` compares each byte of `argv[1]` against constants derived from the
key, either inline or as a short inlined loop. The key characters may be visible
as immediate bytes or may sit in `.rodata` and be loaded by address.

`-s` strips symbols on top of that. Note that on macOS `cc` warns that `-s` is
obsolete; the equivalent is `strip` or `-Wl,-x`.

## Common transformation patterns

- **Inlining**: the argument moves straight into the callee's registers with no
  `call`, often reusing the caller's registers.
- **Constant propagation**: a comparison against `0x2a` where the source had
  `KEY_XOR`.
- **Strength reduction**: `x * 8` becomes `shl rax, 3`; `x % 4` becomes `and`.
- **Loop unrolling**: repeated blocks with offsets `+0`, `+4`, `+8`, then a
  remainder loop.
- **Vectorisation**: `pxor`/`movdqu` on `xmm` registers where you expected a
  byte-by-byte loop. Comparing 16 bytes at once is normal.
- **Tail-call optimisation**: `jmp` instead of `call` for the final call.
- **Dead code elimination**: anti-debug branches that depend on a constant the
  optimiser proved false vanish entirely, which is why some checks only exist in
  `-O0` builds.

## Effects on reversing

1. Symbols and boundaries are gone: recover functions by call targets and
   prologues, not by names.
2. Inlined library code looks like original code. Recognise `strlen`, `memcpy`
   and `strcmp` by shape (`docs/disassembly-idioms.md`).
3. Types must be inferred from width and usage. A 4-byte field that is only
   compared against `0..3` is a small enum, not an `int` counter.
4. Source-level intent is a guess. Write down the hypothesis and the evidence
   (offsets, comparisons), not just the guess.

## Debug vs release differences worth knowing

- Release builds may reorder independent memory accesses; debug builds do not.
- Assertions disappear with `NDEBUG`, which is why crash repros differ.
- Uninitialised stack values can look like extra arguments in release builds.
- PIE shifts every address per run; record file offsets, not virtual addresses,
  when you want a stable reference.

## A workable order

1. Read the entry point and the imports. That narrows the program's job.
2. Find the strings the program prints. Cross-reference them to locate the logic
   that produces output.
3. Work backwards from that logic to the input check.
4. Only then open the decompiler, with a hypothesis to confirm.
