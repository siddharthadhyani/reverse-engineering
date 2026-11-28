# `/bin/ls` (macOS)

**Hash**: `sha256:a7a0dcb67e60a7b726801c220a17ed7e139c99fe7c7bbacf4880e9779ba11e9c`
**Size**: 252512 bytes **Type**: Mach-O universal (3 slices)
**Source**: macOS system binary, signed, on the sealed system volume
**Analysed on**: 2026-11-28, macOS 27.2.1, Apple clang 21.0.0, arm64 host
**Tools**: `scripts/macho_header.py`, `scripts/strings_extract.py`, `scripts/hexdump.py`,
`otool`, `nm`, `file`

## Objective

Practise the whole workflow end to end on a binary that is stripped, signed, and
not mine: describe its structure, confirm what the static view leaves out, and
check runtime behaviour against a string found statically. No patching.

## First look

```
file /bin/ls        Mach-O universal binary with 3 architectures:
                    [x86_64] [arm64e] [arm64e.x1]
otool -L /bin/ls    libutil, libncurses.5.4, libSystem
sw_vers             27.2.1
```

`/bin/ls` is a fat binary, so every number below is per-slice and the slice has to
be chosen first. `file(1)` reports three: `x86_64`, `arm64e`, and `arm64e.x1`.

The two arm64e slices are not distinguished by this repo's parser, which prints
both as `arm64` because it ignores `cpusubtype`. Both report `LC_MAIN` entry file
offset `0x960`; the x86-64 slice reports `0x978`.

## Header facts (arm64 slice)

| Field | Value |
| --- | --- |
| filetype | `MH_EXECUTE` (2) |
| flags | `0x200085` — `MH_PIE`, `MH_NOUNDEFS`, `MH_TWOLEVEL`, `MH_DYLDLINK` |
| load commands | 20 (1712 bytes) |
| segments | 5 — `__PAGEZERO`, `__TEXT`, `__DATA_CONST`, `__DATA`, `__LINKEDIT` |
| entry | `LC_MAIN` file offset `0x960` |
| fixups | `LC_DYLD_CHAINED_FIXUPS`, `LC_DYLD_EXPORTS_TRIE` |
| uuid | `0a5a12d2-1bb8-30d7-a702-5ca628fb27c9` |

The x86-64 slice differs structurally: 18 load commands, 4 segments (no
`__DATA_CONST`), and `LC_DYLD_INFO_ONLY` instead of chained fixups. Same program,
different linkage technology per architecture — worth remembering before assuming
a tool that handles one slice handles the other.

## Layout (arm64 slice)

Sizes and entropies from the same parse; entropy computed per section, not per file.

| Section | Size | Entropy | Notes |
| --- | --- | --- | --- |
| `__TEXT,__text` | 15244 | 6.258 | code |
| `__TEXT,__auth_stubs` | 1344 | 4.060 | PAC-authenticated stubs; x86-64 slice uses plain `__stubs` |
| `__TEXT,__const` | 269 | 5.145 | |
| `__TEXT,__cstring` | 1283 | 5.229 | 118 printable strings in the whole file |
| `__TEXT,__unwind_info` | 272 | 3.826 | |
| `__DATA_CONST,__const` | 616 | 1.578 | |
| `__DATA_CONST,__auth_got` | 672 | 2.321 | |
| `__DATA_CONST,__got` | 48 | 1.820 | |
| `__DATA,__data` | 32 | 1.728 | |
| `__DATA,__common` | 176 | 1.874 | |
| `__DATA,__bss` | 344 | 2.299 | no file image |

Nothing here looks packed: no section above 6.3, a normal `__LINKEDIT` tail, and
the imports are all named. `__text` at 6.258 is high enough that an x86-calibrated
"packer if > 7.0" threshold is doing real work rather than being generous — but it
is also unremarkable for fixed-width arm64 code, which is a reminder that entropy
thresholds are architecture- and compiler-sensitive.

## Symbols

`nm -m /bin/ls` lists 274 external symbols across the three slices. Almost all are
undefined imports; the only defined symbol is `__mh_execute_header`, and every
local function is stripped.

Imports worth noting: `__stack_chk_fail` and `__stack_chk_guard` (stack protector
is on), `__maskrune` (wide-character classification, so `-q`/quoting handling goes
through libSystem rather than a local table), `__error` and `__stderrp`.

Because the code is stripped and much of libSystem lives in the dyld shared cache,
there is no symbol-level map of `ls` itself. Function boundaries must come from
`LC_FUNCTION_STARTS` or from recursive-descent disassembly, which is why the
"interesting functions" table below is imports and strings rather than addresses.

## Strings that mattered

File offsets are into the whole fat file, as reported by `strings_extract.py`.

| Offset | String | Note |
| --- | --- | --- |
| `0x8991`, `0x149c3`, `0x2c93b` | `unsupported --color value '%s' (must be always, auto, or never)` | once per slice |
| `0x8a95`, `0x14ac7`, `0x2ca3f` | `%s: directory causes a cycle` | once per slice |
| — | `CLICOLOR`, `CLICOLOR_FORCE`, `LSCOLORS`, `COLORTERM` | environment variables read for colour decisions |
| — | `total %qu` | the `total` line printed before a listing |

The three occurrences of each message, at three different addresses, are the
three architecture slices: the same source string compiled three times. The gaps
are unequal — `0xc032` between the first and second, `0x17f78` between the second
and third — which is the first indication that the slices are not the same size.

## Dynamic observations

Run directly, no debugger needed; the point was to tie a static string to observed
behaviour.

| Observation | Method | Result |
| --- | --- | --- |
| invalid colour mode | `ls --color=bogus` | prints the `unsupported --color value` string on stderr, exit `2` |
| missing path | `ls /nonexistent-path-xyz` | `ls: ...: No such file or directory`, exit `1` |
| GNU-style version flag | `ls --version` | `unrecognized option \`--version'` plus the usage line; this is BSD `ls` |

Exit `2` for a usage error and `1` for a runtime failure is consistent with the
`usage()` convention in BSD utilities, and it is the detail that tells you which
of the two failure paths you are on when scripting around it.

## Hypotheses

- **H1**: the duplicated strings are per-slice, not duplicated logic inside one
  slice. **Confirmed** — three slices, three offsets, matching `file(1)`.
- **H2**: the arm64 and x86-64 slices were linked with different dyld mechanisms.
  **Confirmed** — `LC_DYLD_CHAINED_FIXUPS` vs `LC_DYLD_INFO_ONLY`, and
  `__DATA_CONST` present only in the arm64 slice.
- **H3**: `libncurses` is linked for terminal width/capability queries used when
  laying out columns. **Untested** — would need to break on `setupterm`/`tigetnum`
  in lldb and confirm a hit during `ls` with multiple files.
- **H4**: entropy thresholds tuned on x86 PE/ELF code would be miscalibrated for
  arm64 here. **Reasoned, not measured** — no packed arm64 sample was compared.

## Patches applied

None, deliberately. `/bin/ls` is signed and lives on the sealed system volume;
modifying it breaks the signature and SIP, and no question here required it. The
useful observation is that "cannot patch" is a property of the environment, not of
the binary's difficulty.

## Open questions

- Decode `cpusubtype` to distinguish `arm64e` from `arm64e.x1` — currently both
  print as `arm64` in `scripts/macho_header.py`, which is a real limitation of the
  script and the reason the slice table above quotes `file(1)` rather than it.
- Symbolicate thunks against the dyld shared cache, so `__auth_stubs` targets show
  names instead of addresses.
- Confirm H3 by tracing `setupterm` during a multi-column listing.

## Ethics and scope

Analysis of a system binary on my own machine, read-only: no patching, no
redistribution of the binary, no attempt to bypass code signing. The binary is not
committed here — only these observations are.
