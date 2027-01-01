"""Merge PDFs or extract a range of pages."""

import argparse
import json
import os
import sys
from contextlib import nullcontext
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TypeAlias

from pypdfium2 import PdfDocument, PdfiumError

PageSelector: TypeAlias = str | tuple[int | None, int | None]


def _page_number(value: str) -> int:
    # int() also accepts underscore-separated literals, which are ambiguous in a page selection.
    if not value.removeprefix("+").isdecimal():
        raise ValueError("Invalid page number")
    return int(value)


def page_range(value: str) -> PageSelector:
    label = value.strip().casefold().translate(str.maketrans("–—−－", "----"))
    if label in ("all", "odd", "even"):
        return label
    if label == "last":
        return None, None
    try:
        first, separator, last = (part.strip() for part in label.partition("-"))
        if first == "last":
            start = None
        else:
            start = (
                1 if first == "first" or (not first and separator and last) else _page_number(first)
            )
        end = start
        if separator:
            if last in ("", "last"):
                end = None
            elif last == "first":
                end = 1
            else:
                end = _page_number(last)
        if (end is None or end >= 1) and (
            start is None or (start >= 1 and (end is None or start <= end))
        ):
            return start, end
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Use a one-based page number, a range, first, or last.")


def page_selection(value: str) -> list[PageSelector]:
    return [page_range(part) for part in value.translate(str.maketrans("،，、", ",,,")).split(",")]


def selected_pages(
    selection: list[PageSelector], page_count: int, *, reverse: bool = False
) -> list[int]:
    """Resolve selectors to zero-based indices, retaining explicit repetitions."""
    pages = []
    for item in selection:
        if isinstance(item, str):
            if item == "all":
                pages.extend(range(page_count))
            else:
                pages.extend(range(0 if item == "odd" else 1, page_count, 2))
            continue
        start, end = item
        if start is None:
            if page_count == 0:
                raise ValueError("This PDF has no last page.")
            start = page_count
        if end is None:
            end = page_count
        if start > page_count or end > page_count:
            outside = start if start > page_count else end
            raise ValueError(f"Page {outside} is outside this {page_count}-page PDF.")
        if start > end:
            raise ValueError(f"Page range {start}-{end} is reversed.")
        pages.extend(range(start - 1, end))
    if reverse:
        pages.reverse()
    return pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    merge = commands.add_parser("merge", help="Combine PDFs in the order given")
    merge.add_argument("inputs", nargs="+", type=Path)
    merge.add_argument(
        "--per-file", action="store_true", help="Include each input page count in a dry-run report"
    )
    extract = commands.add_parser("extract", help="Extract pages and inclusive ranges")
    extract.add_argument("input", type=Path)
    extract.add_argument(
        "pages",
        nargs="?",
        metavar="PAGES",
        type=page_selection,
        help="one-based pages, ranges, all, odd or even, separated by commas",
    )
    extract.add_argument(
        "--pages-file", type=Path, help="Read a comma-separated UTF-8 page selection from a file"
    )
    extract.add_argument("--reverse", action="store_true", help="Reverse the selected page order")
    extract.add_argument(
        "--show-pages",
        action="store_true",
        help="Include one-based source page numbers in the dry-run report",
    )
    count = commands.add_parser("count", help="Print the number of pages in a PDF")
    count.add_argument(
        "inputs", nargs="+", type=Path, help="sum the page counts of one or more PDFs"
    )
    display = count.add_mutually_exclusive_group()
    display.add_argument("--json", action="store_true", help="Print a JSON page count")
    display.add_argument("--quiet", action="store_true", help="Check the count without printing it")
    count.add_argument("--per-file", action="store_true", help="Include each input count in JSON")
    count.add_argument(
        "--expect-pages", type=int, metavar="N", help="Exit 1 if the total differs from N"
    )
    for command in (merge, extract):
        command.add_argument("-o", "--output", type=Path)
        command.add_argument(
            "--dry-run",
            action="store_true",
            help="Print the output page count as JSON without creating a PDF",
        )
        command.add_argument(
            "--expect-pages", type=int, metavar="N", help="Require N output pages before saving"
        )
    args = parser.parse_args(argv)

    if args.command == "count":
        if args.per_file and not args.json:
            count.error("--per-file requires --json")
        if args.expect_pages is not None and args.expect_pages < 0:
            count.error("--expect-pages must be zero or greater")
        counts = []
        for path in args.inputs:
            try:
                with PdfDocument(path) as source:
                    counts.append({"path": str(path), "pages": len(source)})
            except (OSError, PdfiumError, ValueError) as error:
                print(f"Could not read PDF {path}: {error}", file=sys.stderr)
                return 1
        page_count = sum(entry["pages"] for entry in counts)
        report = {"pages": page_count}
        if args.per_file:
            report["files"] = counts
        if not args.quiet:
            print(json.dumps(report) if args.json else page_count)
        if args.expect_pages is not None and page_count != args.expect_pages:
            print(f"Expected {args.expect_pages} pages. Found {page_count}.", file=sys.stderr)
            return 1
        return 0

    if args.command == "extract":
        if (args.pages is None) == (args.pages_file is None):
            extract.error("provide a page selection or --pages-file")
        if args.pages_file is not None:
            try:
                if not args.pages_file.is_file():
                    raise OSError("Expected a regular file")
                args.pages = page_selection(args.pages_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, argparse.ArgumentTypeError):
                extract.error("could not read a valid UTF-8 page selection from --pages-file")
    if args.command == "merge" and args.per_file and not args.dry_run:
        merge.error("--per-file requires --dry-run")
    if args.command == "extract" and args.show_pages and not args.dry_run:
        extract.error("--show-pages requires --dry-run")
    if args.output is None and not args.dry_run:
        parser.error("--output is required unless --dry-run is selected")
    if args.expect_pages is not None and args.expect_pages < 1:
        parser.error("--expect-pages must be positive for output PDFs")
    inputs = args.inputs if args.command == "merge" else [args.input]
    temporary = None
    planned = 0
    input_counts = []
    try:
        if not args.dry_run:
            if args.output.exists() or args.output.is_symlink():
                raise FileExistsError(f"Output already exists: {args.output}")
            if not args.output.parent.is_dir():
                raise FileNotFoundError(f"Output directory does not exist: {args.output.parent}")
        with nullcontext(None) if args.dry_run else PdfDocument.new() as result:
            for path in inputs:
                try:
                    source_document = PdfDocument(path)
                except (OSError, PdfiumError, ValueError) as error:
                    raise ValueError(f"Could not read input {path}: {error}") from error
                with source_document as source:
                    pages = None
                    if args.command == "extract":
                        pages = selected_pages(args.pages, len(source), reverse=args.reverse)
                    count_for_input = len(source) if pages is None else len(pages)
                    planned += count_for_input
                    if args.command == "merge" and args.per_file:
                        input_counts.append({"path": str(path), "pages": count_for_input})
                    if result is not None:
                        result.import_pages(source, pages=pages)
            if planned == 0:
                raise ValueError("The selection contains no pages.")
            if args.expect_pages is not None and planned != args.expect_pages:
                raise ValueError(f"Expected {args.expect_pages} output pages. Found {planned}.")
            if args.dry_run:
                report = {"pages": planned}
                if args.command == "merge" and args.per_file:
                    report["files"] = input_counts
                if args.command == "extract" and args.show_pages:
                    report["page_numbers"] = [page + 1 for page in pages]
                print(json.dumps(report))
                return 0
            with NamedTemporaryFile(dir=args.output.parent, suffix=".pdf", delete=False) as file:
                temporary = Path(file.name)
                result.save(file)
                file.flush()
                os.fsync(file.fileno())
        with PdfDocument(temporary) as saved:
            if len(saved) != planned:
                raise ValueError(f"Saved PDF has {len(saved)} pages; expected {planned}.")
        # Link only after writing completes. An existing destination is never replaced.
        args.output.hardlink_to(temporary)
    except (OSError, PdfiumError, ValueError) as error:
        print(f"Could not write PDF: {error}", file=sys.stderr)
        return 1
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
