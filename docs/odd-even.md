# Separate odd and even pages

Use the current source on main to create two PDFs for separate printing passes. Page positions are counted from one in the input PDF.

```sh
samery-pdf extract report.pdf odd -o odd-pages.pdf
samery-pdf extract report.pdf even -o even-pages.pdf
samery-pdf count odd-pages.pdf even-pages.pdf
```

Their combined page count should equal the source count. A one-page input has an empty even selection, which exits with status 1. Printer duplex order varies, so check the printer's feed direction with a small sample first.
