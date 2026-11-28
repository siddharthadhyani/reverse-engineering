# Learning path

An order that keeps each new skill checkable against something concrete. Every
stage ends with a question you can answer, not just reading you can tick off.

## 1. Reading binaries by hand

- Hex fundamentals: offsets, little-endian words, why `0x0000000a` appears as
  `0a 00 00 00`.
- Walk an ELF header with `xxd` before using a tool that does it for you.
- Commands: `file`, `xxd`, `readelf -h/-S/-l`.

**Check:** from a hex dump alone, name the architecture, class and entry point.

## 2. Assembly, enough of it

- Pick one architecture and stay there. x86-64 is the most documented.
- Registers, calling convention (System V: `rdi rsi rdx rcx r8 r9`), stack
  frames, `lea` vs `mov`, the common branch forms.
- Compile small C functions and read the output: `gcc -O0 -S`, then `-O2`.

**Check:** predict the disassembly of a ten-line C function before compiling it.

## 3. Static analysis workflow

- `objdump -d -M intel`, symbol tables, cross references.
- Ghidra decompiler: rename variables, follow types, trust nothing blindly.
- Recognise idioms: string length loops, `memcpy` inlined, switch jump tables.

**Check:** recover the structure of a small crackme without running it.

## 4. Dynamic analysis

- `gdb` basics: breakpoints, `x/16i $pc`, `info registers`, stepping through a
  call and out again.
- `strace` / `ltrace` to see the interface between the program and the OS.
- Patch a conditional jump to skip a check, then explain why that worked.

**Check:** find the comparison that decides success in a binary you have never
seen, using a breakpoint on the branch.

## 5. File formats and unpacking

- PE structure and imports; `.NET` and Java as bytecode rather than native code.
- Packer tells: section names, entropy, tiny import table, self-modifying code.
- Unpack a simple UPX sample: `upx -d`, then compare section entropy before and
  after. The `scripts/section_entropy.py` output is the before/after evidence.

**Check:** state which section the unpacked code appeared in and why.

## 6. Writing it down

- Keep one notes file per target: hash, tooling versions, offsets, hypotheses,
  what you ruled out.
- Reproduce findings from a clean copy of the binary.
- For anything you did not write, work inside the licence and the law.

## Practice targets, in increasing difficulty

1. Binaries you compile yourself with different optimisation levels.
2. `crackme` collections that ship with source, so you can check your answer.
3. CTF reversing challenges from past public events.
4. Malware analysis only in an isolated VM, and only from public sample sets
   that are meant to be studied.

## Reading list

- *Practical Reverse Engineering* (Dang, Gazet, Bachaalany): formats and ARM/x86.
- *The IDA Pro Book*: mostly transfers to Ghidra and Binary Ninja.
- Intel Software Developer's Manual, volume 2: the instruction reference you
  will actually look things up in.
