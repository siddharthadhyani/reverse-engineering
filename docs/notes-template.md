# Target notes template

Copy this into `notes/<target>.md` for each binary you study. Replace the
placeholders. The point of the fixed shape is that a week later you can tell what
you verified from what you assumed.

---

## `<target name>`

**Hash**: `sha256:...`
**Size**: `<bytes>` **Type**: `<ELF 64-bit PIE / Mach-O arm64 / PE32+>`
**Source**: `<where it came from; licence if known>`
**Analysed on**: `<date>`, `<OS>`, tools: `<ghidra 11.x / r2 5.x / gdb 14>`

### Objective

What question am I answering? "Does it phone home" and "recover the key check"
need different methods. One sentence.

### First look

```
file, size, sha256, permissions
strings of interest (with offsets)
imports / linked libraries
```

### Layout

| Section / segment | Offset | Size | Entropy | Notes |
| --- | --- | --- | --- | --- |
| `.text` | | | | |

### Entry point and control flow

- Entry: `<address or file offset>`
- Constructors / TLS callbacks: `<yes/no, addresses>`
- Obvious call chain: `<f1 -> f2 -> ...>`

### Interesting functions

| Address | Recovered name | Purpose | Evidence |
| --- | --- | --- | --- |
| `0x...` | `check_key` | compares input | breakpoint on `strcmp`, hit 3 times |

### Strings that mattered

| Offset | String | Where referenced |
| --- | --- | --- |

### Dynamic observations

| Observation | Method | Result |
| --- | --- | --- |
| input length | `strlen` breakpoint | 8 |
| failure path | ran with wrong key | prints `nope`, exit 1 |

### Hypotheses

- **H1**: `<claim>` — status: confirmed / rejected / untested. Evidence: `<...>`
- **H2**: ...

### Patches applied

| Offset | Before | After | Effect |
| --- | --- | --- | --- |
| `0x4011a5` | `74 0f` (je) | `eb 0f` (jmp) | bypasses the check |

### Open questions

- `<what would I look at next, and why>`

### Ethics and scope

- Authorisation for analysis: `<own binary / licensed / CTF / explicit permission>`
- Network used: `<none / isolated>`
- Sample committed to the repo? `<no — .gitignore excludes samples/>`

---

## Why each section exists

- **Hash and tool versions**: reproducibility. Behaviour differences between
  versions are common, and "it worked last week" needs a reference.
- **Layout table with entropy**: the packer evidence in one line, and it is the
  section you re-read when a hypothesis dies.
- **Evidence column**: the difference between a finding and a guess.
- **Patches table**: byte-level, because "I patched the jump" is not reproducible.
- **Open questions**: so the next session starts where the last one stopped
  instead of re-deriving the same context.
