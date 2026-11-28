# `practice/hello.c` — worked walkthrough

The listing below is real output from this repo on an **arm64** macOS host
(Apple clang 21.0.0), not hand-written example assembly. On x86-64 the same source
produces a different listing; the method transfers, the instructions do not.

Reproduce it with:

```bash
make practice                  # build/hello-O0
make practice-opt              # build/hello-O2
objdump -d --no-show-raw-insn build/hello-O0 | sed -n '/<_check>:/,/^$/p'
objdump -d --no-show-raw-insn build/hello-O2 | sed -n '/<_main>:/,/^$/p'
```

Symbols first, because the difference between the two builds is the whole lesson:

```
$ nm build/hello-O0 | grep -E '_check|_main'
000000010000055c t _check
00000001000004b0 T _main

$ nm build/hello-O2 | grep -E '_check|_main'
0000000100000460 T _main
```

At `-O2` there is no `_check` at all: it was inlined, and the release build is also
stripped of local symbols.

## `-O0`: the function still exists

```asm
000000010000055c <_check>:
10000055c:  sub   sp, sp, #0x20
100000560:  str   x0, [sp, #0x10]          ; spill candidate
100000564:  str   xzr, [sp, #0x8]          ; size_t i = 0
100000568:  b     0x10000056c
10000056c:  ldr   x8, [sp, #0x8]           ; i
100000570:  subs  x8, x8, #0x8             ; i - KEY_LEN
100000574:  b.hs  0x1000005c8              ; unsigned: if i >= 8, exit loop
100000578:  b     0x10000057c
10000057c:  ldr   x8, [sp, #0x10]          ; candidate
100000580:  ldr   x9, [sp, #0x8]           ; i
100000584:  ldrb  w8, [x8, x9]             ; candidate[i]
100000588:  mov   w9, #0x2a                ; =42  <-- KEY_XOR
10000058c:  eor   w8, w8, w9               ; candidate[i] ^ 0x2a
100000590:  ldr   x10, [sp, #0x8]
100000594:  adrp  x9, 0x100000000
100000598:  add   x9, x9, #0x623           ; address 0x100000623: the key table
10000059c:  ldrb  w9, [x9, x10]            ; KEY[i]
1000005a0:  subs  w8, w8, w9
1000005a4:  b.eq  0x1000005b4              ; equal -> next iteration
1000005a8:  b     0x1000005ac
1000005ac:  str   wzr, [sp, #0x1c]         ; return 0
1000005b0:  b     0x1000005e0
1000005b4:  b     0x1000005b8
1000005b8:  ldr   x8, [sp, #0x8]
1000005bc:  add   x8, x8, #0x1             ; i++
1000005c0:  str   x8, [sp, #0x8]
1000005c4:  b     0x10000056c
1000005c8:  ldr   x8, [sp, #0x10]
1000005cc:  ldrsb w8, [x8, #0x8]           ; candidate[8], sign-extended
1000005d0:  subs  w8, w8, #0x0
1000005d4:  cset  w8, eq                   ; return candidate[8] == 0
1000005d8:  str   w8, [sp, #0x1c]
1000005dc:  b     0x1000005e0
1000005e0:  ldr   w0, [sp, #0x1c]          ; return value
1000005e4:  add   sp, sp, #0x20
1000005e8:  ret
```

What the listing gives you directly:

1. **The XOR constant**, `mov w9, #0x2a`, on line `100000588`. That is `KEY_XOR`.
2. **The address of the key table**, `0x100000623`. Nothing disguised about it.
3. **The loop bound**, 8, and that it is an unsigned comparison (`b.hs`).
4. **The length check** at `0x1000005cc`: `candidate[8]` must be zero.

Dumping the table and applying the XOR recovers the key in two commands:

```
$ python3 scripts/hexdump.py build/hello-O0 --offset 0x623 --length 16
00000623  58 19 5c 19 58 59 19 0b 00 01 00 00 00 1c 00 00  |X.\.XY..........|

$ python3 -c "print(bytes(b^0x2a for b in open('build/hello-O0','rb').read()[0x623:0x62b]))"
b'r3v3rs3!'
```

## `-O2`: the function is gone

```asm
0000000100000460 <_main>:
100000460:  sub   sp, sp, #0x20
100000464:  stp   x29, x30, [sp, #0x10]
100000468:  add   x29, sp, #0x10
10000046c:  cmp   w0, #0x2                 ; argc == 2 ?
100000470:  b.ne  0x1000004f4              ; else usage, return 2
100000474:  ldr   x8, [x1, #0x8]           ; argv[1]
100000478:  ldrb  w9, [x8]
10000047c:  cmp   w9, #0x72                ; 'r'
100000480:  b.ne  0x1000004e0              ; fail path
100000484:  ldrb  w9, [x8, #0x1]
100000488:  cmp   w9, #0x33                ; '3'
10000048c:  b.ne  0x1000004e0
...
1000004cc:  ldrb  w9, [x8, #0x7]
1000004d0:  cmp   w9, #0x21                ; '!'
1000004d4:  b.ne  0x1000004e0
1000004d8:  ldrb  w8, [x8, #0x8]           ; candidate[8]
1000004dc:  cbz   w8, 0x100000524          ; == 0 -> accepted
1000004e0:  adrp  x0, 0x100000000          ; fail: puts("nope")
1000004e4:  add   x0, x0, #0x561
1000004e8:  bl    0x100000544
1000004ec:  mov   w0, #0x1
1000004f0:  b     0x100000518
1000004f4:  adrp  x8, 0x100004000          ; usage path: fprintf(stderr, ...)
...
100000514:  mov   w0, #0x2
100000518:  ldp   x29, x30, [sp, #0x10]
10000051c:  add   sp, sp, #0x20
100000520:  ret
100000524:  adrp  x0, 0x100000000          ; success: puts("accepted")
100000528:  add   x0, x0, #0x566
10000052c:  bl    0x100000544
100000530:  mov   w0, #0x0
100000534:  b     0x100000518
```

(Seven of the eight byte comparisons elided above for width; they are identical in
shape, with immediates `0x72 0x33 0x76 0x33 0x72 0x73 0x33 0x21`.)

The payoff: **the obfuscation is gone**. There is no `eor`, no key table, no
`mov w9, #0x2a`. The optimiser evaluated `KEY[i] ^ KEY_XOR` at compile time and
compared the input against the plaintext bytes, so the disassembly spells the key:
`0x72 0x33 0x76 0x33 0x72 0x73 0x33 0x21` = `r3v3rs3!`.

Also visible:

- The `-O0` function call `bl <_check>` is replaced by eight comparisons and
  eight branches in `main`, all failing to the same target `0x1000004e0`.
- The `argc` check and the usage path were kept; nothing was folded away that
  changes behaviour.
- Strings live at `0x100000561` (`nope`) and `0x100000566` (`accepted`) in
  `__TEXT`, close together because the compiler placed them in source order.

## The general lesson

The two builds give the same answer by opposite routes:

| | `-O0` | `-O2` |
| --- | --- | --- |
| Where the check lives | separate `_check` function | inlined into `_main` |
| How the key is stored | XOR-obfuscated table at `0x623` | plaintext immediates |
| What you must do | find the constant `0x2a`, dump the table, XOR | read the `cmp` immediates |
| Symbols available | `_check`, `_main` | `_main` only |

Neither is "easier" in general: an obfuscation that survives as data (`-O0`) is
recoverable with one hexdump, while a check spread across inlined comparisons
(`-O2`) is faster to read but only if you already know to look inside `main`.
Assuming the named function exists is the classic mistake — check the symbol table
before searching for a function that the optimiser deleted.

## Verifying the recovered key

```bash
./build/hello-O0 'r3v3rs3!'; echo $?   # accepted, 0
./build/hello-O2 'r3v3rs3!'; echo $?   # accepted, 0
./build/hello-O2 'wrong';    echo $?   # nope, 1
```

## x86-64

This machine is arm64, so the x86-64 listing is not reproduced here. Expect the
same structure with different clothing: the argument arrives in `rdi` instead of
`x0`, the XOR appears as `xor eax, 0x2a`, byte comparisons as
`cmp byte ptr [rax+rcx], 0x72`, and the loop bound as `cmp rcx, 8; jae`. Build it
with `-arch x86_64` on an Apple Silicon machine, or on any x86-64 host, and diff
against the above.
