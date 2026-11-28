"""Brand design pack for a fictional small-batch hot sauce maker, Tindervale Pepper Co.

Builds, from SVG drawn here, with headless Chrome:
  label/label-print.pdf   3 x 2 in product label + 0.125 in bleed (page 3.25 x 2.25 in, TrimBox and BleedBox set)
  label/label.svg         the same artwork, editable;  label.png = trimmed preview at 400 dpi;  label-guides.png = bleed, trim, safe area
  flyer/flyer-print.pdf   US Letter flyer + 0.125 in bleed (page 8.75 x 11.25 in);  flyer.svg, flyer.png (200 dpi), flyer-guides.png
  social/post-1-launch, social/post-2-heat-guide (1080 x 1350) and social/story-market (1080 x 1920): .svg + .png
  portfolio/pf-1..3       1600 x 1200 overview images
build_deck.ps1 makes the slide deck with PowerPoint and then runs "python build.py deck", which clears the metadata
PowerPoint writes into the deck PDF and PNGs and redraws the deck portfolio image.
Usage: python build.py   (needs Google Chrome; set CHROME if it isn't in the default place; pip install pymupdf pillow)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
PT = 72.0
SERIF, SANS = "Georgia", "Segoe UI"
INK, CREAM, PAPER, CHILI, MANGO, LEAF, SMOKE = "#2b1d16", "#f6ecda", "#fffaf2", "#bf3620", "#ef9a30", "#55803f", "#7a3924"
SAUCES = [
    {"no": 1, "name": "Green Tomatillo", "level": "Mild", "heat": 2, "color": LEAF, "glass": "#6f9b3d",
     "notes": "Tomatillo, jalapeño and lime", "try": "eggs, tacos, grain bowls"},
    {"no": 2, "name": "Smoky Chipotle", "level": "Medium", "heat": 3, "color": SMOKE, "glass": "#93401f",
     "notes": "Chipotle, roasted garlic and cider vinegar", "try": "burgers, beans, roast veg"},
    {"no": 3, "name": "Mango Habanero", "level": "Hot", "heat": 4, "color": MANGO, "glass": "#e98a2b",
     "notes": "Ripe mango, habanero and lime", "try": "chicken, fish, grilled pineapple"},
]
FICTION = "Fictional brand made for a design portfolio."
CHILI_D = "M13 5C17 6 18 10 15.5 14C13 18 8 19.5 3 19C7 17 10 13.5 10.5 9C11 6.5 11.5 5 13 5Z"  # 20 x 20 box

FONTS = {(SERIF, 400, 0): "georgia.ttf", (SERIF, 700, 0): "georgiab.ttf", (SERIF, 400, 1): "georgiai.ttf",
         (SANS, 400, 0): "segoeui.ttf", (SANS, 600, 0): "seguisb.ttf", (SANS, 700, 0): "segoeuib.ttf", (SANS, 900, 0): "seguibl.ttf"}
_faces = {}


def width(s, size, family=SANS, weight=400, italic=0, ls=0):
    """Advance width of s, measured with the same Windows font files Chrome uses."""
    key = (family, weight, italic)
    if key not in _faces:
        _faces[key] = ImageFont.truetype(str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / FONTS[key]), 200)
    return _faces[key].getlength(s) * size / 200 + ls * len(s)


def fit(s, size, max_w, **kw):
    return min(size, size * max_w / width(s, size, **kw))


def text(x, y, s, size, fill, family=SANS, weight=400, anchor=None, ls=0, italic=0, opacity=None, max_w=None):
    if max_w:  # shrink to fit instead of running past the margin
        size = fit(s, size, max_w, family=family, weight=weight, italic=italic, ls=ls)
    if ls and anchor:  # Chrome adds the spacing after the last letter too; keep the visible text centred
        x += ls / 2 if anchor == "middle" else ls
    a = [f'x="{x:.2f}" y="{y:.2f}" font-family="{family}" font-size="{size:.2f}"']
    a += [f'font-weight="{weight}"'] if weight != 400 else []
    a += ['font-style="italic"'] if italic else []
    a += [f'text-anchor="{anchor}"'] if anchor else []
    a += [f'letter-spacing="{ls:.2f}"'] if ls else []
    a += [f'fill="{fill}"'] + ([f'fill-opacity="{opacity}"'] if opacity is not None else [])
    return f'<text {" ".join(a)}>{escape(s)}</text>'


def rect(x, y, w, h, fill, rx=0, opacity=None):
    o = f' fill-opacity="{opacity}"' if opacity is not None else ""
    r = f' rx="{rx:.2f}"' if rx else ""
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}"{r} fill="{fill}"{o}/>'


def tint(hex_color, t):
    """Mix a colour with white (t = share of white)."""
    c = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(v + (255 - v) * t):02x}" for v in c)


def chili(x, y, size, fill, opacity=None):
    o = f' fill-opacity="{opacity}" stroke-opacity="{opacity}"' if opacity is not None else ""
    return (f'<g transform="translate({x:.2f} {y:.2f}) scale({size / 20:.4f})"{o}><path d="{CHILI_D}" fill="{fill}"/>'
            f'<path d="M12.6 5.6C12.6 3.6 13.8 2.1 15.8 1.5" fill="none" stroke="{fill}" stroke-width="1.6" stroke-linecap="round"/></g>')


def heat(x, y, size, n, on, off, off_opacity=0.22, gap=0.15):
    """Five chilis, n of them filled; (x, y) is the top left."""
    return "".join(chili(x + i * size * (1 + gap), y, size, on if i < n else off, None if i < n else off_opacity) for i in range(5))


def heat_width(size, gap=0.15):
    return size * (5 + 4 * gap)


_ids = [0]


def mark(cx, cy, r, outline=INK):
    """Brand mark: a chili rising over two hills (the 'vale'), in a circle. Use outline=CREAM on dark backgrounds."""
    _ids[0] += 1
    cid = f"vale{_ids[0]}"
    return (f'<g transform="translate({cx - r:.2f} {cy - r:.2f}) scale({r / 50:.4f})">'
            f'<defs><clipPath id="{cid}"><circle cx="50" cy="50" r="50"/></clipPath></defs>'
            f'<circle cx="50" cy="50" r="50" fill="{INK}"/><g clip-path="url(#{cid})">'
            f'<path d="M0 70C18 58 36 58 54 68C70 76 86 72 100 63V100H0Z" fill="{MANGO}"/>'
            f'<path d="M0 83C22 73 44 77 62 85C78 92 90 89 100 85V100H0Z" fill="{CHILI}"/></g>'
            f'<circle cx="50" cy="50" r="48" fill="none" stroke="{outline}" stroke-width="4"/>'
            f'{chili(21, 12, 56, CREAM)}</g>')


def lockup(x, y, size, color, sub, min_sub=0):
    """'Tindervale' with 'PEPPER CO.' under it; (x, y) is the baseline start of the name."""
    return (text(x, y, "Tindervale", size, color, SERIF, 700)
            + text(x + size * 0.05, y + size * 0.62, "PEPPER CO.", max(size * 0.34, min_sub), sub, SANS, 600, ls=size * 0.13))


def hills(w, h, y, amp, fill, mirror=False):
    """A soft double hill across the full width, from about y down to the bottom edge h."""
    d = (f"M0 {y:.1f}C{w * .18:.1f} {y - amp:.1f} {w * .36:.1f} {y - amp:.1f} {w * .55:.1f} {y - amp * .15:.1f}"
         f"C{w * .72:.1f} {y + amp * .55:.1f} {w * .86:.1f} {y - amp * .25:.1f} {w:.1f} {y - amp * .6:.1f}V{h:.1f}H0Z")
    t = f' transform="translate({w:.1f} 0) scale(-1 1)"' if mirror else ""
    return f'<path d="{d}" fill="{fill}"{t}/>'


def bottle(cx, top, h, s, cap=INK):
    """A 5 oz woozy bottle with a small version of the label; h is the height from cap to base."""
    w = h * 0.36
    L, R, nl, nr, bot, r = cx - w / 2, cx + w / 2, cx - w * 0.15, cx + w * 0.15, top + h, w * 0.14
    y1, y2, y3, y4 = top + h * 0.11, top + h * 0.40, top + h * 0.47, top + h * 0.57
    d = (f"M{nl:.2f} {y1:.2f}V{y2:.2f}C{nl:.2f} {y3 + h * .02:.2f} {L:.2f} {y3:.2f} {L:.2f} {y4:.2f}V{bot - r:.2f}"
         f"Q{L:.2f} {bot:.2f} {L + r:.2f} {bot:.2f}H{R - r:.2f}Q{R:.2f} {bot:.2f} {R:.2f} {bot - r:.2f}V{y4:.2f}"
         f"C{R:.2f} {y3:.2f} {nr:.2f} {y3 + h * .02:.2f} {nr:.2f} {y2:.2f}V{y1:.2f}Z")
    cw = w * 0.42
    ly, lh = top + h * 0.615, h * 0.30
    band_text = INK if s["color"] == MANGO else CREAM
    l1, l2 = s["name"].split(" ", 1)
    name_size = min(fit(l1, lh * 0.2, w * 0.84, family=SERIF, weight=700), fit(l2, lh * 0.2, w * 0.84, family=SERIF, weight=700))
    hs = lh * 0.105
    return "".join([
        f'<ellipse cx="{cx:.2f}" cy="{bot:.2f}" rx="{w * .62:.2f}" ry="{h * .022:.2f}" fill="#000" fill-opacity=".18"/>',
        f'<path d="{d}" fill="{s["glass"]}"/>',
        rect(L + w * .1, ly + lh + h * .012, w * .07, bot - ly - lh - h * .04, "#fff", w * .035, .28),
        rect(nl + w * .045, y1 + h * .03, w * .045, y2 - y1 - h * .02, "#fff", w * .02, .28),
        rect(cx - cw / 2, top, cw, h * .115, cap, w * .06),
        rect(L, ly, w, lh, CREAM), rect(L, ly + lh * .04, w, lh * .2, s["color"]),
        text(cx, ly + lh * .175, "TINDERVALE", lh * .09, band_text, SANS, 700, "middle", ls=lh * .025),
        text(cx, ly + lh * .49, l1, name_size, INK, SERIF, 700, "middle"),
        text(cx, ly + lh * .71, l2, name_size, INK, SERIF, 700, "middle"),
        heat(cx - heat_width(hs) / 2, ly + lh * .78, hs, s["heat"], CHILI, INK),
    ])


def svg(w, h, body, inches=False):
    size = f'width="{w / PT:g}in" height="{h / PT:g}in"' if inches else f'width="{w:g}" height="{h:g}"'
    return f'<svg xmlns="http://www.w3.org/2000/svg" {size} viewBox="0 0 {w:g} {h:g}">{body}</svg>'


def sized(s, w, h, view=None):
    """The same SVG with a new pixel size (and optionally a viewBox, e.g. the trim box)."""
    head, rest = s.split(">", 1)
    head = re.sub(r'width="[^"]+" height="[^"]+"', f'width="{w}" height="{h}"', head, count=1)
    if view:
        head = re.sub(r'viewBox="[^"]+"', f'viewBox="{view}"', head, count=1)
    return head + ">" + rest


def guides(w, h, b, safe, fs):
    """Bleed (tinted), trim line and safe-area line, for the -guides.png check images."""
    dash = f'stroke-dasharray="{fs * .8:.2f} {fs * .5:.2f}"'
    return (f'<path d="M0 0H{w}V{h}H0Z M{b} {b}V{h - b}H{w - b}V{b}Z" fill="#ff2d55" fill-opacity=".16" fill-rule="evenodd"/>'
            f'<rect x="{b}" y="{b}" width="{w - 2 * b}" height="{h - 2 * b}" fill="none" stroke="#e0002b" stroke-width="{fs * .12:.2f}" {dash}/>'
            f'<rect x="{b + safe}" y="{b + safe}" width="{w - 2 * b - 2 * safe}" height="{h - 2 * b - 2 * safe}" fill="none" '
            f'stroke="#00a65a" stroke-width="{fs * .12:.2f}" {dash}/>'
            + text(b + fs * .3, b - fs * .3, "BLEED 0.125 in (cut off)  ·  TRIM (red)", fs * .7, "#e0002b", SANS, 700)
            + text(b + fs * .3, h - fs * .3, f"SAFE AREA (green): text stays {safe / PT:g} in inside the trim", fs * .7, "#00a65a", SANS, 700))


# ---------------------------------------------------------------- label: 3 x 2 in, 0.125 in bleed, 0.125 in safe area
LW, LH, LB, LS = 3.25 * PT, 2.25 * PT, 0.125 * PT, 0.125 * PT


def label_body(s=SAUCES[2]):
    x0, top, right, bottom = 64, LB + LS, LW - LB - LS, LH - LB - LS  # content box; safe area is 18..216 x 18..144
    # US net contents rule: in the bottom 30% of the front panel, numerals at least 1/8 in (9 pt) tall on a 5-25 sq in panel.
    # Segoe UI digits are 0.7 em tall, so 13 pt gives 9.1 pt; the line must fit without shrinking.
    net = "5 FL OZ (148 mL)"
    assert width(net, 13, SANS, 400) <= right - x0, "net contents line too wide for the label"
    return "".join([
        rect(0, 0, LW, LH, CREAM),
        rect(0, 0, LB + 46, LH, s["color"]),
        mark(32, 43, 14),
        f'<text transform="translate(37.2 112) rotate(-90)" text-anchor="middle" font-family="{SANS}" font-size="14" '
        f'font-weight="900" letter-spacing="1.2" fill="{INK}">No. {s["no"]}</text>',
        lockup(x0, 35, 15, INK, CHILI, min_sub=6),
        f'<circle cx="{right - 14:.2f}" cy="{top + 14:.2f}" r="14" fill="{CHILI}"/>',
        text(right - 14, top + 16.6, s["level"].upper(), 7.2, CREAM, SANS, 900, "middle", ls=.5),
        f'<line x1="{x0}" y1="55" x2="{right}" y2="55" stroke="{INK}" stroke-opacity=".3" stroke-width=".6"/>',
        text(x0 - 1, 81, s["name"].split()[0], 24, INK, SERIF, 700, max_w=right - x0),
        text(x0 - 1, 104, s["name"].split()[1], 24, INK, SERIF, 700, max_w=right - x0),
        text(x0, 118.5, "HOT SAUCE", 6.6, CHILI, SANS, 700, ls=1.7),
        heat(right - heat_width(8.5), 110.5, 8.5, s["heat"], CHILI, INK),
        text(x0 - .5, bottom - 3.5, net, 13, INK, SANS, 400),
    ])


# ---------------------------------------------------------------- flyer: US Letter, 0.125 in bleed, 0.25 in safe area
FW, FH, FB, FS = 8.75 * PT, 11.25 * PT, 0.125 * PT, 0.25 * PT
M = FB + 36  # text margin: 0.5 in inside the trim


def flyer_body():
    cx = FW / 2
    p = [rect(0, 0, FW, FH, CREAM), rect(0, 0, FW, 330, INK),
         hills(FW, 330, 292, 40, CHILI, mirror=True), hills(FW, FH, 318, 34, CREAM),
         mark(M + 22, 66, 22, CREAM), lockup(M + 56, 66, 26, CREAM, MANGO),
         text(FW - M, 60, "SMALL-BATCH HOT SAUCE", 9, CREAM, SANS, 700, "end", ls=2.4, opacity=.75),
         text(FW - M, 76, "MADE IN ANYTOWN", 9, MANGO, SANS, 700, "end", ls=2.4),
         text(M - 2, 168, "Taste all three", 64, CREAM, SERIF, 700, max_w=FW - 2 * M),
         text(M, 212, "before you pick a bottle.", 36, MANGO, SERIF, 400, italic=1),
         text(M, 250, "Free tastings at the Anytown Saturday Market.", 17, CREAM, SANS, 400, opacity=.88)]
    for i, s in enumerate(SAUCES):
        bx = cx + (i - 1) * 172
        p.append(bottle(bx, 304, 264, s))
        p.append(text(bx, 602, s["name"], 17, INK, SERIF, 700, "middle", max_w=160))
        hs = 11
        p.append(heat(bx - heat_width(hs) / 2 - 22, 611, hs, s["heat"], CHILI, INK))
        p.append(text(bx + heat_width(hs) / 2 - 16, 620.5, s["level"].upper(), 8.5, INK, SANS, 700, ls=1.4))
    py, ph = 640, 100  # everything below stays above the 0.25 in safe line (y 783)
    p += [rect(M, py, FW - 2 * M, ph, CHILI, 10),
          text(M + 24, py + 37, "SATURDAYS · 9 AM – 1 PM", 21, CREAM, SANS, 900, ls=1.6),
          text(M + 24, py + 62, "Stall 12, Sample Road Market, Anytown", 15, CREAM, SANS, 600),
          text(M + 24, py + 83, "Tasting is free. Bottles $9, or any three for $24.", 13, CREAM, SANS, 400, opacity=.92),
          f'<circle cx="{FW - M - 58:.2f}" cy="{py + ph / 2:.2f}" r="38" fill="{CREAM}"/>',
          text(FW - M - 58, py + ph / 2 - 3, "FREE", 17, CHILI, SANS, 900, "middle", ls=1),
          text(FW - M - 58, py + ph / 2 + 14, "TASTING", 9.5, CHILI, SANS, 700, "middle", ls=1.2),
          text(cx, 758, "www.example.com  ·  orders@example.com  ·  (555) 555-0147", 11.5, INK, SANS, 600, "middle"),
          text(cx, 774, FICTION, 7.5, INK, SANS, 400, "middle", opacity=.6)]
    return "".join(p)


# ---------------------------------------------------------------- social
def post_launch():
    W, H, s = 1080, 1350, SAUCES[2]
    return svg(W, H, "".join([
        rect(0, 0, W, H, MANGO), f'<circle cx="540" cy="720" r="400" fill="{tint(MANGO, .35)}"/>',
        hills(W, H, 1090, 90, CHILI, mirror=True), hills(W, H, 1165, 70, INK),
        text(540, 112, "TINDERVALE PEPPER CO.", 26, INK, SANS, 700, "middle", ls=7),
        text(540, 238, f"Meet No. {s['no']}", 104, INK, SERIF, 700, "middle"),
        bottle(540, 300, 850, s),
        rect(96, 600, 214, 64, INK, 32), text(203, 642, "HEAT 4/5", 27, CREAM, SANS, 900, "middle", ls=2),
        rect(770, 760, 214, 64, INK, 32), text(877, 802, "5 FL OZ", 27, CREAM, SANS, 900, "middle", ls=2),
        text(540, 1248, s["name"], 72, CREAM, SERIF, 700, "middle"),
        text(540, 1294, "Ripe mango, habanero and lime  ·  Hot", 30, MANGO, SANS, 600, "middle"),
        text(540, 1331, FICTION, 17, CREAM, SANS, 400, "middle", opacity=.5),
    ]))


def post_heat_guide():
    W, H = 1080, 1350
    p = [rect(0, 0, W, H, CREAM),
         text(540, 100, "TINDERVALE PEPPER CO.", 24, CHILI, SANS, 700, "middle", ls=7),
         text(540, 205, "Which heat are you?", 82, INK, SERIF, 700, "middle", max_w=940)]
    for i, s in enumerate(SAUCES):
        y = 262 + i * 304
        p += [rect(60, y, 960, 280, tint(s["color"], .55), 28), rect(250, y, 770, 280, PAPER, 28), rect(250, y, 40, 280, PAPER),
              text(985, y + 212, str(s["no"]), 215, tint(s["color"], .8), SERIF, 700, "end"),  # Georgia's 3 drops below the line
              bottle(155, y + 22, 240, s),
              text(300, y + 72, f"NO. {s['no']}  ·  {s['level'].upper()}", 24, s["color"] if s["color"] != MANGO else "#b8650a",
                   SANS, 900, ls=3),
              text(298, y + 138, s["name"], 56, INK, SERIF, 700, max_w=690),
              heat(300, y + 160, 32, s["heat"], CHILI, INK),
              text(300, y + 244, f"Try it on {s['try']}", 27, INK, SANS, 400, opacity=.8, max_w=690)]
    p += [hills(W, H, 1268, 50, MANGO), hills(W, H, 1300, 36, CHILI, mirror=True),
          text(540, 1212, "Free tastings every Saturday  ·  Sample Road, Anytown", 28, INK, SANS, 600, "middle"),
          text(540, 1334, FICTION, 17, CREAM, SANS, 400, "middle", opacity=.75)]
    return svg(W, H, "".join(p))


def story_market():
    W, H = 1080, 1920  # Instagram covers the top ~250 px and bottom ~340 px with its own buttons: no text there
    p = [rect(0, 0, W, H, INK)]
    for x, y, r in [(150, 120, 6), (930, 90, 8), (820, 210, 5), (260, 230, 4), (560, 70, 5), (1000, 260, 4), (70, 300, 5)]:
        p.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{MANGO}" fill-opacity=".7"/>')
    p += [mark(540, 330, 54, CREAM),
          text(540, 440, "TINDERVALE PEPPER CO.", 30, CREAM, SANS, 700, "middle", ls=8),
          text(540, 620, "Saturday", 172, CREAM, SERIF, 700, "middle", max_w=960),
          text(540, 748, "market day", 120, MANGO, SERIF, 400, "middle", italic=1),
          hills(W, H, 1330, 80, CHILI, mirror=True)]
    for i, s in enumerate(SAUCES):
        p.append(bottle(540 + (i - 1) * 250, 815, 530, s, cap=CREAM))
    p += [text(540, 1450, "Free tastings  ·  9 am – 1 pm", 50, CREAM, SANS, 700, "middle"),
          text(540, 1514, "Stall 12, Sample Road, Anytown", 40, CREAM, SANS, 400, "middle", opacity=.9),
          text(540, 1562, FICTION, 22, CREAM, SANS, 400, "middle", opacity=.6),
          hills(W, H, 1660, 70, MANGO), hills(W, H, 1770, 60, CREAM, mirror=True)]
    return svg(W, H, "".join(p))


# ---------------------------------------------------------------- rendering (same method as kdp-cover-aplus)
def chrome():
    c = os.environ.get("CHROME") or shutil.which("chrome") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    if not Path(c).exists():
        raise SystemExit("Chrome not found; set CHROME")
    return c


def page(svg_text, size_css=None):
    style = "html,body{margin:0;padding:0;background:#fff}svg{display:block}"
    if size_css:
        style += "@page{size:%s;margin:0}" % size_css
    return f'<!doctype html><html><head><meta charset="utf-8"><title>sample</title><style>{style}</style></head><body>{svg_text}</body></html>'


def run_chrome(args, html, td):
    src = Path(td) / "page.html"
    src.write_text(html, encoding="utf-8")
    subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={Path(td) / 'p'}",
                    *args, src.as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)


def clean_pdf(doc, title):
    doc.set_metadata({"title": title, "author": "", "subject": "", "keywords": "", "creator": "", "producer": ""})
    doc.del_xml_metadata()


def to_pdf(svg_text, out, w, h, bleed, title):
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.pdf"
        run_chrome(["--no-pdf-header-footer", f"--print-to-pdf={raw}"], page(svg_text, f"{w / PT:g}in {h / PT:g}in"), td)
        src, dst = fitz.open(raw), fitz.open()
        assert src.page_count == 1, f"{out.name}: Chrome made {src.page_count} pages"
        # Chrome rounds the page size by up to ~0.5 pt, so place its page on an exact one and mark trim and bleed for the printer.
        pg = dst.new_page(width=w, height=h)
        pg.show_pdf_page(pg.rect, src, 0, keep_proportion=False)
        pg.set_bleedbox(pg.rect)
        pg.set_trimbox(fitz.Rect(bleed, bleed, w - bleed, h - bleed))
        clean_pdf(dst, title)
        dst.save(out, garbage=4, deflate=True)
        src.close()
        dst.close()


def to_png(svg_text, out, w, h):
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "shot.png"
        run_chrome([f"--window-size={max(w, 600)},{max(h, 600)}", f"--screenshot={tmp}"], page(svg_text), td)
        Image.open(tmp).convert("RGB").crop((0, 0, w, h)).save(out, optimize=True)  # Pillow writes no text chunks


def print_piece(folder, name, body, w, h, bleed, safe, dpi, title):
    d = HERE / folder
    d.mkdir(exist_ok=True)
    art = svg(w, h, body, inches=True)
    (d / f"{name}.svg").write_text(art, encoding="utf-8")
    to_pdf(art, d / f"{name}-print.pdf", w, h, bleed, title)
    k = dpi / PT
    to_png(sized(art, round((w - 2 * bleed) * k), round((h - 2 * bleed) * k), f"{bleed:g} {bleed:g} {w - 2 * bleed:g} {h - 2 * bleed:g}"),
           d / f"{name}.png", round((w - 2 * bleed) * k), round((h - 2 * bleed) * k))
    to_png(sized(art.replace("</svg>", guides(w, h, bleed, safe, 9) + "</svg>"), round(w * k), round(h * k)),
           d / f"{name}-guides.png", round(w * k), round(h * k))


# ---------------------------------------------------------------- portfolio images (1600 x 1200)
CAPTION = "Fictional brand. Built and checked with Claude (AI)."


def font(weight, size):
    return ImageFont.truetype(str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / FONTS[(SANS, weight, 0)]), size)


def sheet():
    return Image.new("RGB", (1600, 1200), (238, 231, 219))


def place(im, src, box_w, box_h, x, y):
    """Paste src scaled to box_w x box_h at (x, y), with a soft shadow."""
    src = src.convert("RGB").resize((box_w, box_h), Image.LANCZOS)
    sh = Image.new("L", (box_w + 60, box_h + 60), 0)
    ImageDraw.Draw(sh).rectangle((30, 36, 30 + box_w, 36 + box_h), fill=70)
    im.paste((60, 40, 30), (x - 30, y - 30), sh.filter(ImageFilter.GaussianBlur(12)))
    im.paste(src, (x, y))


def words(im, x, y, title, lines):
    d = ImageDraw.Draw(im)
    d.text((x, y), title, font=font(600, 34), fill=(43, 29, 22))
    for i, line in enumerate(lines):
        d.text((x, y + 54 + i * 34), line, font=font(400, 23), fill=(70, 55, 45))
    d.text((40, 1152), CAPTION, font=font(400, 20), fill=(120, 105, 92))


def portfolio():
    out = HERE / "portfolio"
    out.mkdir(exist_ok=True)
    im = sheet()
    place(im, Image.open(HERE / "flyer/flyer.png"), 806, 1043, 40, 40)
    place(im, Image.open(HERE / "label/label.png"), 690, 460, 870, 40)
    place(im, Image.open(HERE / "label/label-guides.png"), 450, 312, 870, 540)
    d = ImageDraw.Draw(im)
    for i, (c, t) in enumerate([((224, 0, 43), "bleed, cut off"), ((224, 0, 43), "trim line"), ((0, 166, 90), "safe area")]):
        d.rectangle((1346, 560 + i * 40, 1366, 580 + i * 40), fill=(248, 198, 196) if i == 0 else None, outline=c, width=3 - 2 * (i == 0))
        d.text((1378, 555 + i * 40), t, font=font(400, 21), fill=(70, 55, 45))
    words(im, 870, 890, "Product label + flyer, print-ready", [
        "Label 3 x 2 in, flyer US Letter, both with 0.125 in bleed",
        "PDFs at the exact bleed size, trim box set, fonts embedded",
        "Editable SVG for Illustrator, Inkscape, Figma, Canva",
        "Drawn in code: no stock photos or icons"])
    im.save(out / "pf-1-label-flyer.png", optimize=True)

    im = sheet()
    place(im, Image.open(HERE / "social/post-1-launch.png"), 538, 673, 48, 40)
    place(im, Image.open(HERE / "social/post-2-heat-guide.png"), 538, 673, 610, 40)
    place(im, Image.open(HERE / "social/story-market.png"), 379, 674, 1172, 40)
    words(im, 48, 790, "Instagram posts + story, one brand look", [
        "Two feed posts at 1080 x 1350 (4:5) and a story at 1080 x 1920 (9:16)",
        "Story text kept out of the top 250 px and bottom 340 px, where Instagram puts its buttons",
        "Same colours, type and bottle drawing as the label, flyer and slides",
        "PNG to post, plus the editable SVG of each"])
    d = ImageDraw.Draw(im)  # the brand palette and type, as in a one-page brand guide
    d.text((1062, 796), "Palette and type", font=font(600, 26), fill=(43, 29, 22))
    for i, c in enumerate([INK, CREAM, CHILI, MANGO, LEAF, SMOKE]):
        x = 1062 + i * 80
        d.rounded_rectangle((x, 842, x + 64, 906), 12, fill=c, outline=(200, 188, 170))
        d.text((x + 32, 914), c.upper(), font=font(400, 15), fill=(70, 55, 45), anchor="ma")
    d.text((1062, 950), "Georgia Bold for headings, Segoe UI for text", font=font(400, 21), fill=(70, 55, 45))
    im.save(out / "pf-2-social.png", optimize=True)

    slides = sorted((HERE / "deck").glob("slide-*.png"), key=lambda p: int(p.stem.split("-")[1])) if (HERE / "deck").is_dir() else []
    if len(slides) < 7:
        print("deck PNGs not found: run build_deck.ps1 for portfolio/pf-3-deck.png")
        return
    im = sheet()
    place(im, Image.open(slides[0]), 1012, 569, 40, 40)
    place(im, Image.open(slides[1]), 488, 274, 1072, 40)
    place(im, Image.open(slides[2]), 488, 274, 1072, 335)
    for i in range(4):
        place(im, Image.open(slides[3 + i]), 365, 205, 40 + i * 385, 634)
    words(im, 40, 880, "Wholesale pitch deck, 7 slides, 16:9", [
        "Editable PowerPoint: native text, shapes and a real table, no pictures of slides",
        "Opens in PowerPoint, Google Slides and Keynote; PDF export included"])
    im.save(out / "pf-3-deck.png", optimize=True)


def tidy_deck():
    """Clear what PowerPoint writes into the exported PDF and PNGs (creator, producer, XMP, PNG chunks)."""
    pdf = HERE / "deck" / "wholesale-deck.pdf"
    doc = fitz.open(pdf)
    clean_pdf(doc, "Tindervale Pepper Co. wholesale deck (fictional brand)")
    doc.save(pdf.with_suffix(".tmp"), garbage=4, deflate=True)
    doc.close()
    pdf.with_suffix(".tmp").replace(pdf)
    for png in (HERE / "deck").glob("slide-*.png"):
        Image.open(png).convert("RGB").save(png, optimize=True)


def main():
    if sys.argv[1:] == ["deck"]:
        tidy_deck()
        portfolio()
        print("deck tidied, portfolio images redrawn")
        return
    print_piece("label", "label", label_body(), LW, LH, LB, LS, 400, "Tindervale Pepper Co. label (fictional brand)")
    print_piece("flyer", "flyer", flyer_body(), FW, FH, FB, FS, 200, "Tindervale Pepper Co. flyer (fictional brand)")
    social = HERE / "social"
    social.mkdir(exist_ok=True)
    for name, art, (w, h) in [("post-1-launch", post_launch(), (1080, 1350)), ("post-2-heat-guide", post_heat_guide(), (1080, 1350)),
                              ("story-market", story_market(), (1080, 1920))]:
        (social / f"{name}.svg").write_text(art, encoding="utf-8")
        to_png(art, social / f"{name}.png", w, h)
    portfolio()
    print("built label, flyer, social posts and portfolio images; run check.py next")


if __name__ == "__main__":
    main()
