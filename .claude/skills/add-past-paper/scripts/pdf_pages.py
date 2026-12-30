# /// script
# dependencies = ["pymupdf"]
# ///
"""Turn a PDF's pages into pictures to read, two pages on each, and a text file.

    uv run pdf_pages.py <file.pdf> <output folder>
    uv run pdf_pages.py <file.pdf> <output folder> --zoom 11 30 190 560 540

The text loses powers, fractions and signs: transcribe from the pictures. --zoom shows
one area of a page (page, left, top, right, bottom, in points) for small print, or to
find the right area for a picture in a task.
"""

import argparse
from pathlib import Path

import pymupdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pdf", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--zoom", type=int, nargs=5)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    document, name = pymupdf.open(options.pdf), options.pdf.stem

    if options.zoom:
        page, *area = options.zoom
        target = options.output / f"{name}-zoom-{page}.png"
        document[page - 1].get_pixmap(dpi=190, clip=pymupdf.Rect(area)).save(target)
        print(target)
        return

    text = ""
    for page in document:
        text += f"\n=== page {page.number + 1}\n{page.get_text(sort=True)}"
    (options.output / f"{name}.txt").write_text(text)
    for first in range(0, len(document), 2):
        sheet = pymupdf.open()
        both = sheet.new_page(width=1190, height=842)
        for side in range(min(2, len(document) - first)):
            left = side * 595
            both.show_pdf_page(
                pymupdf.Rect(left, 0, left + 595, 842), document, first + side
            )
        target = options.output / f"{name}-{first + 1:02}.png"
        both.get_pixmap(dpi=95).save(target)
        print(target)


if __name__ == "__main__":
    main()
