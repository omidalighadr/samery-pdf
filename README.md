# Samery PDF

[![PDF CLI tests](https://github.com/omidalighadr/samery-pdf/actions/workflows/tests.yml/badge.svg)](https://github.com/omidalighadr/samery-pdf/actions/workflows/tests.yml)

Local PDF page operations with predictable selection order, count validation, and safe output publication.

## Install

Requires Python 3.10+. Install the released version with Git:

```sh
python -m pip install 'git+https://github.com/omidalighadr/samery-pdf.git@v0.1.0'
```

For the current commands and options documented below, install from a checkout of `main` with `python -m pip install .`.

## Quick start

```sh
samery-pdf merge first.pdf second.pdf -o combined.pdf
samery-pdf extract combined.pdf 2-4 -o excerpt.pdf
samery-pdf extract combined.pdf 4,1-2 -o reordered.pdf
samery-pdf count combined.pdf --json
```

Merge follows the input order. Extract uses one-based page numbers and retains repeated selections.

## Page selections

| Selector | Result |
| --- | --- |
| `3` | Page 3 |
| `2-4` | Pages 2 through 4, inclusive |
| `3-`, `3-last` | Page 3 through the final page |
| `-3`, `first-3` | The first three pages |
| `first,last` | First and final page |
| `last-last`, `last-` | The final page |
| `all`, `odd`, `even` | Every page or one-based parity |
| `4,1-2,1` | Pages 4, 1, 2, 1 |

Selections accept Unicode dashes, Persian digits, and commas such as `۳،۱–۲`. Quote filenames containing spaces. For a selection that begins with a dash and includes other pages, place flags before `--`:

```sh
samery-pdf extract report.pdf --dry-run --show-pages -- -2,4
```

For reusable selections, save a comma-separated UTF-8 string into `pages.txt`:

```sh
samery-pdf extract report.pdf --pages-file pages.txt --dry-run --show-pages
```

## Preview and verify

Count pages without creating a PDF:

```sh
samery-pdf count cover.pdf report.pdf --json --per-file
samery-pdf count report.pdf --expect-pages 10 --quiet
```

Preview an output before publishing it:

```sh
samery-pdf merge cover.pdf report.pdf --dry-run --per-file
samery-pdf extract report.pdf 3,1-2,1 --reverse --dry-run --show-pages
```

The extraction preview returns `{"pages": 4, "page_numbers": [1, 2, 1, 3]}` for a document of at least three pages. The merge preview includes ordered source counts when `--per-file` is set.

Require the expected number of output pages before saving:

```sh
samery-pdf extract scan.pdf odd,even --dry-run --show-pages --expect-pages 4
samery-pdf extract scan.pdf odd,even --expect-pages 4 -o reordered.pdf
```

The output count includes repeated pages. Check the preview and open the result to confirm visual order.

## Output safety and errors

Samery imports pages, writes a temporary PDF beside the destination, reopens it to verify the page count, and publishes it using a hard link. Existing files are preserved, including a destination created concurrently. Use an existing output directory on a filesystem that supports hard links.

Page content is the scope of this tool. Check signatures, bookmarks and attachments in the original document.

| Exit code | Meaning |
| --- | --- |
| 0 | Operation succeeded |
| 1 | File or page operation failed, or count did not match |
| 2 | Invalid arguments or selection |

A selection outside the document, an empty result, a reversed range or an invalid page number fails without publishing a new PDF. Prefix filenames beginning with a dash with `./`.

## Practical workflows

- [Restore a reversed scan](docs/scan-order.md)
- [Separate odd and even pages](docs/odd-even.md)
- [Move a misplaced cover to the front](docs/move-cover.md)
- [Check a merge before writing](docs/merge-preview.md)
- [Create a page-count inventory](docs/inventory.md)

## Development

```sh
python -m pip install . ruff==0.12.0
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
```

Tests use generated PDFs to check page order, preview output, count constraints, write failures and preservation of existing files. CI runs on Linux and macOS.

Uses pypdfium2. Project idea inspired by [xeptore/qpdf](https://github.com/xeptore/qpdf).
