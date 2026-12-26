# Create a page-count inventory

The current source on main can report each input in order and the combined total as JSON.

```sh
samery-pdf count cover.pdf chapter.pdf appendix.pdf --json --per-file
```

A successful report contains a top-level pages total and a files array with path and pages fields. Repeated inputs are counted repeatedly, matching merge behavior. An unreadable input exits with status 1. Check the exit status before accepting an inventory in another program.
