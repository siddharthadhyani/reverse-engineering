# Patching binaries

Patching is the last resort, after understanding. If a branch can be explained,
it can usually be forced in a debugger for one run; if a file must be changed
permanently, the change should be a byte range you can describe exactly.

Scope first: patch software you own, software whose licence permits it, CTF
binaries, or targets you have written permission to test. `ethics-and-legal.md`
covers the boundary.

## Order of preference

| Approach | Persistence | Breaks signatures | Use when |
| --- | --- | --- | --- |
| Breakpoint or register write in a debugger | one run | no | you only need one execution |
| Hook the function at load time (`LD_PRELOAD`, Frida) | one run | no | replacing behaviour, not bytes |
| Patch the file copy | permanent | usually | a shareable, reproducible change |
| Rebuild from source | best | no | source exists and matching the build is realistic |

Start at the top. The lower rows are more work and harder to undo.

## From address to file offset

A disassembler shows virtual addresses; a byte editor needs file offsets. Every
container has the same idea with different fields.

| Format | Mapping |
| --- | --- |
| ELF | find the `PT_LOAD` with `p_vaddr <= vaddr < p_vaddr + p_memsz`, then `offset = vaddr - p_vaddr + p_offset` |
| PE | `rva = vaddr - image_base`; find the section with `VirtualAddress <= rva < VirtualAddress + VirtualSize`, then `offset = rva - VirtualAddress + PointerToRawData` |
| Mach-O | find the segment with `vmaddr <= vaddr < vmaddr + vmsize`, then `offset = vaddr - vmaddr + fileoff` |

`scripts/elf_segments.py`, `scripts/pe_header.py` and `scripts/macho_header.py`
print those fields, which is usually faster than remembering where they sit.

Check the mapping before writing: dump 16 bytes at the calculated offset and
confirm they are the instruction you meant to change. A wrong segment base
produces a plausible-looking but useless patch.

## The two patches worth knowing

### Skipping a conditional branch

x86-64, a near conditional jump is `7x rel8` or `0f 8x rel32`:

```asm
74 0f        je  +0x0f        ; taken when ZF=1
eb 0f        jmp +0x0f        ; always
75 0f        jne +0x0f        ; taken when ZF=0
```

Changing `74` to `eb` makes the condition always true; `74` to `75` inverts it.
`90` is `nop` for a single byte, `66 0f 1f 44 00 00` for six.

AArch64, `b.cond` is one 32-bit word whose low four bits are the condition:

```asm
54 00 00 00   b.eq  ...       ; cond 0 = EQ
54 00 00 01   b.ne  ...       ; cond 1 = NE
1f 20 03 d5   nop
d6 5f 03 c0   ret
```

Flip the low nibble of the word to change the condition, or overwrite the word
with `nop` to remove the check entirely. Remember arm64 is little-endian in the
file: the bytes appear reversed relative to the value.

### Forcing a return value

Find the return path and set the register just before the epilogue: `mov eax, 1`
on x86-64 (`b8 01 00 00 00`), `mov w0, #1` on arm64 (`20 00 80 52`). This is
usually more robust than skipping the check, because the caller still receives a
value it expects.

## Signature and checksum consequences

| Format | What breaks | Fix |
| --- | --- | --- |
| Mach-O (Apple Silicon) | code signature: the binary will not execute | `codesign --force --sign - sample` for local ad-hoc use |
| Mach-O (notarised) | notarisation and Gatekeeper assessment | no local fix; notarisation requires the original developer |
| PE | `CheckSum` field (offset `0x40` of the optional header); enforced for drivers and some installers | recompute, or use a loader that ignores it |
| ELF | nothing, unless the target verifies its own hash | usually nothing |

Ad-hoc signing is not a bypass of Gatekeeper for downloaded software: it makes the
modified copy runnable on the machine that produced it. Anything distributed
further needs the same treatment as any unsigned binary.

Also expect runtime self-checks: a program that hashes its own `.text`, compares
`/proc/self/exe` against a stored hash, or re-verifies a signature will notice a
file patch even if the loader does not. Those checks are themselves a finding,
and often the more interesting one.

## Doing it safely

```bash
cp sample sample.orig
cp sample.orig sample.patched
shasum -a 256 sample.orig sample.patched
```

Apply with a script so the patch is reproducible:

```python
import sys
path, offset = sys.argv[1], int(sys.argv[2], 0)
before, after = bytes.fromhex(sys.argv[3]), bytes.fromhex(sys.argv[4])
data = bytearray(open(path, "rb").read())
assert data[offset:offset + len(before)] == before, "unexpected bytes at offset"
data[offset:offset + len(before)] = after
open(path, "wb").write(data)
```

The assertion is the important line. Without it, a patch applied to the wrong
build silently corrupts an instruction, and the resulting crash looks like a bug
in the target rather than in the patch.

For structured edits at scale, LIEF can rewrite headers, sections and symbols
without hand-computing offsets. It is a third-party dependency, so it does not
belong in this repository's standard-library-only scripts, but it is the right
tool outside it:

```python
import lief
binary = lief.parse("sample")
binary.patch_address(0x1000004e0, [0x1F, 0x20, 0x03, 0xD5])  # nop
binary.write("sample.patched")
```

## Non-destructive alternatives

Prefer these when the goal is observation rather than a permanent change:

```bash
# Linux: replace a libc call without touching the file
LD_PRELOAD=./hook.so ./sample

# macOS: same idea, subject to SIP and hardened runtime
DYLD_INSERT_LIBRARIES=./hook.dylib ./sample

# rewrite a linked library path
patchelf --replace-needed libfoo.so.1 libfoo.so.debug sample
install_name_tool -change @rpath/libfoo.dylib ./libfoo.dylib sample
```

A hook that logs arguments and calls the original changes less than a byte patch
and is far easier to explain afterwards. `dynamic-analysis.md` covers the hook
mechanics.

## Verifying a patch

1. Run the pristine copy and the patched copy through the same input.
2. Compare exit status, output, and the branch taken (a breakpoint on both sides
   makes this explicit).
3. Restore the original bytes and confirm the old behaviour returns. A patch you
   cannot undo is a patch you do not understand yet.
4. Record it in the notes table: offset, before, after, effect. `notes-template.md`
   has the columns.

## When not to patch

- The check is a signature verification and the input is signed data: patching the
  comparison usually breaks a later step that assumes it succeeded.
- The binary is a loader for encrypted code: patching the decryptor changes what
  gets mapped, not what the code does.
- The point is to understand the algorithm: a patch proves a branch, not a
  function's purpose.
