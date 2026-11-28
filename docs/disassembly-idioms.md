# Disassembly idioms

Compilers emit the same shapes over and over. Learning the shapes is faster than
learning assembly exhaustively, and it is what makes hand-written code stand out
against compiler output.

## Loops

Counted loop, ascending:

```asm
xor    ecx, ecx            ; i = 0
.loop:
cmp    ecx, edx            ; i < n ?
jge    .done
...                        ; body, uses [rdi+rcx*4] for int array
inc    ecx
jmp    .loop
.done:
```

At `-O2` it usually becomes a pointer walk: `add rdi, 4` with a countdown in a
register and a single conditional jump at the bottom (`dec`/`jnz`). A loop with
no counter but a string pointer is usually `strlen` or a character scan.

## Switch statements

Two shapes, and they tell you about the input range:

- **Jump table**: `cmp eax, 9; ja .default; jmp [table + rax*8]`. Dense,
  contiguous cases. Ghidra recovers the cases as labels.
- **Comparison chain**: repeated `cmp`/`je`. Sparse or few cases, or values that
  are not dense integers.

A jump table in the middle of a function is also a classic place to hide a
non-obvious code path: enumerate the table, do not just follow the default.

## String operations

```asm
; strlen
xor    eax, eax
.loop:
cmp    byte ptr [rdi+rax], 0
je     .done
inc    rax
jmp    .loop
```

```asm
; strcmp-style compare, returns on the first difference
mov    al, [rdi]
cmp    al, [rsi]
jne    .diff
test   al, al
je     .equal
inc    rdi
inc    rsi
jmp    .loop
```

Recognising these saves time: a hundred instructions of byte juggling is usually
one library call the compiler inlined.

## Structs and arrays

`[rdi+0x10]`, `[rdi+0x18]`, `[rdi+0x20]` on the same base is a struct with fields
at those offsets. Reconstruct the layout by width: 4-byte fields suggest `int`,
8-byte fields pointers or `size_t`.

Scaled indexing (`[rdi+rcx*8]`, `[rdi+rcx*4]`) is an array; the scale is the
element size, so 8 means pointers or `double`, 4 means `int` or `float`.

## Globals and PIC

`mov rax, [rip+0x1234]` reads a global in position-independent code. In a stripped
binary the target address is often the only clue that a value is shared state
rather than a local.

## Virtual calls (C++)

```asm
mov    rax, [rdi]          ; load the vtable pointer
call   qword ptr [rax+0x18] ; call the 4th virtual method
```

Two loads before a call, first from the object, second from the table. The offset
identifies the slot; the vtable address identifies the class if RTTI survived.

## Sanity checks and guard code

- `test rax, rax; je error` — null check, often on a `malloc` result.
- `cmp [rbp-0x4], 0x2; jne` — a mode or state enum, usually worth renaming.
- `int3` or a call to `abort` / `__stack_chk_fail` — assertions and stack
  protector failures. `__stack_chk_fail` means `-fstack-protector` is on.

## Hand-written tells

Compiler output is regular. Things that look improvised usually are:

- A constant that is `0x41414141` or `0xdeadbeef`: deliberate marker.
- `xor` chains applied to data before use: obfuscation, not optimisation.
- Instructions overlapping (`jmp` into the middle of another instruction):
  anti-disassembly, verify by disassembling from the exact target offset.
- Dead stores to memory that is never read: leftover packing stub or a bug.

## Using the practice target

`practice/hello.c` at `-O0` keeps `check` as a separate function with a loop. At
`-O2` the loop disappears into a sequence of comparisons, or into a single
`memcmp`-like block, and the key constants move into `.rodata`. Diff the two
listings and write down where each constant went; that exercise covers most of
this page.
