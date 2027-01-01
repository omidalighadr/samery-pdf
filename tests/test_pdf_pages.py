import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from pypdfium2 import PdfDocument

from pdf_pages import main


class PDFPagesTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.first = self.make_pdf("first.pdf", [100, 200, 300])
        self.second = self.make_pdf("second.pdf", [400])
        self.output = self.root / "result.pdf"

    def make_pdf(self, filename, widths):
        path = self.root / filename
        with PdfDocument.new() as pdf:
            for width in widths:
                pdf.new_page(width, 500).close()
            pdf.save(path)
        return path

    def widths(self):
        with PdfDocument(self.output) as pdf:
            return [pdf.get_page_size(i)[0] for i in range(len(pdf))]

    def test_count_reports_pages_without_writing_a_pdf(self):
        for flags, expected in (([], "3\n"), (["--json"], '{"pages": 3}\n')):
            with self.subTest(flags=flags), redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["count", str(self.first), *flags]), 0)
                self.assertEqual(output.getvalue(), expected)
        self.assertFalse(self.output.exists())

    def test_count_sums_multiple_documents(self):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(main(["count", str(self.first), str(self.second), "--json"]), 0)
        self.assertEqual(output.getvalue(), '{"pages": 4}\n')

    def test_count_reports_each_input_in_argument_order(self):
        with redirect_stdout(StringIO()) as output:
            code = main(["count", str(self.second), str(self.first), "--json", "--per-file"])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["pages"], 4)
        self.assertEqual(
            report["files"],
            [
                {"path": str(self.second), "pages": 1},
                {"path": str(self.first), "pages": 3},
            ],
        )

    def test_per_file_counts_require_json_before_opening_inputs(self):
        with patch("pdf_pages.PdfDocument") as pdf, redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as failure:
                main(["count", str(self.first), "--per-file"])
        self.assertEqual(failure.exception.code, 2)
        pdf.assert_not_called()

    def test_count_expectation_reports_observed_total_on_mismatch(self):
        for expected, code in (("3", 0), ("4", 1)):
            with (
                self.subTest(expected=expected),
                redirect_stdout(StringIO()) as out,
                redirect_stderr(StringIO()) as err,
            ):
                self.assertEqual(
                    main(["count", str(self.first), "--expect-pages", expected, "--json"]), code
                )
                self.assertEqual(json.loads(out.getvalue()), {"pages": 3})
                self.assertEqual(bool(err.getvalue()), bool(code))

    def test_count_rejects_an_invalid_pdf(self):
        invalid = self.root / "invalid.pdf"
        invalid.write_text("invalid PDF")
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
            self.assertEqual(main(["count", str(self.first), str(invalid), "--json"]), 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("Could not read PDF", errors.getvalue())

    def test_merge_preserves_input_order(self):
        self.assertEqual(
            main(["merge", str(self.second), str(self.first), "-o", str(self.output)]), 0
        )
        self.assertEqual(self.widths(), [400, 100, 200, 300])

    def test_merge_closes_each_source_before_opening_the_next(self):
        opened = []

        def open_source(path):
            if opened:
                self.assertIsNone(opened[-1].raw)
            document = PdfDocument(path)
            opened.append(document)
            return document

        with patch("pdf_pages.PdfDocument") as pdf:
            pdf.new.side_effect = PdfDocument.new
            pdf.side_effect = open_source
            self.assertEqual(
                main(["merge", str(self.first), str(self.second), "-o", str(self.output)]), 0
            )
        self.assertIsNone(opened[-1].raw)
        self.assertEqual(self.widths(), [100, 200, 300, 400])

    def test_extract_includes_both_endpoints(self):
        self.assertEqual(main(["extract", str(self.first), "2-3", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [200, 300])

    def test_extract_rejects_zero_and_reversed_ranges_without_opening_the_pdf(self):
        for pages in ("0", "3-1", "last-0", "last-000"):
            with self.subTest(pages=pages), redirect_stderr(StringIO()):
                with patch("pdf_pages.PdfDocument") as pdf, self.assertRaises(SystemExit) as error:
                    main(["extract", str(self.first), pages, "-o", str(self.output)])
                self.assertEqual(error.exception.code, 2)
                pdf.new.assert_not_called()

    def test_extract_rejects_underscores_in_page_numbers_before_opening_inputs(self):
        for pages in ("1_2", "1-2_0", "first-1_0"):
            with self.subTest(pages=pages), redirect_stderr(StringIO()):
                with patch("pdf_pages.PdfDocument") as pdf, self.assertRaises(SystemExit) as error:
                    main(["extract", str(self.first), pages, "--dry-run"])
                self.assertEqual(error.exception.code, 2)
                pdf.assert_not_called()

    def test_extract_can_select_through_the_last_page(self):
        self.assertEqual(main(["extract", str(self.first), "2-", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [200, 300])

    def test_open_range_beyond_the_end_creates_no_output(self):
        with redirect_stderr(StringIO()) as errors:
            self.assertEqual(main(["extract", str(self.first), "5-", "-o", str(self.output)]), 1)
        self.assertIn("Page 5", errors.getvalue())
        self.assertFalse(self.output.exists())

    def test_extract_selects_the_last_page_alongside_numbered_pages(self):
        self.assertEqual(main(["extract", str(self.first), "Last,1", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [300, 100])

    def test_extract_selects_first_and_last_by_name(self):
        result = main(["extract", str(self.first), " Last, FIRST ", "-o", str(self.output)])
        self.assertEqual(result, 0)
        self.assertEqual(self.widths(), [300, 100])

    def test_open_start_range_extracts_from_first_page(self):
        self.assertEqual(main(["extract", str(self.first), "-2", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [100, 200])

    def test_extract_accepts_named_range_endpoints(self):
        result = main(["extract", str(self.first), "first-2, 2-LAST", "-o", str(self.output)])
        self.assertEqual(result, 0)
        self.assertEqual(self.widths(), [100, 200, 200, 300])

    def test_extract_accepts_pasted_unicode_ranges_and_persian_separators(self):
        result = main(["extract", str(self.first), "۳،۱–۲,۲—۳,۲−۳", "-o", str(self.output)])
        self.assertEqual(result, 0)
        self.assertEqual(self.widths(), [300, 100, 200, 200, 300, 200, 300])

    def test_extract_accepts_one_page(self):
        self.assertEqual(main(["extract", str(self.first), "2", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [200])

    def test_extract_preserves_order_and_repeated_pages(self):
        self.assertEqual(main(["extract", str(self.first), "3,1-2,1", "-o", str(self.output)]), 0)
        self.assertEqual(self.widths(), [300, 100, 200, 100])

    def test_invalid_page_selection_creates_no_output(self):
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as error:
                main(["extract", str(self.first), "1,,3", "-o", str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.output.exists())

    def test_out_of_range_creates_no_output(self):
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["extract", str(self.first), "2-4", "-o", str(self.output)]), 1)
        self.assertFalse(self.output.exists())

    def test_missing_output_directory_is_detected_before_opening_sources(self):
        destination = self.root / "missing" / "result.pdf"
        with redirect_stderr(StringIO()) as errors, patch("pdf_pages.PdfDocument") as pdf:
            self.assertEqual(main(["merge", str(self.first), "-o", str(destination)]), 1)
        pdf.new.assert_not_called()
        self.assertIn("Output directory does not exist", errors.getvalue())

    def test_extract_supports_all_odd_and_even_selectors(self):
        for selection, expected in (
            ("all", [100, 200, 300]),
            ("odd,even", [100, 300, 200]),
            ("even,last", [200, 300]),
        ):
            with self.subTest(selection=selection):
                self.assertEqual(
                    main(["extract", str(self.first), selection, "-o", str(self.output)]), 0
                )
                self.assertEqual(self.widths(), expected)
                self.output.unlink()

    def test_reverse_preserves_repetitions_in_the_selected_pages(self):
        self.assertEqual(
            main(["extract", str(self.first), "1,3,1,2", "--reverse", "-o", str(self.output)]), 0
        )
        self.assertEqual(self.widths(), [200, 100, 300, 100])

    def test_output_page_expectation_is_checked_before_saving(self):
        for command in (
            ["merge", str(self.first), str(self.second)],
            ["extract", str(self.first), "1,2"],
        ):
            with self.subTest(command=command), redirect_stderr(StringIO()) as errors:
                self.assertEqual(main([*command, "--expect-pages", "9", "-o", str(self.output)]), 1)
                self.assertIn("Expected 9 output pages", errors.getvalue())
                self.assertFalse(self.output.exists())
        self.assertEqual(
            main(
                ["extract", str(self.first), "1,2", "--expect-pages", "2", "-o", str(self.output)]
            ),
            0,
        )
        self.assertEqual(self.widths(), [100, 200])

    def test_dry_run_counts_pages_without_creating_or_touching_an_output(self):
        self.output.write_bytes(b"existing")
        with redirect_stdout(StringIO()) as out, patch("pdf_pages.PdfDocument") as pdf:
            pdf.side_effect = PdfDocument
            self.assertEqual(
                main(
                    [
                        "merge",
                        str(self.first),
                        str(self.second),
                        "--dry-run",
                        "-o",
                        str(self.output),
                    ]
                ),
                0,
            )
            pdf.new.assert_not_called()
        self.assertEqual(json.loads(out.getvalue()), {"pages": 4})
        self.assertEqual(self.output.read_bytes(), b"existing")
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["extract", str(self.first), "1,odd", "--dry-run"]), 0)
        self.assertEqual(json.loads(out.getvalue()), {"pages": 3})

    def test_dry_run_can_preview_the_exact_page_order(self):
        self.output.write_bytes(b"existing")
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(
                main(
                    [
                        "extract",
                        str(self.first),
                        "first,odd,last,2",
                        "--reverse",
                        "--dry-run",
                        "--show-pages",
                        "-o",
                        str(self.output),
                    ]
                ),
                0,
            )
        self.assertEqual(
            json.loads(out.getvalue()),
            {
                "pages": 5,
                "page_numbers": [2, 3, 3, 1, 1],
            },
        )
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.output.unlink()
        self.assertEqual(
            main(
                [
                    "extract",
                    str(self.first),
                    "first,odd,last,2",
                    "--reverse",
                    "-o",
                    str(self.output),
                ]
            ),
            0,
        )
        self.assertEqual(self.widths(), [200, 300, 300, 100, 100])

    def test_preview_requires_dry_run_and_rejects_invalid_selections(self):
        with redirect_stderr(StringIO()) as err, patch("pdf_pages.PdfDocument") as pdf:
            with self.assertRaises(SystemExit) as error:
                main(["extract", str(self.first), "1", "--show-pages", "-o", str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertIn("--show-pages requires --dry-run", err.getvalue())
        pdf.assert_not_called()
        for selection, flags in (("4", []), ("1", ["--expect-pages", "2"])):
            with (
                self.subTest(selection=selection),
                redirect_stdout(StringIO()) as out,
                redirect_stderr(StringIO()),
            ):
                self.assertEqual(
                    main(
                        [
                            "extract",
                            str(self.first),
                            selection,
                            "--dry-run",
                            "--show-pages",
                            *flags,
                        ]
                    ),
                    1,
                )
            self.assertEqual(out.getvalue(), "")
        self.assertFalse(self.output.exists())

    def test_empty_selection_fails_without_creating_a_pdf(self):
        for flags in (["-o", str(self.output)], ["--dry-run"]):
            with (
                self.subTest(flags=flags),
                redirect_stderr(StringIO()) as err,
                redirect_stdout(StringIO()) as out,
            ):
                self.assertEqual(main(["extract", str(self.second), "even", *flags]), 1)
                self.assertIn("selection contains no pages", err.getvalue())
                self.assertEqual(out.getvalue(), "")
        self.assertFalse(self.output.exists())

    def test_failed_output_verification_prevents_publication(self):
        def open_pdf(path):
            if Path(path) in (self.first, self.second):
                return PdfDocument(path)
            raise ValueError("could not reopen output")

        with (
            redirect_stderr(StringIO()) as err,
            patch("pdf_pages.PdfDocument", side_effect=open_pdf) as pdf,
        ):
            pdf.new.side_effect = PdfDocument.new
            self.assertEqual(main(["merge", str(self.first), "-o", str(self.output)]), 1)
        self.assertIn("could not reopen output", err.getvalue())
        self.assertFalse(self.output.exists())
        self.assertEqual({path.name for path in self.root.iterdir()}, {"first.pdf", "second.pdf"})

    def test_extract_accepts_fullwidth_and_ideographic_punctuation(self):
        self.assertEqual(
            main(["extract", str(self.first), "３，１－２、２", "-o", str(self.output)]), 0
        )
        self.assertEqual(self.widths(), [300, 100, 200, 200])

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b"existing")
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["merge", str(self.first), "-o", str(self.output)]), 1)
        self.assertEqual(self.output.read_bytes(), b"existing")

    def test_dangling_output_symlink_is_preserved(self):
        absent = self.root / "absent.pdf"
        self.output.symlink_to(absent)
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["merge", str(self.first), "-o", str(self.output)]), 1)
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(absent.exists())

    def test_failed_sync_leaves_no_partial_output(self):
        with (
            redirect_stderr(StringIO()) as error,
            patch("pdf_pages.os.fsync", side_effect=OSError("sync failed")),
        ):
            self.assertEqual(main(["merge", str(self.first), "-o", str(self.output)]), 1)
        self.assertIn("sync failed", error.getvalue())
        self.assertEqual({path.name for path in self.root.iterdir()}, {"first.pdf", "second.pdf"})

    def test_output_created_during_save_is_preserved(self):
        hardlink = Path.hardlink_to

        def claim_destination(destination, temporary):
            destination.write_bytes(b"other writer")
            return hardlink(destination, temporary)

        with redirect_stderr(StringIO()), patch.object(Path, "hardlink_to", claim_destination):
            self.assertEqual(main(["merge", str(self.first), "-o", str(self.output)]), 1)
        self.assertEqual(self.output.read_bytes(), b"other writer")
        self.assertEqual(
            {path.name for path in self.root.iterdir()}, {"first.pdf", "second.pdf", "result.pdf"}
        )

    def test_invalid_later_input_keeps_sources_and_creates_no_output(self):
        invalid = self.root / "invalid.pdf"
        invalid.write_bytes(b"not a PDF")
        first_before = self.first.read_bytes()
        error = StringIO()

        with redirect_stderr(error):
            result = main(["merge", str(self.first), str(invalid), "-o", str(self.output)])

        self.assertEqual(result, 1)
        self.assertIn("Could not write PDF", error.getvalue())
        self.assertIn(f"Could not read input {invalid}", error.getvalue())
        self.assertFalse(self.output.exists())
        self.assertEqual(self.first.read_bytes(), first_before)
        self.assertEqual(invalid.read_bytes(), b"not a PDF")
        self.assertEqual(
            {path.name for path in self.root.iterdir()},
            {"first.pdf", "second.pdf", "invalid.pdf"},
        )

    def test_merge_preview_can_include_ordered_input_counts(self):
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(
                main(["merge", str(self.second), str(self.first), "--dry-run", "--per-file"]), 0
            )
        self.assertEqual(
            json.loads(out.getvalue()),
            {
                "pages": 4,
                "files": [
                    {"path": str(self.second), "pages": 1},
                    {"path": str(self.first), "pages": 3},
                ],
            },
        )
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main(["merge", str(self.first), "--per-file", "-o", str(self.output)])
        self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.output.exists())

    def test_quiet_count_uses_exit_status_for_validation(self):
        for expected, status in (("3", 0), ("4", 1)):
            with (
                self.subTest(expected=expected),
                redirect_stdout(StringIO()) as out,
                redirect_stderr(StringIO()),
            ):
                self.assertEqual(
                    main(["count", str(self.first), "--quiet", "--expect-pages", expected]), status
                )
            self.assertEqual(out.getvalue(), "")

    def test_last_can_be_the_start_of_a_range(self):
        self.assertEqual(
            main(["extract", str(self.first), "last-last,last-", "-o", str(self.output)]), 0
        )
        self.assertEqual(self.widths(), [300, 300])
        self.output.unlink()
        with redirect_stderr(StringIO()) as err:
            self.assertEqual(
                main(["extract", str(self.first), "last-first", "-o", str(self.output)]), 1
            )
        self.assertIn("reversed", err.getvalue())
        self.assertFalse(self.output.exists())

    def test_extract_can_read_a_page_selection_from_a_file(self):
        selections = self.root / "pages.txt"
        selections.write_text("۳،۱–۲", encoding="utf-8")
        self.assertEqual(
            main(
                [
                    "extract",
                    str(self.first),
                    "--pages-file",
                    str(selections),
                    "-o",
                    str(self.output),
                ]
            ),
            0,
        )
        self.assertEqual(self.widths(), [300, 100, 200])
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main(["extract", str(self.first), "1", "--pages-file", str(selections), "--dry-run"])
        self.assertEqual(error.exception.code, 2)
        selections.write_bytes(b"\xff")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            main(["extract", str(self.first), "--pages-file", str(selections), "--dry-run"])
        self.assertEqual(error.exception.code, 2)
