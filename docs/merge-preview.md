# Check a merge before writing

Use the current source on main to preview a merge in the same explicit order used for the final command.

```sh
samery-pdf merge cover.pdf chapter.pdf appendix.pdf --dry-run
samery-pdf merge cover.pdf chapter.pdf appendix.pdf -o book.pdf --expect-pages 6
```

The example expects six pages across the three inputs. Replace 6 with the intended total. A mismatch exits with status 1 before the output is published. Choose an existing output directory and an unused filename.
