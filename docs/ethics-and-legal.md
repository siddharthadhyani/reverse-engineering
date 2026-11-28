# Scope, ethics and legal notes

Reverse engineering is legal in many jurisdictions for interoperability, security
research, and repair, but the boundaries are set by contract and local law, not by
what a tool allows. This page is a checklist, not legal advice.

## Before you start

1. **Whose software is it?** Your own, or something whose licence permits study.
2. **What does the licence say?** Many EULAs prohibit reverse engineering; a
   licence prohibition is a contract issue even where the act itself is lawful.
3. **What are you allowed to do with what you learn?** Publishing a keygen and
   publishing a vulnerability write-up are very different acts.
4. **Where is the target's data from?** Other people's data brings privacy law
   into scope, independent of the software question.

## Work that is usually fine

- Analysis of software you wrote, or of open-source software under its licence.
- CTF challenges and crackmes, which exist to be solved. Read the event rules;
  some forbid sharing solutions until after the event.
- Interoperability work where you own both endpoints and the licence or law
  provides an exception.
- Security research on your own systems or under a bug bounty scope, obeying the
  programme's rules on disclosure timing and testing limits.
- Malware analysis in an isolated environment, for detection or response.

## Work that needs explicit permission

- Anything on a production system you do not own.
- Testing a third party's service, even "just" reading its client binary, where
  the terms prohibit it.
- Publishing details of an unfixed vulnerability, or of a bypass in someone's
  product, before coordinated disclosure.
- Redistributing samples, firmware images, or extracted keys.

## Handling samples

- Keep them out of git. This repo's `.gitignore` excludes `samples/*.bin` and
  `samples/*.exe` for exactly this reason.
- Isolate: a VM with no shared folders, snapshotted before execution, network
  off unless the behaviour needs it.
- Treat documents and archives as executable: a "PDF" that exploits a reader is
  still an executable payload.
- Do not upload samples you cannot legally distribute to public sandboxes.

## Disclosure

If you find a vulnerability:

1. Report privately to the vendor with reproduction steps and impact.
2. Agree a timeline. Ninety days is the common convention; the vendor's policy,
   or the bug bounty programme's rules, take precedence.
3. Publish only after a fix, or after the agreed window, and describe the issue
   without handing over a working exploit for systems that remain unpatched.
4. Keep the evidence trail: dates, versions, and what you tested. It is what makes
   a report credible.

## Attribution and credit

If you build on someone else's write-up, name it. If a tool is licensed
non-commercially (some decompilers are), using it in paid work may breach the
licence even though the analysis is lawful.

## A short rule of thumb

If the answer to "would the owner be comfortable with this?" is unclear, ask the
owner. A written answer is worth more than any amount of confidence about what the
law probably says.
