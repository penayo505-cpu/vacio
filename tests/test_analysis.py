import csv
import random
import tempfile
import unittest
from pathlib import Path

from analyzer import analyze
from file_reader import read_folder, read_pasted, read_txt
from report_generator import export, status


def entries(numbers):
    return read_pasted("\n".join(f"001-001 {number}.pdf" for number in numbers))


class AnalysisTests(unittest.TestCase):
    def test_complete_ordered(self):
        result = analyze(entries([3178, 3179, 3180, 3181]))
        self.assertEqual(result.missing_count, 0)
        self.assertEqual(status(result), "SECUENCIA COMPLETA. NO FALTAN FACTURAS")

    def test_complete_unsorted(self):
        result = analyze(entries([3180, 3178, 3181, 3179]))
        self.assertEqual(list(result.missing_numbers()), [])
        self.assertEqual(result.found, 4)

    def test_consecutive_gaps(self):
        result = analyze(entries([4573, 4577]))
        self.assertEqual(list(result.missing_numbers()), [4574, 4575, 4576])

    def test_late_entries(self):
        numbers = [3269, 3270, 3414, 3263, 3268, 3267]
        result = analyze(entries(numbers))
        self.assertEqual(set(result.counts), set(numbers))
        self.assertEqual(list(result.missing_numbers()), sorted(set(range(3263, 3415)) - set(numbers)))

    def test_filenames_with_pdf_before_first_dot(self):
        names = ["001-001 4827pdf.pdf", "001-001 4828pdf.pdf"]
        names.extend(f"001-001 {number} pdf.pdf" for number in range(4829, 4835))
        result = analyze(read_pasted("\n".join(names)))
        self.assertEqual(set(result.counts), set(range(4827, 4835)))
        self.assertEqual(result.invalid, [])
        self.assertEqual(result.missing_count, 0)

        extra = analyze(read_pasted(
            "001-001-4835PDF.pdf\n001-001 4836pdf99.pdf\n001-001 factura 4837.pdf"
        ))
        self.assertEqual(set(extra.counts), {4835, 4836})
        self.assertEqual(len(extra.invalid), 1)

    def test_duplicates(self):
        result = analyze(entries([3178, 3179, 3179, 3180]))
        self.assertEqual(result.duplicates, {3179: 2})
        self.assertEqual(result.found, 3)
        self.assertEqual(result.missing_count, 0)

    def test_manual_range(self):
        result = analyze(entries([3178, 3179, 3181, 3182, 3184, 3185]), 3178, 3185)
        self.assertEqual(list(result.missing_numbers()), [3180, 3183])
        self.assertEqual(result.expected, 8)

    def test_invalid_lines_and_windows_filenames(self):
        raw = (
            '  "C:\\Users\\BM\\2024\\001-001   3178.PDF"  \r\n'
            'sin factura\r\n\r\n'
            'C:\\3179\\archivo.pdf\r\n'
            "  '001-001 3180 .pdf'  \r\n"
            '001-001 extra 3179.pdf\r\n'
            '001-001 3181.pdf'
        )
        result = analyze(read_pasted(raw))
        self.assertEqual([row[0] for row in result.invalid], [2, 4, 6])
        self.assertEqual(list(result.missing_numbers()), [3179])
        self.assertEqual(set(result.counts), {3178, 3180, 3181})

    def test_real_unsorted_case(self):
        expected = [4510, 4542, 4574, 4575, 4576, 4582, 4583, 4588, 4589, 4590, 4660, 4743, 4744, 4759]
        numbers = sorted(set(range(4479, 4765)) - set(expected))
        random.Random(4479).shuffle(numbers)
        result = analyze(entries(numbers))
        self.assertEqual(result.missing_count, 14)
        self.assertEqual(result.found, 272)
        self.assertEqual(list(result.missing_numbers()), expected)

    def test_boundaries_outside_and_reversed(self):
        result = analyze(entries([3176, 3179, 3180, 3180, 3183]), 3178, 3182)
        self.assertEqual(list(result.missing_numbers()), [3178, 3181, 3182])
        self.assertEqual(result.outside, (3176, 3183))
        self.assertEqual(result.duplicates, {3180: 2})
        self.assertEqual(result.found, 2)
        with self.assertRaisesRegex(ValueError, "inicial"):
            analyze(entries([3179]), 3180, 3179)

    def test_single_boundary_and_empty_source(self):
        self.assertEqual(list(analyze(entries([3, 4]), start=1).missing_numbers()), [1, 2])
        self.assertEqual(list(analyze(entries([3, 4]), end=6).missing_numbers()), [5, 6])
        result = analyze(read_pasted("error"), 1, 10)
        self.assertFalse(result.counts)
        self.assertEqual(list(result.missing_numbers()), [])
        self.assertIn("No se encontraron", status(result))

    def test_large_input_and_sparse_range(self):
        result = analyze(entries(range(50000, 0, -1)), 1, 10**18)
        self.assertEqual(result.found, 50000)
        self.assertEqual(result.missing_count, 10**18 - 50000)
        self.assertEqual(list(result.missing_numbers(10**18 - 50002, 500)), [10**18 - 1, 10**18])


class IOTests(unittest.TestCase):
    def test_folder_is_read_only_and_checks_invalid_names(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in ("001-001 18.PDF", "001-001 20.pdf", "informe.pdf", "ignore.txt"):
                (folder / name).write_bytes(b"original")
            (folder / "001-001 19.pdf").mkdir()
            result = analyze(read_folder(folder))
            self.assertEqual(list(result.missing_numbers()), [19])
            self.assertEqual(len(result.invalid), 2)
            self.assertEqual((folder / "001-001 18.PDF").read_bytes(), b"original")

    def test_optional_extensions_and_separators_in_all_sources(self):
        names = [
            "001-001 4827.pdf.pdf",
            "001-001 4828.pdf",
            "001-001-4829",
            "001-001-4830.PDF.PDF",
            "001-001 4831",
            "001-001 - 4832.docx",
            "001-001-A4833.pdf",
        ]
        raw = "\n".join(names)
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in names:
                (folder / name).touch()
            listing = folder / "lista.txt"
            listing.write_text(raw, encoding="utf-8")
            sources = (read_pasted(raw), read_txt(listing), read_folder(folder))
            for source, warnings in zip(sources, (1, 1, 2)):
                result = analyze(source)
                self.assertEqual(set(result.counts), set(range(4827, 4833)))
                self.assertEqual(result.missing_count, 0)
                self.assertEqual(len(result.invalid), warnings)

    def test_txt_encodings(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "lista.txt"
            for encoding in ("utf-8-sig", "utf-16", "utf-32", "cp1252"):
                with self.subTest(encoding=encoding):
                    path.write_text('C:\\Administración\\001-001 12.pdf\n001-001 14.PDF', encoding=encoding)
                    self.assertEqual(list(analyze(read_txt(path)).missing_numbers()), [13])

    def test_reports_and_original_protection(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "origen.txt"
            original = "001-001 5.pdf\n=AVISO\n001-001 10.pdf\n001-001 10.pdf"
            source.write_text(original, encoding="utf-8")
            result = analyze(read_txt(source), 4, 8)
            for kind, name in (("txt", "completo.txt"), ("missing", "faltantes.txt"), ("csv", "informe.csv")):
                export(result, folder / name, kind, source)
            self.assertEqual((folder / "faltantes.txt").read_text(), "4\n6\n7\n8\n")
            report = (folder / "completo.txt").read_text(encoding="utf-8")
            for heading in ("RESUMEN", "FACTURAS FALTANTES", "DUPLICADOS", "FUERA DEL RANGO", "ARCHIVOS NO RECONOCIDOS"):
                self.assertIn(heading, report)
            self.assertIn("10 (2 apariciones)", report)
            with (folder / "informe.csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=";"))
            self.assertIn(["Fuera del rango", "10", "2", "", "", ""], rows)
            self.assertIn("'=AVISO", rows[-1])
            with self.assertRaises(ValueError):
                export(result, source, "txt", source)
            with self.assertRaises(ValueError):
                export(result, folder / "documento.PDF", "txt")
            self.assertEqual(source.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
