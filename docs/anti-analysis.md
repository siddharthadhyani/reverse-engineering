# Anti-analysis notes

Techniques that make a sample behave differently under observation, and the
tell-tales that let you find them statically. Written for analysing software you
are authorised to analyse; the same knowledge is what makes defensive tooling
work.

## Anti-debugging

| Technique | Platform | What you see |
| --- | --- | --- |
| `IsDebuggerPresent` | Windows | import from `kernel32`, tested early |
| `CheckRemoteDebuggerPresent` | Windows | import, plus a branch to a decoy path |
| `NtQueryInformationProcess` | Windows | class `ProcessDebugPort` (7), `ProcessDebugFlags` (0x1F) |
| `ptrace(PTRACE_TRACEME)` | Linux | `syscall` with `rax=101`, `rdi=0`; failure means already traced |
| `TracerPid` in `/proc/self/status` | Linux | open/read of that path |
| `sysctl` `P_TRACED` | macOS | `sysctl` with `KERN_PROC` |
| `int3` / signal handlers | all | `SIGTRAP` handler that alters control flow |

A check that only runs at startup is usually bypassed by patching one branch.
A check scattered through the code, or in a timer callback, is not.

## Timing checks

`rdtsc` pairs around a block, or `QueryPerformanceCounter` / `clock_gettime`
calls, measure whether execution took longer than expected. Under a debugger,
single-stepping makes the delta huge. Find them by looking for two reads of the
same clock source with a subtraction and a comparison against a large constant.

Defeating them by hand: break *after* the second read and set the delta to zero,
rather than trying to make the debugger fast.

## VM and sandbox detection

Cheap environment fingerprints, mostly string and registry artefacts:

- Device names (`\\\\.\\VBoxMiniRdrDN`, `vmci`, `vmhgfs`), MAC prefixes
  (`08:00:27` VirtualBox, `00:0C:29` VMware, `00:50:56` VMware).
- Processes and services: `vmtoolsd`, `VBoxService`, `vmsrvc`, `xenservice`.
- CPUID hypervisor bit (`ecx` bit 31 of leaf 1) and hypervisor vendor string
  (leaf `0x40000000`).
- Very small disk, one CPU, low RAM, or a `C:\` with almost nothing installed.
- Uptime checked against a threshold; a freshly booted analysis VM fails.

## Packing and obfuscation

Packer tells, in the order they are cheapest to check:

1. Section names that are not standard: `UPX0`, `UPX1`, `.aspack`, `.themida`.
2. Import table with almost nothing, or only `LoadLibrary` + `GetProcAddress`.
3. High entropy in a section that should hold code (`scripts/section_entropy.py`).
4. Writable and executable section: the stub unpacks into memory it can run.
5. Entry point in a small section with a large following section.

Unpacking approach: run the sample, break when the entry section becomes
executable, dump the region, then rebuild imports. For UPX specifically,
`upx -d` works when the header was not modified.

## Anti-disassembly

- Jump into the middle of an instruction so linear disassembly desynchronises.
- Conditional jump where both targets are the same, with junk bytes after the
  never-taken path.
- Data interleaved with code, addressed by `call $+5` / `pop` tricks to learn
  the current address.
- `push`/`ret` used as an obfuscated jump.

Fixes: recursive-descent disassembly (Ghidra and r2 do this by default), and
following every computed target. When a listing looks garbled, disassemble from
the actual branch target, not from the function start.

## Self-modifying and generated code

Code that rewrites itself defeats static analysis by construction. Common shapes:

- `VirtualAlloc(PAGE_EXECUTE_READWRITE)` followed by a loop that decrypts into
  the buffer and a `call` of that buffer.
- `mprotect` with `PROT_EXEC` on a buffer that was previously data.
- Threads created with a start address that is not in a code section (Windows
  thread-pool callbacks, `TLS` callbacks).

TLS callbacks deserve a mention: on Windows they run *before* the entry point,
so a debugger that breaks at the entry point misses the interesting work.

## Environment-aware behaviour

Samples frequently branch on things that are hard to fake: language of the OS,
keyboard layout, presence of specific fonts, screen resolution, or the contents
of a document. When a sample "does nothing", check whether it took a decoy path:
set a breakpoint on the branch rather than the payload.

## Documenting findings

For each technique you meet, record:

- Where it is (file offset, and the virtual address per run if PIE).
- What it reads or calls.
- What changes if the check fails.
- Whether you patched it, and the exact bytes before and after.

Patching notes without byte-level detail are not reproducible a week later.
