# Calling conventions

Who passes what, where, and who is responsible for cleaning it up. Get this
wrong and every function's arguments look shifted by one.

## System V AMD64 (Linux, BSD, macOS)

| Position | Integer / pointer | Floating point |
| --- | --- | --- |
| 1 | `rdi` | `xmm0` |
| 2 | `rsi` | `xmm1` |
| 3 | `rdx` | `xmm2` |
| 4 | `rcx` | `xmm3` |
| 5 | `r8` | `xmm4` |
| 6 | `r9` | `xmm5` |
| 7+ | stack, right to left | stack |

- Return value: `rax` (integers and pointers), `xmm0` (floating point), `rdx:rax`
  for 128-bit results.
- Callee-saved: `rbx`, `rbp`, `r12`–`r15`. A function that uses them must restore
  them, which is why they appear in prologues.
- Caller-saved: everything else, including all `xmm` registers.
- `rsp` must be 16-byte aligned at the `call` instruction, so inside the callee it
  is 8 mod 16 on entry.
- Variadic functions (`printf`) take the number of vector registers used in `al`.

Calls through a function pointer behave identically; only the target differs.

## Microsoft x64 (Windows)

| Position | Integer / pointer | Floating point |
| --- | --- | --- |
| 1 | `rcx` | `xmm0` |
| 2 | `rdx` | `xmm1` |
| 3 | `r8` | `xmm2` |
| 4 | `r9` | `xmm3` |
| 5+ | stack | stack |

Differences that bite when reading Windows binaries:

- **Shadow space**: the caller reserves 32 bytes above the return address for the
  callee to spill the four register arguments. Seeing `sub rsp, 0x28` before a
  call is exactly that (0x20 shadow + 8 alignment).
- `rcx` first, not `rdi`. Argument order in a listing from a Linux sample does
  not transfer.
- Callee-saved: `rbx`, `rbp`, `rdi`, `rsi`, `r12`–`r15`, plus `xmm6`–`xmm15`.

## AArch64 (brief)

`x0`–`x7` for the first eight arguments, return in `x0`, frame pointer `x29`,
link register `x30` (the return address is *not* on the stack until the callee
saves it). `bl` calls, `ret` returns via `x30`.

## Reading a prologue

```asm
push   rbp              ; save the caller's frame pointer
mov    rbp, rsp         ; establish our frame
sub    rsp, 0x40        ; 64 bytes of locals
mov    [rbp-0x8], rdi   ; spill the first argument
```

At `-O2` the frame pointer is usually dropped:

```asm
sub    rsp, 0x18        ; locals only, no saved rbp
mov    [rsp+0x8], rsi   ; spills are relative to rsp
```

Both are the same function. Do not assume `rbp` is a frame pointer in optimised
code; on some targets (Apple's ABI, and modern Linux builds) it may be a general
register instead.

## Tail calls and thunks

`jmp` where you expect `call` is a tail call: the current frame is gone and the
callee returns straight to the original caller. Compilers emit these for the last
call in a function. In a listing they look like a missing epilogue, which is
normal.

A thunk is a two-instruction stub: `jmp qword ptr [rip+0x...]` in a PLT/GOT slot,
or `mov rax, imm64; jmp rax` for an absolute jump. Follow the pointer, not the
stub.

## Checking your reading

When a function's purpose is unclear, count the arguments from how registers are
used before the first branch:

1. Is the value tested for zero immediately? Likely a pointer or a count.
2. Is it compared against a small constant? Likely an enum or a mode.
3. Is it moved into `rdi` and passed onward? It is being forwarded, so the
   current function is a wrapper.

Then confirm with the call site: at `-O0` every argument is loaded immediately
before `call`, which makes call sites the easiest place to learn the convention.
