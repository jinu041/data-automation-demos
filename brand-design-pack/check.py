"""Check the brand design pack files (Python standard library only).

PDF page sizes with bleed and trim boxes, embedded fonts and empty metadata; PNG sizes and no text chunks;
SVGs that parse, have the right size and load nothing from outside; the PPTX slide count, 16:9 size,
native text with no pictures, and cleared creator / last-modified-by.
Usage: python check.py
"""
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PT = 72
problems = []


def need(ok, message):
    if not ok:
        problems.append(message)


def pdf_objects(data):
    """{object number: dictionary text} for an uncompressed-xref PDF (streams cut off)."""
    objs = {}
    for m in re.finditer(rb"(\d+)\s+0\s+obj\b(.*?)\bendobj", data, re.S):
        objs[int(m.group(1))] = m.group(2).split(b"stream", 1)[0].decode("latin-1")
    return objs


def box(d, name):
    m = re.search(r"/%s\s*\[\s*([-\d.\s]+)\]" % name, d)
    return [float(v) for v in m.group(1).split()] if m else None


def check_pdf(rel, pages, w_in, h_in, bleed_in=None):
    data = (HERE / rel).read_bytes()
    objs = pdf_objects(data)
    page_dicts = [d for d in objs.values() if re.search(r"/Type\s*/Page(?![a-zA-Z])", d)]
    need(len(page_dicts) == pages, f"{rel}: {len(page_dicts)} pages, expected {pages}")
    for d in page_dicts:
        mb = box(d, "MediaBox")
        need(mb and abs(mb[2] - mb[0] - w_in * PT) < 0.01 and abs(mb[3] - mb[1] - h_in * PT) < 0.01,
             f"{rel}: page is {mb}, expected {w_in} x {h_in} in")
        if bleed_in is not None:
            b = bleed_in * PT
            tb = box(d, "TrimBox")
            need(tb and all(abs(x - y) < 0.01 for x, y in zip(tb, [b, b, w_in * PT - b, h_in * PT - b])),
                 f"{rel}: TrimBox {tb} is not {bleed_in} in inside the page")
            need(box(d, "BleedBox") == mb, f"{rel}: BleedBox is not the full page")
    descriptors = [d for d in objs.values() if "/FontDescriptor" in d and re.search(r"/Type\s*/FontDescriptor", d)]
    need(descriptors, f"{rel}: no fonts found")
    name_re = r"/FontName\s*/([^\s/<>\[\]]+)"
    for d in descriptors:
        need(re.search(r"/FontFile[23]?\b", d), f"{rel}: a font is not embedded: {re.findall(name_re, d)}")
    fonts = sorted({re.sub(r"^[A-Z]{6}\+", "", m) for d in descriptors for m in re.findall(name_re, d)})
    info = re.findall(rb"/Info\s+(\d+)\s+0\s+R", data)
    for key in ("Author", "Creator", "Producer"):
        for n in info:
            m = re.search(r"/%s\s*(\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>)" % key, objs.get(int(n), ""))
            need(not m or m.group(1) in ("()", "<>", "<FEFF>", "<feff>"), f"{rel}: {key} is not empty: {m and m.group(1)[:40]}")
    need(not any(re.search(r"/Type\s*/Metadata", d) for d in objs.values()), f"{rel}: has an XMP metadata stream")
    need(not re.search(rb"[A-Za-z]:\\\\?Users|/Users/", data), f"{rel}: contains a home-folder path")
    return fonts


def check_png(rel, w, h):
    data = (HERE / rel).read_bytes()
    need(data[:8] == b"\x89PNG\r\n\x1a\n", f"{rel}: not a PNG")
    need(data[16:24] == w.to_bytes(4, "big") + h.to_bytes(4, "big"),
         f"{rel}: {int.from_bytes(data[16:20], 'big')} x {int.from_bytes(data[20:24], 'big')}, expected {w} x {h}")
    i, chunks = 8, set()
    while i < len(data):
        chunks.add(data[i + 4:i + 8].decode("latin-1"))
        i += 12 + int.from_bytes(data[i:i + 4], "big")
    need(chunks <= {"IHDR", "PLTE", "IDAT", "IEND"}, f"{rel}: carries metadata chunks {sorted(chunks - {'IHDR', 'PLTE', 'IDAT', 'IEND'})}")


def check_svg(rel, w, h):
    text = (HERE / rel).read_text(encoding="utf-8")
    root = ET.fromstring(text)
    need((root.get("width"), root.get("height")) == (w, h), f"{rel}: size {root.get('width')} x {root.get('height')}, expected {w} x {h}")
    rest = text.replace('xmlns="http://www.w3.org/2000/svg"', "")
    bad = re.findall(r"https?:|//|href\s*=|@import|<image|url\((?!#)", rest)
    need(not bad, f"{rel}: external reference {bad[:3]}")


def check_pptx(rel, slides_expected):
    with zipfile.ZipFile(HERE / rel) as z:
        names = z.namelist()
        slides = sorted(n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
        need(len(slides) == slides_expected, f"{rel}: {len(slides)} slides, expected {slides_expected}")
        need(not any(n.startswith("ppt/media/") for n in names), f"{rel}: contains pictures (ppt/media)")
        for n in slides:
            x = z.read(n).decode("utf-8")
            need("<a:t>" in x, f"{rel}: {n} has no native text")
            need("<p:pic>" not in x and "<p:pic " not in x, f"{rel}: {n} contains a picture")
        size = re.search(r'<p:sldSz cx="(\d+)" cy="(\d+)"', z.read("ppt/presentation.xml").decode("utf-8"))
        need(size and int(size.group(1)) * 9 == int(size.group(2)) * 16, f"{rel}: slides are not 16:9")
        core = z.read("docProps/core.xml").decode("utf-8")
        for tag in ("dc:creator", "cp:lastModifiedBy"):
            m = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), core)
            need(not m or not m.group(1).strip(), f"{rel}: {tag} is not empty")
        app = z.read("docProps/app.xml").decode("utf-8") if "docProps/app.xml" in names else ""
        for tag in ("Company", "Manager"):
            m = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), app)
            need(not m or not m.group(1).strip(), f"{rel}: {tag} is not empty")
        need(not any(re.search(r"[A-Za-z]:\\Users|/Users/", z.read(n).decode("utf-8", "ignore")) for n in names if n.endswith(".xml")),
             f"{rel}: contains a home-folder path")
    return len(slides)


label_fonts = check_pdf("label/label-print.pdf", 1, 3.25, 2.25, 0.125)
flyer_fonts = check_pdf("flyer/flyer-print.pdf", 1, 8.75, 11.25, 0.125)
pngs = {"label/label.png": (1200, 800), "label/label-guides.png": (1300, 900),
        "flyer/flyer.png": (1700, 2200), "flyer/flyer-guides.png": (1750, 2250),
        "social/post-1-launch.png": (1080, 1350), "social/post-2-heat-guide.png": (1080, 1350),
        "social/story-market.png": (1080, 1920),
        "portfolio/pf-1-label-flyer.png": (1600, 1200), "portfolio/pf-2-social.png": (1600, 1200)}
svgs = {"label/label.svg": ("3.25in", "2.25in"), "flyer/flyer.svg": ("8.75in", "11.25in"),
        "social/post-1-launch.svg": ("1080", "1350"), "social/post-2-heat-guide.svg": ("1080", "1350"),
        "social/story-market.svg": ("1080", "1920")}
deck = (HERE / "deck" / "wholesale-deck.pptx").is_file()
if deck:
    n = check_pptx("deck/wholesale-deck.pptx", 7)
    deck_fonts = check_pdf("deck/wholesale-deck.pdf", 7, 960 / PT, 540 / PT)
    pngs.update({f"deck/slide-{i}.png": (1920, 1080) for i in range(1, 8)})
    pngs["portfolio/pf-3-deck.png"] = (1600, 1200)
else:
    problems.append("deck/wholesale-deck.pptx not found (run build_deck.ps1)")
for rel, size in pngs.items():
    check_png(rel, *size)
for rel, size in svgs.items():
    check_svg(rel, *size)
stray = sorted(str(p.relative_to(HERE)) for p in HERE.rglob("*.png") if str(p.relative_to(HERE)).replace("\\", "/") not in pngs)
need(not stray, f"PNG files the check does not know: {stray}")

if problems:
    sys.exit("\n".join(problems))
print(f"label PDF 3.25 x 2.25 in (3 x 2 trim + 0.125 bleed), fonts embedded: {', '.join(label_fonts)}")
print(f"flyer PDF 8.75 x 11.25 in (US Letter + 0.125 bleed), fonts embedded: {', '.join(flyer_fonts)}")
if deck:
    print(f"deck: {n} slides, 16:9, native text and shapes, no pictures; PDF fonts embedded: {', '.join(deck_fonts)}")
print(f"checks passed: {len(pngs)} PNGs (sizes, no metadata chunks), {len(svgs)} SVGs (no external references), PDF metadata empty")
