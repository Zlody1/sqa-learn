"""Find a subject's past papers on the SQA site, and download the ones for a year.

python find_papers.py Mathematics N5
python find_papers.py Mathematics N5 --year 2026 --to ~/sqa-tasks/papers/n5-mathematics-2026
"""

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

FINDER = "https://www.sqa.org.uk/pastpapers/findpastpaper.htm"
PAUSE = 2  # seconds between requests, to go easy on the site


def fetch(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(PAUSE * 2)
    raise AssertionError


def find(subject: str, level: str) -> list[dict]:
    query = urllib.parse.urlencode({"subject": subject, "level": level})
    page = fetch(f"{FINDER}?{query}").decode()
    found = []
    # The page holds two lists: papers, and marking instructions.
    for start in re.finditer(r"var (?:papersAr|misAr) = (?=\[)", page):
        found += json.JSONDecoder().raw_decode(page, start.end())[0]
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("subject", help="as the site spells it, such as Mathematics")
    parser.add_argument("level", help="N5, NH (Higher) or NAH (Advanced Higher)")
    parser.add_argument("--year", type=int)
    parser.add_argument("--to", type=Path, help="download to this folder")
    options = parser.parse_args()
    if options.to and not options.year:
        parser.error("--to needs --year")

    files = [
        file
        for file in find(options.subject, options.level)
        if options.year in (None, file["year"])
    ]
    if not files:
        raise SystemExit("Nothing found: check the subject's spelling and the level")
    for file in files:
        print(file["year"], file["type"], file["url"])
        if options.to:
            options.to.mkdir(parents=True, exist_ok=True)
            target = options.to / Path(urllib.parse.urlparse(file["url"]).path).name
            if target.exists():
                print("  already downloaded")
                continue
            time.sleep(PAUSE)
            # The bare domain redirects, sometimes to a refused connection.
            data = fetch(file["url"].replace("//sqa.org.uk", "//www.sqa.org.uk"))
            if not data.startswith(b"%PDF"):
                raise SystemExit(f"  not a PDF: {file['url']}")
            target.write_bytes(data)
            print(f"  {target}, {len(data)} bytes")


if __name__ == "__main__":
    main()
