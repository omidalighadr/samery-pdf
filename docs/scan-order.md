# Restore a reversed scan

A scanner may produce pages in reverse order. Preview the page count, then reverse all pages in a separate output file. Use the current source on main and an unused output filename.

```sh
samery-pdf extract scan.pdf all --reverse --dry-run
samery-pdf extract scan.pdf all --reverse -o reading-order.pdf
samery-pdf count reading-order.pdf
```

Open the output and check the first and final pages. The reverse option applies to the complete selection, including repeated pages.
