# x86-64 basics

Enough assembly to follow a decompiler instead of trusting it.

## Registers

| 64-bit | 32-bit | 16-bit | 8-bit | Conventional role |
| --- | --- | --- | --- | --- |
| `rax` | `eax` | `ax` | `al` | return value, accumulator |
| `rbx` | `ebx` | `bx` | `bl` | callee-saved general purpose |
| `rcx` | `ecx` | `cx` | `cl` | 4th argument, loop counter, shift count |
| `rdx` | `edx` | `dx` | `dl` | 3rd argument, `div`/`mul` high half |
| `rsi` | `esi` | `si` | `sil` | 2nd argument, source index |
| `rdi` | `edi` | `di` | `dil` | 1st argument, destination index |
| `rbp` | `ebp` | `bp` | `bpl` | frame pointer (optional at `-O2`) |
| `rsp` | `esp` | `sp` | `spl` | stack pointer |
| `r8`–`r15` | `r8d`–`r15d` | `r8w`–`r15w` | `r8b`–`r15b` | 5th and 6th arguments, then general use |

Writing a 32-bit register zeroes the upper 32 bits of the 64-bit register. That
is why `mov eax, 1` is preferred by compilers over `mov rax, 1`: shorter encoding,
same effect. Writing `ax` or `al` leaves the rest untouched.

`rip` is the instruction pointer and can only be read, not written directly.
`rflags` holds the condition bits: `ZF` zero, `SF` sign, `CF` carry, `OF`
overflow, `PF` parity. `cmp a, b` is `sub` without storing the result, so
`cmp` followed by `je` means "jump if the subtraction was zero".

## Operand sizes

`mov` takes a suffix in AT&T syntax (`movq`, `movl`, `movw`, `movb`) and relies
on register width in Intel syntax. A bare `mov [rdi], 0` is ambiguous; disassemblers
show `mov qword ptr [rdi], 0` because the width is encoded in the instruction.

## Addressing modes

```asm
mov  rax, [rbx]              ; *rbx
mov  rax, [rbx+8]            ; *(rbx + 8)      struct field
mov  rax, [rbx+rcx*8]        ; *(rbx + rcx*8)  array of 8-byte elements
mov  rax, [rbx+rcx*4+0x10]   ; struct array with header offset
lea  rax, [rbx+rcx*1+0x20]   ; address arithmetic only, no memory read
```

`lea` never touches memory. Compilers use it for addition and multiplication:
`lea rax, [rdi+rdi*2]` is `rdi * 3`.

RIP-relative addressing (`mov rax, [rip+0x2f10]`) is how position-independent
code reaches globals; the target is the *next* instruction plus the displacement.

## Instructions worth recognising

| Instruction | Meaning |
| --- | --- |
| `mov` / `movzx` / `movsx` | copy; zero-extend; sign-extend |
| `lea` | compute address, often arithmetic |
| `add` / `sub` / `imul` / `idiv` | arithmetic; `div` uses `rdx:rax` |
| `and` / `or` / `xor` | bitwise; `xor eax, eax` is the idiom for zeroing |
| `shl` / `shr` / `sar` | shifts; `sar` keeps the sign |
| `cmp` / `test` | set flags only; `test rax, rax` is the null check idiom |
| `push` / `pop` | stack traffic, 8 bytes at a time in x86-64 |
| `call` / `ret` | push return address / pop it back |
| `nop` / `int3` / `ud2` | padding / breakpoint / deliberate crash |
| `syscall` | kernel entry, with the number in `rax` |

Conditional moves (`cmovz`, `cmovg`) show up where a branch would be, which is
why "there is no `jne` near the comparison" does not mean there is no check.

## Two syntaxes

- **Intel**: `mov eax, [rbx+4]` — destination first, no sigils.
- **AT&T**: `mov 4(%rbx), %eax` — source first, `%` on registers, `$` on immediates.

`objdump -M intel` switches to Intel. Ghidra and IDA default to Intel-ish syntax.
Pick one and stay consistent in your notes, or offsets get misread.

## What to notice in a listing

1. The prologue (`push rbp; mov rbp, rsp; sub rsp, N`) tells you the frame size.
2. Call targets: named imports are the fastest map of behaviour.
3. Comparisons against constants: those constants are candidate keys, flags and
   buffer sizes.
4. `call rax` or `call [rbp-8]`: indirect calls, the hard part of static analysis.
