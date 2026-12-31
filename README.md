# Samery PDF

A local command-line tool for merging PDFs and extracting selected pages.

Install the released version with Git and Python 3.10 or newer.

```sh
python -m pip install 'git+https://github.com/omidalighadr/samery-pdf.git@v0.1.0'
```

From a local checkout, run `python -m pip install .`.

## Count pages

The current source on `main` can read a document's page count without making
an output PDF. Use plain output in a shell or the JSON form in a program:

```sh
samery-pdf count report.pdf
samery-pdf count report.pdf --json
```

For a five-page file, the second command prints `{"pages": 5}`.

Pass several inputs to count the pages before merging them. JSON uses the
same `pages` field for the total. An unreadable input makes the command fail.

```sh
samery-pdf count first.pdf second.pdf --json
```

Use `--json --per-file` on `main` to add an ordered `files` array with each
input path and page count. The top-level `pages` value still gives the total.

## Example

Given `first.pdf` with three pages and `second.pdf` with two, `combined.pdf` contains five pages and `excerpt.pdf` contains three.

```sh
samery-pdf merge first.pdf second.pdf -o combined.pdf
samery-pdf extract combined.pdf 2-4 -o excerpt.pdf
samery-pdf extract combined.pdf 3 -o page-three.pdf
samery-pdf extract combined.pdf 4,1-2 -o reordered.pdf
```

Merge follows the input order. Page numbers start at 1 and ranges include both ends. Comma-separated selections keep the order and any repeated pages. Choose an output path that does not exist on a filesystem that supports hard links. The tool imports pages and is intended for page content. Document-level features such as bookmarks and digital signatures are outside its scope.

On `main`, an open-ended range selects through the final page. This selects
page 1 and every page from page 3 onward:

```sh
samery-pdf extract combined.pdf 1,3- -o without-page-two.pdf
```

Use `last` to select the final page even when the document length is unknown.
It can be combined with numbered selections, such as `1,last`.

## Quote paths and separate selections

Quote input and output filenames that contain spaces. Pass a comma-separated
selection as a single argument. For example, extract page 2 and pages 5–7:

```sh
samery-pdf extract "Monthly Report.pdf" 2,5-7 -o "Report Excerpt.pdf"
```

Selections copied from a document may use Unicode dashes or Persian digits
and commas. For example, `۳،۱–۲` selects page 3 and then pages 1–2.
Use commas between selections and a dash for ranges. Underscores inside
page numbers are invalid: write `1,2` for pages 1 and 2, or `12` for page 12.
An input such as `1_2` exits with status 2 before opening the PDF.

### Extract just the first and last pages

Use `first,last` on `main` to extract a cover page and the final page.
On a one-page input the result contains two copies of that page.

```sh
samery-pdf extract report.pdf first,last -o cover-and-end.pdf
```

### Use named endpoints in a range

```bash
samery-pdf extract report.pdf first-3,8-last -o excerpt.pdf
```

This copies the first three pages, followed by page eight through the end.
The input must have at least eight pages. Earlier selections are preserved in
the order you give them.

## Preview and verify selections before saving

On `main`, preview the exact number of output pages without creating a file:

```sh
samery-pdf extract report.pdf odd,last --dry-run
samery-pdf merge cover.pdf report.pdf --dry-run
```

To check the source page numbers as well as their count, add
`--show-pages` to an extraction dry run:

```sh
samery-pdf extract report.pdf 3,1-2,1 --reverse --dry-run --show-pages
```

For a document with at least three pages, the report is
`{"pages": 4, "page_numbers": [1, 2, 1, 3]}`. The one-based numbers
follow the final output order, including repetitions. Without
`--show-pages`, a dry run continues to report only the page count.

Selectors `all`, `odd` and `even` can be combined with numbered ranges.
Each selection is evaluated independently, so repeated pages are retained.
Reverse the resulting order with `--reverse`:

```sh
samery-pdf extract report.pdf first,last --reverse -o ends.pdf --expect-pages 2
```

The expected page count is checked before any destination file is published.
An empty selection, such as `even` for a one-page PDF, fails with exit 1.

## Check output placement

Create the destination directory first and choose an unused filename.
For example, write to an existing local directory if a shared drive rejects
hard links. The temporary file is created beside the output, and a successful
write is linked to its final name without replacing a file that appears
there in the meantime.

## Handle failed commands

Exit 0 means the command completed. Exit 1 means a file operation or page
import failed. Read the message on standard error. Exit 2 means the CLI
could not parse the command or selection. Combinations like `3-1` and
`1,,3` are invalid. An otherwise valid page number outside the input
document fails during extraction and leaves no new output.

## Verify the output before handing it off

Use the page count to check a merge or selection, then open the result and
confirm the page order visually. For a merge the counts add up. In a
selection, count each repeated page again. Open the source PDF itself when
you need to check document-level signatures, bookmarks, or attachments.

### Check the total after a merge

Compare the original total with the number of pages in the combined file.

```sh
expected=$(samery-pdf count part-1.pdf part-2.pdf) || exit 1
actual=$(samery-pdf count combined.pdf) || exit 1
test "$expected" -eq "$actual"
```

### Check a filename that starts with a dash

Prefix the input with `./` so it is read as a filename by the command-line parser.

```bash
samery-pdf count ./-draft.pdf --json
samery-pdf merge ./-draft.pdf appendix.pdf -o combined.pdf
```

### Check a fixed page count before handing off a PDF

```sh
samery-pdf extract report.pdf -3 -o opening.pdf
samery-pdf count opening.pdf --expect-pages 3
```

The first command copies the opening three pages. The count command prints
the observed total and exits with status 1 if it differs from three.

## Merge with an explicit file order

Pass source files in the exact order you want in the finished PDF. For
numbered chapters, use leading zeros if you rely on shell wildcard order,
or list the filenames explicitly. Keep output files outside input globs.

```sh
samery-pdf merge cover.pdf 01-introduction.pdf 02-chapter.pdf -o book.pdf
```

See the [Linux and macOS test runs](https://github.com/omidalighadr/samery-pdf/actions/workflows/tests.yml). Run the tests locally with `python -m unittest discover -s tests -v`.

Project idea inspired by [xeptore/qpdf](https://github.com/xeptore/qpdf). This CLI uses pypdfium2.

## Practical workflows

- [Restore a reversed scan](docs/scan-order.md)
- [Separate odd and even pages](docs/odd-even.md)
- [Move a misplaced cover to the front](docs/move-cover.md)
- [Check a merge before writing](docs/merge-preview.md)
- [Create a page-count inventory](docs/inventory.md)

### Preview a merge with individual source counts

`samery-pdf merge cover.pdf report.pdf --dry-run --per-file` reports
the total and each source page count in merge order. This can help
identify the document responsible for an unexpected total.

### Verify a page count silently

Use `samery-pdf count report.pdf --expect-pages 10 --quiet` in a script
that needs an exit status only. A mismatch still reports an error on
standard error.

`last-last` and `last-` both select the last page. Named endpoints
are resolved using the input document length, so a resolved backwards
range fails without saving an output.

### Store a reusable page selection in a file

Save a UTF-8 string such as `first,3-5,last` into `pages.txt`, then use
`samery-pdf extract report.pdf --pages-file pages.txt --dry-run --show-pages`.
The same selection can be reused with other documents.

### Pass a selection starting with a dash

For a selection like `-2,4`, put the options first and use the argument
separator so the selection is read as data:

```sh
samery-pdf extract report.pdf --dry-run --show-pages -- -2,4
```

This previews pages 1, 2 and 4 in that order. The input must have at least
four pages.

### Check whether a scan was reordered correctly

For a four-page scan whose even-numbered pages should follow the odd pages,
preview the selection before creating a document:

```sh
samery-pdf extract scan.pdf odd,even --dry-run --show-pages --expect-pages 4
samery-pdf extract scan.pdf odd,even --expect-pages 4 -o reordered.pdf
```

The preview lists `[1, 3, 2, 4]`. Compare that list with your intended
page order before running the second command.
