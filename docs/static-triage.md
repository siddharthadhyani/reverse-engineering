# Static triage

Triage is the first hour with an unknown file. The goal is not to understand it,
it is to decide what it is, what it talks to, and which question is worth the
next hour. Every note below is cheap enough to run before touching a debugger.

## Set up before looking

```bash
mkdir -p /tmp/triage && cp "$BIN" /tmp/triage/sample && cd /tmp/triage
chmod +x sample                        # only if it is meant to be executable
shasum -a 256 sample | tee sample.sha256
file sample
stat -f '%z bytes, created %SB' sample # Linux: stat -c '%s bytes'
```

Work on the copy. Record the hash before and after: a file that changes size
during static analysis is either self-modifying or being modified by something on
the same machine.

## The four questions

Ask them in this order, because each answer narrows the next.

| # | Question | Cheapest evidence | What a surprising answer means |
| --- | --- | --- | --- |
| 1 | What is it? | `file`, magic bytes, first 64 bytes | container that is not ELF/PE/Mach-O: see `other-containers.md` |
| 2 | What does it need from the outside? | imports, linked libraries, `strings` for URLs | almost no imports plus high entropy: packed or statically linked |
| 3 | What does it say? | `strings -n 6`, UTF-16LE strings | messages, paths, protocol names, build paths, panic text |
| 4 | Where does code stop being code? | section table, block entropy | a large high-entropy region outside `.text`: compressed payload or resources |

## Question 1: what is it

```bash
file sample
xxd -l 64 sample
python3 scripts/entropy_map.py sample --block 0x1000
```

`file` is a set of heuristics, not an authority. Read the first 16 bytes yourself
when it says "data": an ELF you expected starts `7f 45 4c 46`, a PE starts `4d 5a`,
and both `04 22 4d 18` (32-bit little-endian) and `cf fa ed fe` (64-bit
little-endian Mach-O) are common on macOS.

If the magic is `CAFEBABE`, decide between a Java class file and a Mach-O fat
binary by the next four bytes: a fat header has a plausible architecture count,
a class file has a minor/major version pair such as `00 00 00 34`.

## Question 2: dependencies

```bash
# ELF
python3 scripts/elf_symbols.py sample | grep UND
readelf -d sample | grep NEEDED

# PE
python3 scripts/pe_imports.py sample

# Mach-O
otool -L sample
python3 scripts/macho_header.py sample | grep -E 'dylib|entry'

# everything
strings -n 6 sample | grep -E '^https?://|\.dll$|\.dylib$|\.so(\.|$)'
```

Read the import list as a capability list:

| Imports you see | Suggests |
| --- | --- |
| `socket`, `connect`, `getaddrinfo`, `recv`/`send` | network client or server |
| `CreateProcess`, `ShellExecute`, `execve`, `posix_spawn` | launcher, installer, dropper |
| `CryptEncrypt`, `CCCrypt`, `EVP_*` | payload or credential handling |
| `ptrace`, `IsDebuggerPresent`, `sysctl` with `KERN_PROC` | anti-debugging, see `anti-analysis.md` |
| `LoadLibrary`/`GetProcAddress` or `dlsym` and little else | resolving the real API later, often deliberately |
| only `malloc`/`memcpy`/`memset` plus a syscall table | statically linked or custom runtime |

A tiny import table in a binary of a few hundred kilobytes is the classic packer
signal, but static linking with `-static` looks the same. `strings` separates
them: a Go or Rust binary still carries runtime names, a packed one usually does
not.

## Question 3: strings

```bash
python3 scripts/strings_extract.py sample --min-length 6 --unique
strings -el sample | less          # UTF-16LE, where Windows keeps text
python3 scripts/search_bytes.py sample --hex "68 74 74 70" --context 8
```

What to pull out, in priority order:

1. Error and usage messages: they name features and often the function that
   produced them.
2. Paths: build directories leak the compiler and sometimes the username; config
   paths name the product's data model.
3. URLs, hostnames, user-agent strings, and `\r\n`-terminated protocol verbs.
4. Version strings and hashes: use them to find the exact upstream release.
5. Format strings (`%s`, `%d`, `%08x`): the shape of logging and parsing code.

Do not conclude from a string alone. `"AES-256-GCM"` in `.rodata` may be a
comment, an unused struct, or a log line. The string is a lead; the cross
reference to it is the evidence.

## Question 4: where the code stops

```bash
python3 scripts/section_entropy.py sample --min-size 0x1000
python3 scripts/entropy_map.py sample --block 0x1000 --threshold 7.0
python3 scripts/hexdump.py sample --offset 0x1000 --collapse
```

Interpreting the numbers:

| Observation | Likely explanation |
| --- | --- |
| `.text` around 5.5 to 6.5 bits/byte | normal compiled code |
| a section at 7.9+ bits/byte, page-aligned, size close to the file | compressed or encrypted blob |
| high entropy only in the last part of the file, outside any section | overlay: installer payload, appended archive, dropper |
| low overall entropy but a small high-entropy island | embedded key, compressed resource, or a single encrypted config |
| entropy lower than expected in `.text`, with long runs of one byte | padding, a jump into the middle, or a nearly empty stub |

Entropy is a heuristic, not a verdict. A PNG or a ZIP resource is high entropy by
design, and a 256-byte block cannot reach 8.0 meaningfully. Compare sections
against each other, not against a universal threshold.

## Time boxes

| Phase | Budget | Output |
| --- | --- | --- |
| identify | 5 min | hash, container, arch, size, linked libraries |
| strings and imports | 15 min | a candidate capability list and 3 leads |
| structure | 15 min | section/segment table, entropy, entry point |
| decide | 5 min | one question for the next session, written down |

Stop at the time box even if the answer is incomplete. The point of triage is to
make the next hour cheaper, and a half-written note is worth more than a
perfectly understood function with no record of it.

## Escalation signals

Move from triage to full analysis when any of these appear:

- The entry point is not in the only executable section.
- The imports resolve almost everything through `dlsym`/`GetProcAddress`.
- A high-entropy region has a header near its start (`MZ`, `\x7fELF`, `PK`).
- The binary writes to its own image or to executable memory.
- Strings mention another executable that is not present.

Move to dynamic analysis when static evidence is ambiguous: a packer that unpacks
in memory, an API resolved at runtime, or a branch whose condition depends on the
environment. See `dynamic-analysis.md`.

## Triage is not analysis

The output of triage is a filled-in notes file (`notes-template.md`) with:

- what the file is, with a hash;
- what it can do, with the import or string that implies it;
- what is unexplained;
- the single question worth pursuing next.

Anything stronger than that belongs in a later session, where it can be checked.
