# Move a misplaced cover to the front

For a five-page scan whose cover is last, select the last page followed by the first four. Use the current source on main.

```sh
samery-pdf extract scan.pdf last,1-4 --dry-run --expect-pages 5
samery-pdf extract scan.pdf last,1-4 -o corrected.pdf --expect-pages 5
```

Replace 4 and 5 with the actual body length and total. Both range endpoints are included. Selecting last,all would duplicate the cover because each selection contributes its pages independently.
