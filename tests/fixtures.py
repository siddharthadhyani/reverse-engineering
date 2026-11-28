"""Build minimal but structurally valid ELF and PE files for the parser tests.

These are synthetic: enough header, section and symbol data for the scripts to
parse, not runnable programs. Building them here means the tests do not need
committed binaries, which keeps the repo free of samples.
"""

from __future__ import annotations

import struct


def build_elf64(with_segments: bool = False) -> bytes:
    """Synthetic ELF64. Set with_segments to add a PT_LOAD and PT_GNU_STACK."""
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
    phnum = 2 if with_segments else 0
    phoff = 0x40 if with_segments else 0
    cursor = 0x40 + phnum * 56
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
        "<HHIQQQIHHHHHH", 2, 0x3E, 1, 0x1000, phoff, shoff, 0, 64, 56, phnum, 64, 6, 5
    )

    blob = bytearray(header)
    if with_segments:
        # PT_LOAD, PF_R|PF_X, and PT_GNU_STACK, PF_R|PF_W.
        blob += struct.pack(
            "<IIQQQQQQ", 1, 5, 0x40, 0x1000, 0x1000, 0x200, 0x200, 0x1000
        )
        blob += struct.pack(
            "<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16
        )
    for key, data in layout:
        blob += b"\x00" * (offsets[key] - len(blob))
        blob += data
    blob += b"\x00" * (shoff - len(blob))
    for section in sections:
        blob += section
    return bytes(blob)


def build_macho64_arm64() -> bytes:
    """Thin 64-bit arm64 Mach-O: one LC_SEGMENT_64 with one section, LC_MAIN.

    Macs are the machine most of these notes were written on, and the only
    Mach-O fixture until now was a file the parser had to reject.
    """
    seg_size = 72 + 80          # segment_command_64 plus one section_64
    main_size = 24
    source_size = 16
    sizeofcmds = seg_size + main_size + source_size

    header = struct.pack(
        "<IiiIIIII",
        0xFEEDFACF,   # MH_MAGIC_64
        0x0100000C,   # CPU_TYPE_ARM64
        0,            # cpusubtype
        2,            # MH_EXECUTE
        3,            # ncmds
        sizeofcmds,
        0x00200085,   # MH_PIE | MH_NOUNDEFS | MH_TWOLEVEL
        0,
    )

    seg = bytearray(seg_size)
    struct.pack_into("<II", seg, 0, 0x19, seg_size)          # LC_SEGMENT_64
    seg[8:24] = b"__TEXT".ljust(16, b"\x00")
    struct.pack_into("<QQQQ", seg, 24, 0x100000000, 0x4000, 0, 0x4000)
    struct.pack_into("<iiII", seg, 56, 5, 5, 1, 0)            # r-x, 1 section

    sect = bytearray(80)
    sect[0:16] = b"__text".ljust(16, b"\x00")
    sect[16:32] = b"__TEXT".ljust(16, b"\x00")
    struct.pack_into("<QQ", sect, 32, 0x100001000, 0x20)      # addr, size
    struct.pack_into("<I", sect, 48, 0x1000)                 # file offset
    seg[72:] = sect

    entry = struct.pack("<IIQQ", 0x80000028, main_size, 0x1000, 0)  # LC_MAIN
    # LC_SOURCE_VERSION: uint64 version, encoded as A.B.C.D.E 24-bit fields.
    version = struct.pack("<IIQ", 0x2A, source_size, 0)
    return bytes(header) + bytes(seg) + entry + version


def build_elf32() -> bytes:
    """Same shape as build_elf64, but with the narrow 32-bit layouts.

    The two classes differ in more than field width: ELF32 symbol entries put
    st_value before st_info, so a parser that reuses the 64-bit field order
    silently reports garbage values here.
    """
    names = b"\x00.text\x00.rodata\x00.dynsym\x00.dynstr\x00.shstrtab\x00"
    name_offsets = {"text": 1, "rodata": 7, "dynsym": 15, "dynstr": 23, "shstr": 31}

    text = bytes.fromhex("5589e5b8010000005dc3") + b"\x90" * 0x10
    rodata = b"hello reverse engineering\x00" + b"\x00" * 7
    dynstr = b"\x00puts\x00main\x00"
    # Elf32_Sym: st_name, st_value, st_size, st_info, st_other, st_shndx
    dynsym = struct.pack("<IIIBBH", 0, 0, 0, 0, 0, 0)
    dynsym += struct.pack("<IIIBBH", 1, 0, 0, 0x12, 0, 0)       # GLOBAL FUNC, undef
    dynsym += struct.pack("<IIIBBH", 6, 0x1000, 0x20, 0x12, 0, 1)  # GLOBAL FUNC, .text

    layout: list[tuple[str, bytes]] = [
        ("text", text),
        ("rodata", rodata),
        ("dynsym", dynsym),
        ("dynstr", dynstr),
        ("shstr", names),
    ]

    offsets: dict[str, int] = {}
    cursor = 0x34  # sizeof(Elf32_Ehdr)
    for key, blob in layout:
        cursor = (cursor + 3) & ~3
        offsets[key] = cursor
        cursor += len(blob)
    shoff = (cursor + 3) & ~3

    def shdr(name: int, stype: int, flags: int, addr: int, off: int, size: int,
             link: int = 0, info: int = 0, align: int = 1, entsize: int = 0) -> bytes:
        return struct.pack("<IIIIIIIIII", name, stype, flags, addr, off, size,
                           link, info, align, entsize)

    sections = [
        shdr(0, 0, 0, 0, 0, 0),
        shdr(name_offsets["text"], 1, 0x6, 0x1000, offsets["text"], len(text), 0, 0, 4, 0),
        shdr(name_offsets["rodata"], 1, 0x2, 0x2000, offsets["rodata"], len(rodata)),
        shdr(name_offsets["dynsym"], 11, 0x2, 0x2000, offsets["dynsym"], len(dynsym),
             4, 1, 4, 16),
        shdr(name_offsets["dynstr"], 3, 0x2, 0x2000, offsets["dynstr"], len(dynstr)),
        shdr(name_offsets["shstr"], 3, 0, 0, offsets["shstr"], len(names)),
    ]

    ident = b"\x7fELF" + bytes([1, 1, 1, 0]) + b"\x00" * 8
    header = ident + struct.pack(
        "<HHIIIIIHHHHHH", 2, 0x03, 1, 0x1000, 0, shoff, 0, 52, 0, 0, 40, 6, 5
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
    # Data directories start at optional header offset 112 for PE32+. Index 1
    # is the import directory, so it sits at 112 + 1 * 8.
    struct.pack_into("<I", optional, 120, 0x2000)  # import directory RVA
    struct.pack_into("<I", optional, 124, 0x40)    # import directory size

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


def build_pe32plus_imports() -> bytes:
    """PE32+ with one import descriptor for KERNEL32.dll, laid out in .rdata.

    Layout inside .rdata (RVA 0x2000, raw 0x600):
        0x00  import descriptor
        0x14  null descriptor
        0x28  "KERNEL32.dll"
        0x38  import lookup table (ILT)
        0x50  import address table (IAT)
        0x68  hint/name for ExitProcess
        0x78  hint/name for Sleep
    """
    pe_offset = 0x80
    opt_size = 0xF0
    raw_rdata = 0x600

    dos = bytearray(pe_offset)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, pe_offset)

    coff = struct.pack("<HHIIIHH", 0x8664, 2, 0x60000000, 0, 0, opt_size, 0x0022)

    optional = bytearray(opt_size)
    struct.pack_into("<H", optional, 0, 0x20B)
    struct.pack_into("<I", optional, 16, 0x1000)        # AddressOfEntryPoint
    struct.pack_into("<Q", optional, 24, 0x140000000)   # ImageBase
    struct.pack_into("<I", optional, 108, 16)          # NumberOfRvaAndSizes
    struct.pack_into("<I", optional, 120, 0x2000)      # import directory RVA
    struct.pack_into("<I", optional, 124, 0x28)        # import directory size

    sections = b""
    for name, vsize, vaddr, rawsize, rawptr, chars in (
        (b".text", 0x200, 0x1000, 0x200, 0x400, 0x60000020),
        (b".rdata", 0x200, 0x2000, 0x200, 0x600, 0x40000040),
    ):
        sections += struct.pack(
            "<8sIIIIIIHHI", name, vsize, vaddr, rawsize, rawptr, 0, 0, 0, 0, chars
        )

    rdata = bytearray(0x200)
    struct.pack_into("<IIIII", rdata, 0x00, 0x2038, 0, 0, 0x2028, 0x2050)
    rdata[0x28 : 0x28 + len(b"KERNEL32.dll\x00")] = b"KERNEL32.dll\x00"
    struct.pack_into("<QQQ", rdata, 0x38, 0x2068, 0x2078, 0)
    struct.pack_into("<QQQ", rdata, 0x50, 0x2068, 0x2078, 0)
    struct.pack_into("<H", rdata, 0x68, 0)              # hint
    rdata[0x6A : 0x6A + len(b"ExitProcess\x00")] = b"ExitProcess\x00"
    struct.pack_into("<H", rdata, 0x78, 1)              # hint
    rdata[0x7A : 0x7A + len(b"Sleep\x00")] = b"Sleep\x00"

    headers = bytes(dos) + b"PE\x00\x00" + coff + bytes(optional) + sections
    blob = bytearray(headers)
    blob += b"\x00" * (0x400 - len(blob))   # pad to the first raw section
    blob += b"\x00" * 0x200                # .text
    assert len(blob) == raw_rdata
    blob += rdata
    return bytes(blob)


def build_pe32() -> bytes:
    """PE32 (32-bit) twin of build_pe32plus.

    The optional header is shorter and ImageBase is four bytes, so the data
    directories sit at a different offset: a parser that hardcodes the PE32+
    layout reads the directory block past the end of the header.
    """
    pe_offset = 0x80
    opt_size = 0xE0

    dos = bytearray(pe_offset)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, pe_offset)

    coff = struct.pack("<HHIIIHH", 0x14C, 2, 0x60000000, 0, 0, opt_size, 0x0102)

    optional = bytearray(opt_size)
    struct.pack_into("<H", optional, 0, 0x10B)
    struct.pack_into("<I", optional, 16, 0x1000)       # AddressOfEntryPoint
    struct.pack_into("<I", optional, 28, 0x00400000)   # ImageBase
    struct.pack_into("<I", optional, 92, 16)           # NumberOfRvaAndSizes
    # Directories start at 96 for PE32; index 1 is the import directory.
    struct.pack_into("<I", optional, 104, 0x2000)      # import directory RVA
    struct.pack_into("<I", optional, 108, 0x40)        # import directory size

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
