"""Check the demo websites: python -X utf8 check.py [folder]

Prints one line per page and exits with 1 if any page fails.
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

FOOTER = "Demo site. The business is made up."
LIMIT = 80 * 1024
PHONE = re.compile(r"\+?\d[\d ().-]{7,}\d|\(\d{3}\) ?\d{3}-\d{4}")
PHONE_OK = re.compile(r"1?(\d{3})?55501\d\d|1?555\d{3}01\d\d|(44|0)1632960\d{3}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)|@import\s+['\"]([^'\"]+)")


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids, self.links, self.files, self.css = set(), [], [], []
        self.text, self.footer, self.robots = [], [], ""
        self.stack = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self.ids.add(a.get("id"))
        self.stack.append(tag)
        if "href" in a and (tag == "a" or a["href"].startswith("#")):
            self.links.append(a["href"])
        elif "href" in a:
            self.files.append(a["href"])
        self.files += [a[k] for k in ("src", "srcset", "poster", "data", "action") if a.get(k)]
        self.css.append(a.get("style", ""))
        if tag == "meta" and a.get("name") == "robots":
            self.robots = a.get("content", "")

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if "style" in self.stack:
            self.css.append(data)
        elif "script" not in self.stack:
            self.text.append(data)
            if "footer" in self.stack:
                self.footer.append(data.strip())


def external(url):
    return bool(re.match(r"(?!data:)[a-z][a-z0-9+.-]*:|//", url, re.I))


def check(path, pages):
    page, bad, size = pages[path], [], path.stat().st_size

    for link in page.links:
        if link.startswith("tel:"):
            if not PHONE_OK.fullmatch(re.sub(r"\D", "", link)):
                bad.append(f"phone {link}")
            continue
        if link.startswith("mailto:"):
            if not link.lower().split("?")[0].endswith("@example.com"):
                bad.append(f"e-mail {link}")
            continue
        if external(link):
            bad.append(f"external link {link}")
            continue
        parts = urlsplit(link)
        target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
        if not target.is_file():
            bad.append(f"broken link {link}")
        elif parts.fragment and target in pages and parts.fragment not in pages[target].ids:
            bad.append(f"broken anchor {link}")

    css = list(page.css)
    for name in page.files:
        if name.startswith("data:"):
            continue
        target = (path.parent / urlsplit(name).path).resolve()
        if external(name):
            bad.append(f"external file {name}")
        elif not target.is_file():
            bad.append(f"missing file {name}")
        else:
            size += target.stat().st_size
            if target.suffix == ".css":
                css.append(target.read_text(encoding="utf-8"))
    for a, b in CSS_URL.findall("\n".join(css)):
        if external(a or b):
            bad.append(f"external url() {a or b}")

    text = " ".join(page.text)
    for found in PHONE.findall(text):
        digits = re.sub(r"\D", "", found)
        if len(digits) >= 10 and not PHONE_OK.fullmatch(digits):
            bad.append(f"phone {found}")
    for found in EMAIL.findall(path.read_text(encoding="utf-8")):
        if not found.lower().endswith("@example.com"):
            bad.append(f"e-mail {found}")
    if FOOTER not in page.footer:
        bad.append("footer line missing")
    if "noindex" not in page.robots:
        bad.append("noindex missing")
    if size > LIMIT:
        bad.append(f"over {LIMIT} bytes")
    return size, bad


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent).resolve()
    paths = sorted(root.rglob("*.html"))
    pages = {p: Page(p) for p in paths}
    failed = not paths
    for p in paths:
        size, bad = check(p, pages)
        failed |= bool(bad)
        print(f"{'FAIL' if bad else 'ok  '} {p.relative_to(root).as_posix():<30} {size:>6} bytes  {'; '.join(bad)}")
    if not paths:
        print(f"no pages in {root}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
