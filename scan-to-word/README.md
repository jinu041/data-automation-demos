# Scanned PDF to editable Word

![Scanned PDF next to the rebuilt Word file](screenshots/cover.png)

Turns a scanned, image-only PDF into a Word file you can actually edit (real headings, a real table, a numbered list and page-number fields, not a page of floating text boxes), then checks the Word text against the source word for word.

## What it does

- Reads the scan with OCR. Here that is Windows' built-in OCR, which runs on the PC, so the file is not uploaded anywhere
- Rebuilds the page in Word with styles (Title, Subtitle, Heading 1 and 2, Normal), a table with a repeating header row and right-aligned prices, a `1)` list with hanging indents, and a footer with PAGE / NUMPAGES fields
- Compares the Word text with the source in reading order and stops at the first difference

## Sample (made-up data)

`sample/scanned-original.pdf` is a one-page 1998 price list for a made-up hardware store, turned into a slightly tilted, noisy 200 dpi grayscale scan. `sample/ocr-raw.txt` is what the OCR returned. `sample/harbor-lane-price-list.docx` (and `.pdf`) is the rebuilt file.

The raw OCR missed or misread 15 of the 191 words:

- It read the table column by column, so the descriptions came back in loose pieces
- It dropped three sizes outright (`3/8" x 2"`, `3/8"` and one `1/4"`) and split the other `1-1/4"` into `1—` and `1/4"`
- `90°` became `900`, `hex` became `he*`, `Page 1 of 1` became `Page I of I`, and a hyphen became an em dash

```
Raw OCR: 15 of 191 source words missing or misread: - 1 1 1-1/4", 1-1/4", 1/2", 2", 3/4", 3/8" 3/8", 90° CO. hex receipt. x
Word file: all 191 words match the source, in order
```

Because the sample is made up, its real text is known (`sample/source-text.txt`), so the Word file can be checked against it exactly. On a real scan the same check is done by reading the OCR text against the page image, line by line.

## Run it

```
uv run --with pymupdf --with pillow --with numpy python make_scan.py sample
powershell -NoProfile -ExecutionPolicy Bypass -File ocr.ps1 sample\scan.png sample\ocr-raw.txt
pwsh -NoProfile -File build_docx.ps1 sample
uv run --with pymupdf python check.py sample
```

`make_scan.py` draws the made-up page and turns it into the scan. `ocr.ps1` runs Windows OCR (Windows 10 or 11, in Windows PowerShell 5.1). `build_docx.ps1` rebuilds the page through Word automation, so it needs Microsoft Word. `check.py` prints the two lines above and exits with 1 if the Word text differs.

## Notes

- The source is typed in a typewriter-style face, so the rebuild uses Courier New. Line breaks are not copied from the scan: paragraphs reflow, so the text can be edited without fixing broken lines.
- Built and tested with Claude, an AI agent on my PC. I review the results and handle all messages.
