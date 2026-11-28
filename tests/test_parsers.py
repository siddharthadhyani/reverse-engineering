"""End-to-end tests for the scripts in scripts/.

Each test writes a fixture to a temporary directory, runs the script as a
subprocess (the way a user would), and asserts on the output. That keeps the
tests honest about the CLI, not just the parsing helpers.

Run with:
    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import (  # noqa: E402
    build_elf32,
    build_elf64,
    build_pe32,
    build_pe32plus,
    build_pe32plus_imports,
    build_macho64_arm64,
)

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TempFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, data: bytes) -> Path:
        path = self.dir / name
        path.write_bytes(data)
        return path


class ElfHeaderTests(TempFileTest):
    def test_reads_synthetic_elf(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_header.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("64-bit, little-endian", result.stdout)
        self.assertIn("x86-64", result.stdout)
        self.assertIn("entry       0x1000", result.stdout)
        self.assertIn(".rodata", result.stdout)
        self.assertIn("PROGBITS", result.stdout)

    def test_reads_synthetic_elf32(self) -> None:
        """The 32-bit path uses 40-byte section entries, not 64-byte ones."""
        path = self.write("fixture32.elf", build_elf32())
        result = run("elf_header.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("32-bit, little-endian", result.stdout)
        self.assertIn("x86\n", result.stdout)
        self.assertIn(".text", result.stdout)
        self.assertIn("PROGBITS", result.stdout)

    def test_rejects_non_elf(self) -> None:
        path = self.write("notelf.elf", b"plain text, not a binary")
        result = run("elf_header.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not an ELF file", result.stderr)


class ElfSymbolTests(TempFileTest):
    def test_lists_dynamic_symbols(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_symbols.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("puts", result.stdout)
        self.assertIn("main", result.stdout)
        self.assertIn("dynsym", result.stdout)

    def test_json_lists_selected_symbols(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_symbols.py", str(path), "--json", "--undefined")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertEqual([row["name"] for row in rows], ["puts"])
        self.assertTrue(rows[0]["undefined"])
        self.assertEqual(rows[0]["table"], "dynsym")

    def test_sort_by_size_puts_the_biggest_first(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_symbols.py", str(path), "--sort", "size")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()[1:]
        self.assertIn("main", lines[0])      # size 0x20
        self.assertIn("puts", lines[1])      # size 0

    def test_reads_elf32_symbols(self) -> None:
        """Elf32_Sym puts st_value before st_info; the 64-bit order is wrong here."""
        path = self.write("fixture32.elf", build_elf32())
        result = run("elf_symbols.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("main", result.stdout)
        self.assertIn("FUNC", result.stdout)
        self.assertIn("GLOBAL", result.stdout)
        # main is defined at 0x1000 with size 0x20; a 64-bit read order would
        # report a zero value and a bogus bind nibble.
        self.assertIn("1000     32  main", result.stdout)

    def test_undefined_filter(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_symbols.py", str(path), "--undefined")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("puts", result.stdout)
        self.assertNotIn("main", result.stdout)


class ElfSegmentTests(TempFileTest):
    def test_lists_load_and_stack_segments(self) -> None:
        path = self.write("fixture.elf", build_elf64(with_segments=True))
        result = run("elf_segments.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("LOAD", result.stdout)
        self.assertIn("r-x", result.stdout)
        self.assertIn("GNU_STACK", result.stdout)
        self.assertIn("LOAD          r-x", result.stdout)

    def test_absent_program_headers_are_reported(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("elf_segments.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no program header table", result.stderr)

    def test_flags_writable_executable_load(self) -> None:
        path = self.write("fixture.elf", build_elf64(with_segments=True))
        result = run("elf_segments.py", str(path), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        segments = json.loads(result.stdout)
        self.assertEqual(segments[0]["type"], "LOAD")
        self.assertEqual(segments[0]["permissions"], "r-x")
        self.assertEqual(segments[0]["vaddr"], 0x1000)
        self.assertEqual(segments[1]["type"], "GNU_STACK")
        self.assertEqual(segments[1]["permissions"], "rw-")


class EntropyTests(TempFileTest):
    def test_flags_high_entropy_block(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("section_entropy.py", str(path), "--threshold", "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(".text", result.stdout)
        self.assertIn("entropy", result.stdout)

    def test_json_lists_sections_in_entropy_order(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("section_entropy.py", str(path), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertTrue(rows)
        names = [row["section"] for row in rows]
        self.assertIn(".text", names)
        scores = [row["entropy"] for row in rows]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_min_size_drops_small_sections(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("section_entropy.py", str(path), "--min-size", "0x1000")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(".text", result.stdout)

    def test_threshold_filters_everything(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("section_entropy.py", str(path), "--threshold", "7.99")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(".text", result.stdout)


class PeHeaderTests(TempFileTest):
    def test_reads_synthetic_pe(self) -> None:
        path = self.write("fixture.exe", build_pe32plus())
        result = run("pe_header.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PE32+", result.stdout)
        self.assertIn("x86-64", result.stdout)
        self.assertIn("entry RVA 0x1000", result.stdout)
        self.assertIn(".rdata", result.stdout)
        self.assertIn("MEM_EXECUTE", result.stdout)

    def test_reads_synthetic_pe32(self) -> None:
        """PE32 keeps the data directories at a different offset than PE32+."""
        path = self.write("fixture32.exe", build_pe32())
        result = run("pe_header.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("format      PE32\n", result.stdout)
        self.assertIn("x86\n", result.stdout)
        self.assertIn("image base  0x400000", result.stdout)
        self.assertIn("import@0x2000", result.stdout)

    def test_rejects_missing_pe_signature(self) -> None:
        path = self.write("fake.exe", b"MZ" + b"\x00" * 0x200)
        result = run("pe_header.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no PE signature", result.stderr)


class PeImportTests(TempFileTest):
    def test_resolves_dll_and_functions(self) -> None:
        path = self.write("imports.exe", build_pe32plus_imports())
        result = run("pe_imports.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("KERNEL32.dll  (2 functions)", result.stdout)
        self.assertIn("ExitProcess", result.stdout)
        self.assertIn("Sleep", result.stdout)
        self.assertIn("2 import(s) from 1 DLL(s)", result.stderr)

    def test_json_keeps_structure(self) -> None:
        path = self.write("imports.exe", build_pe32plus_imports())
        result = run("pe_imports.py", str(path), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        table = json.loads(result.stdout)
        self.assertEqual(table[0]["dll"], "KERNEL32.dll")
        self.assertEqual(
            [func["name"] for func in table[0]["functions"]],
            ["ExitProcess", "Sleep"],
        )

    def test_empty_directory_is_reported(self) -> None:
        path = self.write("plain.exe", build_pe32plus())
        result = run("pe_imports.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no imports", result.stderr)

class MachoTests(TempFileTest):
    def test_describes_thin_arm64_slice(self) -> None:
        path = self.write("fixture.macho", build_macho64_arm64())
        result = run("macho_header.py", str(path), "--sections")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("arm64", result.stdout)
        self.assertIn("EXECUTE", result.stdout)
        self.assertIn("MH_PIE", result.stdout)
        self.assertIn("entry point file offset 0x1000", result.stdout)
        self.assertIn("segment __TEXT", result.stdout)
        self.assertIn("section __text", result.stdout)
        # Unnamed commands fell through as LC_0x2a before the table was filled in.
        self.assertIn("LC_SOURCE_VERSION x1", result.stdout)
        self.assertNotIn("LC_0x2a", result.stdout)

    def test_sections_are_hidden_by_default(self) -> None:
        path = self.write("fixture.macho", build_macho64_arm64())
        result = run("macho_header.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("segment __TEXT", result.stdout)
        self.assertNotIn("section __text", result.stdout)

    def test_rejects_unknown_magic(self) -> None:
        path = self.write("fake.macho", b"NOTM" + b"\x00" * 64)
        result = run("macho_header.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a Mach-O", result.stderr)


class SearchTests(TempFileTest):
    def test_finds_hex_pattern(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("search_bytes.py", str(path), "--hex", "7f454c46")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0x00000000", result.stdout)

    def test_finds_ascii_with_context(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("search_bytes.py", str(path), "--ascii", "reverse", "--context", "6")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("[hello reverse engin", result.stdout)

    def test_context_hex_prints_window_bytes(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run(
            "search_bytes.py", str(path), "--ascii", "reverse",
            "--context", "4", "--context-hex",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertTrue(lines[0].startswith("0x"))
        self.assertIn("6c6c6f20", lines[1])   # "llo " before the hit

    def test_hex_wildcards_match_any_byte(self) -> None:
        path = self.write("data.bin", b"\x48\x8b\x00\x24" + b"\x00" * 8 + b"\x48\x8b\x55\x24")
        result = run("search_bytes.py", str(path), "--hex", "48 8b ?? 24")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0x00000000", result.stdout)
        self.assertIn("0x0000000c", result.stdout)
        self.assertIn("2 match(es)", result.stderr)

    def test_hex_literal_is_not_treated_as_regex(self) -> None:
        path = self.write("data.bin", b"\x2e\x2e\x00" + b"\x41\x41")
        result = run("search_bytes.py", str(path), "--hex", "2e 2e")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1 match(es)", result.stderr)

    def test_missing_pattern_exits_one(self) -> None:
        path = self.write("fixture.elf", build_elf64())
        result = run("search_bytes.py", str(path), "--ascii", "definitely-absent")
        self.assertEqual(result.returncode, 1)


class HistogramTests(TempFileTest):
    def test_low_entropy_data(self) -> None:
        path = self.write("zeros.bin", b"\x00" * 4096)
        result = run("byte_histogram.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("entropy     0.000", result.stdout)
        self.assertIn("100.00%", result.stdout)

    def test_fail_over_exits_two_when_packed(self) -> None:
        path = self.write("random.bin", bytes(range(256)) * 4)
        result = run("byte_histogram.py", str(path), "--fail-over", "7.0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--fail-over", result.stderr)

    def test_fail_over_does_not_trip_below_threshold(self) -> None:
        path = self.write("text.bin", b"ab" * 2048)
        result = run("byte_histogram.py", str(path), "--fail-over", "7.0")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_json_output_is_parseable(self) -> None:
        path = self.write("random.bin", bytes(range(256)) * 4)
        result = run("byte_histogram.py", str(path), "--json", "--top", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["size"], 1024)
        self.assertEqual(report["distinct"], 256)
        self.assertAlmostEqual(report["entropy"], 8.0, places=3)
        self.assertEqual(len(report["top"]), 3)

    def test_random_data_is_high_entropy(self) -> None:
        path = self.write("random.bin", bytes(range(256)) * 16)
        result = run("byte_histogram.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("8.000 bits/byte", result.stdout)


class StringsTests(TempFileTest):
    def test_finds_ascii_strings_with_offsets(self) -> None:
        path = self.write("blob.bin", b"\x00\x00token one\x00\x00")
        result = run("strings_extract.py", str(path), "--min-length", "4")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0x00000002  token one", result.stdout)

    def test_unique_collapses_duplicates(self) -> None:
        path = self.write(
            "blob.bin", b"token one\x00token one\x00token two\x00"
        )
        result = run("strings_extract.py", str(path), "--unique")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("token one  (x2)", lines[0])
        self.assertIn("0x00000000", lines[0])
        self.assertIn("token two", lines[1])

    def test_encoding_choice_limits_scan(self) -> None:
        wide = "secret".encode("utf-16-le")
        path = self.write("blob.bin", b"plain\x00" + wide + b"\x00\x00")
        only_wide = run("strings_extract.py", str(path), "--encoding", "utf16")
        self.assertEqual(only_wide.returncode, 0, only_wide.stderr)
        self.assertIn("secret", only_wide.stdout)
        self.assertNotIn("plain", only_wide.stdout)

        both = run("strings_extract.py", str(path), "--utf16")
        self.assertEqual(both.returncode, 0, both.stderr)
        self.assertIn("plain", both.stdout)
        self.assertIn("secret", both.stdout)

    def test_rejects_zero_min_length(self) -> None:
        path = self.write("blob.bin", b"abc")
        result = run("strings_extract.py", str(path), "--min-length", "0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--min-length", result.stderr)

    def test_grep_filters_before_counting(self) -> None:
        path = self.write("blob.bin", b"alpha\x00beta\x00")
        result = run("strings_extract.py", str(path), "--grep", "bet")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("beta", result.stdout)
        self.assertNotIn("alpha", result.stdout)


class EntropyMapTests(TempFileTest):
    def test_maps_a_hole_next_to_random_data(self) -> None:
        path = self.write("blob.bin", b"\x00" * 0x1000 + bytes(range(256)) * 16)
        result = run("entropy_map.py", str(path), "--block", "0x1000", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["block"], 0x1000)
        self.assertAlmostEqual(report["blocks"][0]["entropy"], 0.0, places=3)
        self.assertAlmostEqual(report["blocks"][1]["entropy"], 8.0, places=3)
        self.assertAlmostEqual(report["max"], 8.0, places=3)

    def test_threshold_hides_calm_blocks(self) -> None:
        path = self.write("blob.bin", b"\x00" * 0x1000 + bytes(range(256)) * 16)
        result = run("entropy_map.py", str(path), "--block", "0x1000", "--threshold", "7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("0x00000000", result.stdout)
        self.assertIn("0x00001000", result.stdout)

    def test_rejects_empty_file(self) -> None:
        path = self.write("empty.bin", b"")
        result = run("entropy_map.py", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("empty file", result.stderr)


class HexdumpTests(TempFileTest):
    def test_dump_matches_offsets(self) -> None:
        path = self.write("data.bin", bytes(range(32)))
        result = run("hexdump.py", str(path), "--offset", "16", "--length", "16")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("00000010", result.stdout)
        self.assertIn("10 11 12 13", result.stdout)

    def test_collapses_zero_runs(self) -> None:
        path = self.write("holes.bin", b"\x00" * 128 + b"abcd" + b"\x00" * 32)
        result = run("hexdump.py", str(path), "--collapse")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0][:8], "00000000")
        self.assertEqual(lines[1], "*")
        self.assertIn("abcd", result.stdout)
        self.assertNotIn("00000040", result.stdout)

    def test_without_collapse_every_line_is_present(self) -> None:
        path = self.write("holes.bin", b"\x00" * 64)
        result = run("hexdump.py", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 4)

    def test_offset_past_end_is_an_error(self) -> None:
        path = self.write("data.bin", b"abc")
        result = run("hexdump.py", str(path), "--offset", "0x100")
        self.assertEqual(result.returncode, 1)
        self.assertIn("past end of file", result.stderr)


if __name__ == "__main__":
    unittest.main()
