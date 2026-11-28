"""Build minimal but structurally valid ELF and PE files for the parser tests.

These are synthetic: enough header, section and symbol data for the scripts to
parse, not runnable programs. Building them here means the tests do not need
committed binaries, which keeps the repo free of samples.
"""

from __future__ import annotations

import struct


def build_elf64() -> bytes:
    names = b"\x00.text\x00.rodata\x00.dynsym\x00.dynstr\x00.shstrtab\x00"
    name_offsets = {"text": 1, "rodata": 7, "dynsym": 15, "dynstr": 23, "shstr": 31}

    text = bytes.fromhex("554889e5b8010000005dc3") + b"\x90" * 0x10
    rodata = b"hello reverse engineering\x00" + b"\x00" * 7
    dynstr = b"\x00puts\x00main\x00"
    # null symbol, then puts (undefined), then main (defined function)
    dynsym = struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0)
    dynsym += struct.pack("<IBBHQQ", 1, 0x12, 0, 0, 0, 0)        # GLOBAL FUNC, undef
    dynsym += struct.pack("<IBBHQQ", 6, 0x12, 0, 1, 0x1000, 0x20)  # GLOBAL FUNC, .text

    layout: list[tuple[str, bytes]] = [
        ("text", text),
        ("rodata", rodata),
        ("dynsym", dynsym),
        ("dynstr", dynstr),
        ("shstr", names),
    ]

    offsets: dict[str, int] = {}
    cursor = 0x40
    for key, blob in layout:
        cursor = (cursor + 7) & ~7
        offsets[key] = cursor
        cursor += len(blob)
    shoff = (cursor + 7) & ~7

    sections = [
        struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 1, 0),
        struct.pack("<IIQQQQIIQQ", name_offsets["text"], 1, 0x6, 0x1000,
                    offsets["text"], len(text), 0, 0, 16, 0),
        struct.pack("<IIQQQQIIQQ", name_offsets["rodata"], 1, 0x2, 0x2000,
                    offsets["rodata"], len(rodata), 0, 0, 1, 0),
        struct.pack("<IIQQQQIIQQ", name_offsets["dynsym"], 11, 0x2, 0x2000,
                    offsets["dynsym"], len(dynsym), 4, 1, 8, 24),
        struct.pack("<IIQQQQIIQQ", name_offsets["dynstr"], 3, 0x2, 0x2000,
                    offsets["dynstr"], len(dynstr), 0, 0, 1, 0),
        struct.pack("<IIQQQQIIQQ", name_offsets["shstr"], 3, 0, 0,
                    offsets["shstr"], len(names), 0, 0, 1, 0),
    ]

    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    header = ident + struct.pack(
        "<HHIQQQIHHHHHH", 2, 0x3E, 1, 0x1000, 0, shoff, 0, 64, 0, 0, 64, 6, 5
    )

    blob = bytearray(header)
    for key, data in layout:
        blob += b"\x00" * (offsets[key] - len(blob))
        blob += data
    blob += b"\x00" * (shoff - len(blob))
    for section in sections:
        blob += section
    return bytes(blob)


def build_pe32plus() -> bytes:
    pe_offset = 0x80
    opt_size = 0xF0

    dos = bytearray(pe_offset)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, pe_offset)

    coff = struct.pack("<HHIIIHH", 0x8664, 2, 0x60000000, 0, 0, opt_size, 0x0022)

    optional = bytearray(opt_size)
    struct.pack_into("<H", optional, 0, 0x20B)
    struct.pack_into("<I", optional, 16, 0x1000)   # AddressOfEntryPoint
    struct.pack_into("<Q", optional, 24, 0x140000000)  # ImageBase
    struct.pack_into("<I", optional, 112, 0x2000)  # import directory RVA
    struct.pack_into("<I", optional, 116, 0x40)    # import directory size

    sections = b""
    for name, vsize, vaddr, rawsize, rawptr, chars in (
        (b".text", 0x200, 0x1000, 0x200, 0x400, 0x60000020),
        (b".rdata", 0x100, 0x2000, 0x200, 0x600, 0x40000040),
    ):
        sections += struct.pack(
            "<8sIIIIIIHHI", name, vsize, vaddr, rawsize, rawptr, 0, 0, 0, 0, chars
        )

    blob = bytes(dos) + b"PE\x00\x00" + coff + bytes(optional) + sections
    return blob + b"\x00" * 0x200
