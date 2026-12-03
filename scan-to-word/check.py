"""Checks the rebuilt Word file against the source text, word for word and in reading order,
and counts what the raw OCR got wrong.
Run: uv run --with pymupdf python check.py sample"""
import sys
from collections import Counter
from pathlib import Path

import fitz

d = Path(sys.argv[1] if len(sys.argv) > 1 else 'sample')
src = (d / 'source-text.txt').read_text(encoding='utf-8').split()
ocr = (d / 'ocr-raw.txt').read_text(encoding='utf-8').split()
word = ' '.join(p.get_text(sort=True) for p in fitz.open(d / 'harbor-lane-price-list.pdf')).split()

missed = Counter(src) - Counter(ocr)
print(f'Raw OCR: {sum(missed.values())} of {len(src)} source words missing or misread: '
      + ' '.join(sorted(missed.elements())))
if word == src:
    print(f'Word file: all {len(src)} words match the source, in order')
    sys.exit(0)
i = next((i for i, (a, b) in enumerate(zip(src, word)) if a != b), min(len(src), len(word)))
print(f'Word file differs at word {i + 1}: source {src[i:i + 5]} / Word {word[i:i + 5]}')
sys.exit(1)
