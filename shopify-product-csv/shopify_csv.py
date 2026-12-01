"""Turn a messy supplier product sheet into a Shopify product CSV for Products > Import, plus a review file.

Text and prices are tidied, exact duplicate rows are dropped, rows are grouped into products with variants by style
code, URL handles are made unique and missing SKUs are filled by one stated rule. The CSV has the exact header of
Shopify's sample product CSV. Anything the script can't decide for sure (two prices for one variant, a missing price)
is held out of the CSV and asked in review.md, which also lists every change."""
import argparse
import csv
import html
import io
import re
import sys
import tempfile
import unicodedata
import zipfile
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
# Header line of Shopify's sample product CSV (product_template.csv), linked from
# https://help.shopify.com/en/manual/products/import-export/using-csv and checked on 2026-12-02: 61 columns.
TEMPLATE_HEADER = (
    "Title,URL handle,Description,Vendor,Product category,Type,Tags,Published on online store,Status,SKU,"
    "Variant Barcodes,Option1 name,Option1 value,Option1 Linked To,Option2 name,Option2 value,Option2 Linked To,"
    "Option3 name,Option3 value,Option3 Linked To,Price,Compare-at price,Cost per item,Charge tax,Tax code,"
    "Unit price total measure,Unit price total measure unit,Unit price base measure,Unit price base measure unit,"
    "Inventory tracker,Inventory quantity,Continue selling when out of stock,Weight value (grams),"
    "Weight unit for display,Requires shipping,Fulfillment service,Product image URL,Image position,Image alt text,"
    "Variant image URL,Gift card,SEO title,SEO description,Color (product.metafields.shopify.color-pattern),"
    "Google Shopping / Google product category,Google Shopping / Gender,Google Shopping / Age group,"
    "Google Shopping / Manufacturer part number (MPN),Google Shopping / Ad group name,Google Shopping / Ads labels,"
    "Google Shopping / Condition,Google Shopping / Custom product,Google Shopping / Custom label 0,"
    "Google Shopping / Custom label 1,Google Shopping / Custom label 2,Google Shopping / Custom label 3,"
    "Google Shopping / Custom label 4,Packed product length,Packed product width,Packed product height,"
    "Packed product dimension unit")
HEADER = TEMPLATE_HEADER.split(",")
IMAGE_COLS = ["Product image URL", "Image position", "Image alt text"]  # one image per row
VARIANT_COLS = ["SKU", "Variant Barcodes", "Option1 value", "Option2 value", "Option3 value", "Price", "Compare-at price",
                "Cost per item", "Charge tax", "Tax code", "Unit price total measure", "Unit price total measure unit",
                "Unit price base measure", "Unit price base measure unit", "Inventory tracker", "Inventory quantity",
                "Continue selling when out of stock", "Weight value (grams)", "Weight unit for display",
                "Requires shipping", "Fulfillment service", "Variant image URL",
                "Google Shopping / Manufacturer part number (MPN)", "Packed product length", "Packed product width",
                "Packed product height", "Packed product dimension unit"]  # on every variant row in Shopify's sample
PRODUCT_COLS = [c for c in HEADER if c not in VARIANT_COLS + IMAGE_COLS + ["URL handle"]]  # first row only
COLUMNS = {  # supplier header (lower case) -> field
    "style code": "style", "style": "style", "product name": "title", "name": "title", "description": "description",
    "brand": "brand", "category": "category", "size": "size", "colour": "colour", "color": "colour", "sku": "sku",
    "retail price": "price", "price": "price", "weight (g)": "weight", "image file": "image", "image": "image",
}
FIELDS = ("style", "title", "description", "brand", "category", "size", "colour", "sku", "price", "weight", "image")
LABEL = dict(zip(FIELDS, ("style code", "product name", "description", "brand", "category", "size", "colour", "SKU",
                          "price", "weight", "image")))
OPTIONS = (("size", "Size"), ("colour", "Color"))  # supplier field -> Shopify option name, in option order
LETTER_SIZES = {"XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL"}
SMALL_WORDS = {"a", "an", "and", "for", "in", "of", "on", "or", "the", "to", "with"}
IMAGE_BASE = "https://example.com/images/"  # placeholder: the real one is wherever the photos are uploaded
LONG_TITLE = 70  # Shopify's SEO title limit; a longer product title goes in as a draft for review
HANDLE_MAX = 60
PLAIN_PRICE = re.compile(r"\d+(\.\d{1,2})?")
RULES = """- Text: spaces trimmed. Text typed in all capitals or all lower case gets Title Case (mixed case is left as typed), and letter sizes (S, M, XL) are in capitals.
- Prices: `$`, `US$` and `USD` are removed. A comma before exactly two digits is a decimal comma (`24,99` -> 24.99) and a comma before three digits separates thousands. A missing price, 0, or anything else that can't be read holds the product back.
- Duplicates: a row that matches an earlier row in every column after this tidying is removed.
- Products: rows are grouped by style code. Size is option 1 and Colour is option 2 (named `Color`). A product with neither has one variant (Option1 name `Title`, value `Default Title`).
- SKUs: in capitals. A missing SKU is the style code plus the option values, letters and digits only (`AP-01-SAGE`), the pattern of the supplier's own SKUs.
- Handles: made from the title with lower-case letters, digits and dashes, at most {handle} characters. A handle already taken gets `-2`.
- Descriptions: each line becomes an HTML paragraph, with `&`, `<` and `>` escaped.
- Images: each file name is appended to `{base}`, a stand-in for wherever the photos are uploaded. A photo goes on the row of the variant it is first listed with, a second photo in the same cell gets a row of its own, and positions follow the rows. On products with options, the row's photo is also that variant's image.
- Drafts: products with no image, or with a title over {long} characters (Shopify's SEO title limit).
- Held back: a missing or unreadable price, two rows for the same variant with different values, rows that disagree on the name, description, brand or category, an option filled on some rows only, or a SKU used twice.
- Left empty, so Shopify uses its defaults: product category, tags, barcodes, compare-at price, cost and stock (not tracked).
"""


def text(v):
    return "" if v is None else str(v)


def squash(v):
    """Trim and collapse runs of spaces."""
    return " ".join(text(v).split())


def tidy(v):
    """Trim spaces. Text typed in all capitals or all lower case gets Title Case; mixed case is left as typed."""
    s = squash(v)
    if s.islower() or s.isupper():
        s = " ".join(w if i and w in SMALL_WORDS else re.sub("[a-z]", lambda m: m[0].upper(), w, count=1)
                     for i, w in enumerate(s.lower().split()))
    return s


def tidy_size(v):
    """'m' -> 'M', 'QUEEN' -> 'Queen'. Sizes with digits ('50 x 50 cm') only lose extra spaces."""
    s = squash(v)
    return s.upper() if s.upper() in LETTER_SIZES else s if re.search(r"\d", s) else tidy(s)


def parse_price(v):
    """'$24.99', '24,99', 'USD 25', '1,250.00' or a number -> '24.99'. Missing, unreadable, 0 or below -> None."""
    if isinstance(v, bool) or v is None:
        return None
    s = repr(v) if isinstance(v, (int, float)) else re.sub(r"(?i)^(us\$|usd|\$)\s*|\s*usd$", "", squash(v))
    if re.fullmatch(r"\d+,\d{2}", s):  # decimal comma
        s = s.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d{1,2})?", s):  # thousands
        s = s.replace(",", "")
    return f"{Decimal(s):.2f}" if PLAIN_PRICE.fullmatch(s) and Decimal(s) > 0 else None


def slug(s):
    """Lower-case letters, digits and dashes ('Creme Mug, 2 pack' -> 'creme-mug-2-pack'), cut at a dash to HANDLE_MAX."""
    s = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
    s = s.strip("-")
    return s if len(s) <= HANDLE_MAX else s[:HANDLE_MAX + 1].rsplit("-", 1)[0][:HANDLE_MAX].strip("-")


def to_html(desc):
    """Each line becomes a paragraph. & < > are escaped, so supplier text can't break the page."""
    return "".join(f"<p>{html.escape(line, quote=False)}</p>" for line in desc.splitlines() if line)


def image_url(name, base):
    return name if re.match(r"(?i)https?://", name) else base + quote(name)


def read_sheet(path):
    """Rows of the first sheet as {field: value as typed, 'row': Excel row number}."""
    grid = list(load_workbook(path, data_only=True).worksheets[0].iter_rows(values_only=True))
    cols = {}
    for j, v in enumerate(grid[0] if grid else ()):
        if (f := COLUMNS.get(squash(v).lower())) and f not in cols:
            cols[f] = j
    need = (("Style code", "style"), ("Product name", "title"), ("Retail price", "price"))
    if missing := [h for h, f in need if f not in cols]:
        sys.exit(f"no {', '.join(missing)} column in the first row of {path.name}")
    return [{"row": r, **{f: row[j] if j < len(row) else None for f, j in cols.items()}}
            for r, row in enumerate(grid[1:], start=2)]


def tidy_row(raw):
    """One supplier row with tidy values, and what was changed in it."""
    w = raw.get("weight")
    t = {"row": raw["row"], "style": squash(raw.get("style")).upper(), "title": tidy(raw.get("title")),
         "description": "\n".join(filter(None, map(squash, text(raw.get("description")).splitlines()))),
         "brand": tidy(raw.get("brand")), "category": tidy(raw.get("category")), "size": tidy_size(raw.get("size")),
         "colour": tidy(raw.get("colour")), "sku": squash(raw.get("sku")).upper(),
         "price": parse_price(raw.get("price")), "price_raw": squash(raw.get("price")),
         "weight": repr(w) if isinstance(w, (int, float)) and not isinstance(w, bool) else squash(w),
         "image": tuple(filter(None, map(squash, re.split(r"[;,\n]", text(raw.get("image"))))))}
    fixes = [f"{LABEL[f]} `'{raw[f]}'` -> `'{t[f]}'`" for f in ("style", "title", "brand", "category", "size",
                                                                "colour", "sku")
             if isinstance(raw.get(f), str) and raw[f] != t[f]]
    if t["price"] and not PLAIN_PRICE.fullmatch(t["price_raw"]):
        fixes.append(f"price `'{raw['price']}'` -> {t['price']}")
    if t["weight"] and not re.fullmatch(r"\d+(\.\d+)?", t["weight"]):
        fixes.append(f"weight `'{t['weight']}'` can't be read, left blank")
        t["weight"] = ""
    if esc := [f"`{c}`" for c in "&<>" if c in t["description"]]:
        fixes.append(f"description: {' '.join(esc)} escaped for HTML")
    return t, fixes


def convert(raw_rows, image_base=IMAGE_BASE):
    """Returns (products, held, notes, changes). products: dicts ready for the CSV; held: (style, title, rows,
    question) for products kept out of the CSV; notes: (style, handle, row, note); changes: (row, what changed)."""
    changes, rows, seen = [], [], {}
    for raw in raw_rows:
        if not any(text(raw.get(f)).strip() for f in FIELDS):
            changes.append((raw["row"], "removed: blank row"))
            continue
        t, fixes = tidy_row(raw)
        key = tuple(t[f] for f in FIELDS)
        if key in seen:
            changes.append((t["row"], f"removed: exact duplicate of row {seen[key]}"))
            continue
        seen[key] = t["row"]
        changes += [(t["row"], fix) for fix in fixes]
        rows.append(t)
    groups = {}
    for t in rows:
        groups.setdefault(t["style"], []).append(t)
    show = lambda v: ", ".join(v) if isinstance(v, tuple) else v or "blank"  # noqa: E731
    products, held, notes, handles, skus = [], [], [], {}, {}
    for style, grp in groups.items():
        nums = [t["row"] for t in grp]
        info = {f: next((t[f] for t in grp if t[f]), "") for f in ("title", "description", "brand", "category")}
        opts = [(f, name) for f, name in OPTIONS if any(t[f] for t in grp)]
        problems = [] if style else ["These rows have no style code, so they can't be grouped into a product."]
        if not info["title"]:
            problems.append("No product name.")
        for f in ("title", "description", "brand", "category"):
            if len(vals := list(dict.fromkeys(t[f] for t in grp if t[f]))) > 1:
                problems.append(f"The rows disagree on the {LABEL[f]} ({' vs '.join(vals)}): which is right?")
        for f, name in opts:
            if blank := [str(t["row"]) for t in grp if not t[f]]:
                problems.append(f"{name} is blank on row {', '.join(blank)} but filled on the others: what is it?")
        first = {}
        for t in grp:
            k = tuple(t[f].casefold() for f, _ in opts)
            if k in first:
                a = first[k]
                diff = ", ".join(f"{LABEL[f]} ({show(a[f])} vs {show(t[f])})"
                                 for f in ("sku", "price", "weight", "image") if a[f] != t[f])
                problems.append(f"{' / '.join(t[f] for f, _ in opts) or 'The product'} is on rows {a['row']} and "
                                f"{t['row']} with a different {diff or 'description'}: which is right?")
            first.setdefault(k, t)
            if t["price"] is None:
                problems.append(f"Row {t['row']} has no price: what should it sell for?" if not t["price_raw"] else
                                f"Row {t['row']} has the price '{t['price_raw']}', which can't be used: what is it?")
        sku_list = [t["sku"] or "-".join([style] + [re.sub(r"[^A-Z0-9]", "", t[f].upper()) for f, _ in opts])
                    for t in grp]
        for s in dict.fromkeys(sku_list) if not problems else ():
            if len(where := skus.get(s, []) + [t["row"] for t, x in zip(grp, sku_list) if x == s]) > 1:
                problems.append(f"SKU {s} is on rows {', '.join(map(str, where))}: which variant keeps it?")
        if problems:
            held.append((style, info["title"], nums, " ".join(problems)))
            continue
        drafts = []
        if len(info["title"]) > LONG_TITLE:
            drafts.append(f"Title is {len(info['title'])} characters. It imports, but it is long for the product page "
                          f"and search results (Shopify's SEO title allows {LONG_TITLE}). Send a shorter title or "
                          "confirm this one; the handle comes from the title, so it gets shorter too.")
        photos, extra, used = {}, [], set()  # the photo shown on each variant's row; photos that need their own row
        for t in grp:
            for f in t["image"]:
                if f not in used:
                    used.add(f)
                    if t["row"] in photos:
                        extra.append((f, t))
                    else:
                        photos[t["row"]] = (f, t)
        position = {f: k for k, (f, _) in enumerate([photos[t["row"]] for t in grp if t["row"] in photos] + extra, 1)}
        if not position:
            drafts.append("No image: add a photo, then set it to Active.")
        base = slug(info["title"]) or slug(style)
        handle, n = base, 2
        while handle in handles:
            handle, n = f"{base}-{n}", n + 1
        if handle != base:
            notes.append((style, handle, nums[0], f"Same title as {handles[base]}, so the handle got -{n - 1}. "
                                                  f"Customers will see two products called '{info['title']}'."))
        handles[handle] = style
        for t, s in zip(grp, sku_list):
            skus[s] = [t["row"]]
            if not t["sku"]:
                changes.append((t["row"], f"SKU missing -> `{s}` (style code + option values)"))
            if opts and not t["image"]:
                notes.append((style, handle, t["row"], f"{' / '.join(t[f] for f, _ in opts)} has no image, so this "
                                                       "variant has no photo of its own."))
        alt = lambda t: f"{info['title']} - {t['colour'] or t['size']}" if t["colour"] or t["size"] else info["title"]  # noqa: E731
        photo = lambda f, t: (image_url(f, image_base), str(position[f]), alt(t))  # noqa: E731
        products.append({
            "style": style, "handle": handle, "title": info["title"], "description": to_html(info["description"]),
            "vendor": info["brand"], "type": info["category"], "status": "draft" if drafts else "active",
            "draft": " ".join(drafts), "rows": nums, "options": [name for _, name in opts], "images": len(position),
            "variants": [{"values": [t[f] for f, _ in opts], "sku": s, "price": t["price"], "weight": t["weight"],
                          "image": image_url(t["image"][0], image_base) if opts and t["image"] else "",
                          "photo": photo(*photos[t["row"]]) if t["row"] in photos else None}
                         for t, s in zip(grp, sku_list)],
            "extra": [photo(f, t) for f, t in extra]})
    return products, held, notes, changes


def csv_length(p):
    return len(p["variants"]) + len(p["extra"])


def csv_rows(p):
    """The first row carries the product fields. Then one row per variant (with the photo first seen on it) and one
    row per photo left over, each with the handle."""
    lines = [(v, v["photo"]) for v in p["variants"]] + [(None, img) for img in p["extra"]]
    for k, (v, img) in enumerate(lines):
        row = dict.fromkeys(HEADER, "")
        row["URL handle"] = p["handle"]
        if k == 0:
            row.update({"Title": p["title"], "Description": p["description"], "Vendor": p["vendor"], "Type": p["type"],
                        "Published on online store": "true", "Status": p["status"]})
            for i, name in enumerate(p["options"] or ["Title"], 1):
                row[f"Option{i} name"] = name
        if v:
            for i, value in enumerate(v["values"] or ["Default Title"], 1):
                row[f"Option{i} value"] = value
            row.update({"SKU": v["sku"], "Price": v["price"], "Charge tax": "true", "Requires shipping": "true",
                        "Fulfillment service": "manual", "Variant image URL": v["image"]})
            if v["weight"]:
                row.update({"Weight value (grams)": v["weight"], "Weight unit for display": "g"})
        if img:
            row.update(zip(IMAGE_COLS, img))
        yield [row[c] for c in HEADER]


def write_csv(products, path):
    with open(path, "w", encoding="utf-8", newline="") as f:  # UTF-8, no BOM, LF line ends
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for p in products:
            w.writerows(csv_rows(p))


def md_table(head, rows):
    if not rows:
        return "None.\n"
    cell = lambda v: text(v).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(map(cell, r)) + " |" for r in rows]) + "\n"


def read_md_table(md, heading):
    """The table under '## heading' in review.md as dicts ([] when the section says None.)."""
    part = md.split("\n## " + heading, 1)[1].split("\n## ", 1)[0]
    lines = [line for line in part.splitlines() if line.startswith("|")]
    split = lambda line: [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]  # noqa: E731
    return [dict(zip(split(lines[0]), split(line))) for line in lines[2:]] if lines else []


def write_review(path, source, n_rows, products, held, notes, changes, image_base):
    drafts = [p for p in products if p["status"] == "draft"]
    dups = sum(c.startswith("removed: exact duplicate") for _, c in changes)
    by_row = {}
    for r, c in sorted(changes, key=lambda rc: rc[0]):
        by_row.setdefault(r, []).append(c)
    rows = lambda nums: ", ".join(map(str, nums))  # noqa: E731
    md = [f"# Review: {source} -> shopify_products.csv", "",
          f"{n_rows} supplier rows, {dups} exact duplicate rows removed, {len(products) + len(held)} products. "
          f"{len(products)} products ({sum(len(p['variants']) for p in products)} variants, "
          f"{sum(map(csv_length, products))} CSV rows) are in `shopify_products.csv`: {len(products) - len(drafts)} "
          f"active and {len(drafts)} as drafts. {len(held)} are held back until you decide.", "",
          "## Decisions needed (held back, not in the CSV)", "",
          md_table(["Style", "Product", "Rows", "Question"], [(s, t, rows(n), q) for s, t, n, q in held]),
          "## Imported as draft (hidden until set to Active)", "",
          md_table(["Style", "Handle", "Rows", "Why"], [(p["style"], p["handle"], rows(p["rows"]), p["draft"])
                                                        for p in drafts]),
          "## Good to know", "",
          md_table(["Style", "Handle", "Row", "Note"], notes),
          "## Products in the CSV", "",
          md_table(["Style", "Handle", "Title", "Variants", "Images", "CSV rows", "Status"],
                   [(p["style"], p["handle"], p["title"], len(p["variants"]), p["images"], csv_length(p),
                     p["status"]) for p in products]),
          "## Every change, by supplier row", "",
          md_table(["Row", "Change"], [(r, "; ".join(c)) for r, c in by_row.items()]),
          "## Rules used", "",
          RULES.format(base=image_base, long=LONG_TITLE, handle=HANDLE_MAX)]
    path.write_text("\n".join(md), encoding="utf-8", newline="\n")


def run(src, out, image_base=IMAGE_BASE):
    raw = read_sheet(src)
    products, held, notes, changes = convert(raw, image_base)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(products, out / "shopify_products.csv")
    write_review(out / "review.md", src.name, len(raw), products, held, notes, changes, image_base)
    return products, held


def check_csv(path):
    """Read the written CSV back and assert Shopify's multi-row rules. Returns {handle: [rows as dicts]}."""
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw, "UTF-8 without a BOM, LF line ends"
    assert raw.split(b"\n", 1)[0].decode() == TEMPLATE_HEADER, "header differs from Shopify's sample CSV"
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))
    assert all(len(r) == len(HEADER) for r in rows)
    blocks = {}
    for r in rows[1:]:
        d = dict(zip(HEADER, r))
        assert d["URL handle"] not in blocks or list(blocks)[-1] == d["URL handle"], "a handle used by two products"
        blocks.setdefault(d["URL handle"], []).append(d)
    skus = []
    for h, block in blocks.items():
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", h), h
        first = block[0]
        assert all(first[c] for c in ("Title", "Description", "Vendor", "Type", "Status", "Option1 name")), h
        assert first["Status"] in ("active", "draft") and first["Published on online store"] == "true", h
        assert re.fullmatch(r"(<p>[^<>]+</p>)+", first["Description"]), h
        assert not re.search(r"&(?!amp;|lt;|gt;)", first["Description"]), (h, "unescaped &")
        for d in block[1:]:
            assert not any(d[c] for c in PRODUCT_COLS), (h, "later rows carry only variant and image fields")
        names = [first[f"Option{i} name"] for i in (1, 2, 3)]
        variants = [d for d in block if d["Option1 value"]]
        assert block[:len(variants)] == variants, (h, "variant rows first, then image-only rows")
        for d in block[len(variants):]:
            assert {c for c in HEADER if d[c]} <= {"URL handle", *IMAGE_COLS}, (h, "image-only row")
        for d in variants:
            assert all(bool(d[f"Option{i} value"]) == bool(n) for i, n in enumerate(names, 1)), (h, "option names")
            assert re.fullmatch(r"\d+\.\d{2}", d["Price"]) and Decimal(d["Price"]) > 0, (h, d["Price"])
            skus.append(d["SKU"])
        combos = [tuple(d[f"Option{i} value"] for i in (1, 2, 3)) for d in variants]
        assert len(set(combos)) == len(combos), (h, "a variant listed twice")
        assert names[0] != "Title" or combos == [("Default Title", "", "")], h
        images = [d["Product image URL"] for d in block if d["Product image URL"]]
        assert [d["Image position"] for d in block if d["Image position"]] == [str(k) for k in range(1, len(images) + 1)]
        assert {d["Variant image URL"] for d in variants} - {""} <= set(images), (h, "variant image not a product image")
    assert all(skus) and len(set(skus)) == len(skus), "SKUs must be filled and unique"
    return blocks


BRAND = "Wrenmoor Home"
SAMPLE_HEAD = ["Style code", "Product name", "Description", "Brand", "Category", "Size", "Colour", "SKU",
               "Retail price", "Weight (g)", "Image file"]
SAMPLE = [  # made-up supplier rows (Excel rows 2-41) for a fictional brand, typed with the usual problems
    ("AP-01", "Linen Apron", "Stonewashed European linen with two front pockets and an adjustable neck strap.\n"
     "One size fits most.", BRAND, "Kitchen", None, "Natural", "AP-01-NATURAL", "$32.00", 240, "apron-natural.jpg"),
    ("AP-01", "linen apron", None, BRAND, "kitchen", None, "charcoal", "AP-01-CHARCOAL", "32", 240, None),
    ("AP-01", " Linen Apron ", None, "wrenmoor home", "Kitchen", None, "SAGE", None, 32, 240, "apron-sage.jpg"),
    ("TB-02", "Canvas Tote Bag", 'Heavy 12 oz cotton canvas with a 15" laptop sleeve & an inner zip pocket.\n'
     "Straps are > 60 cm long, so it sits on the shoulder.", BRAND, "Bags", None, "Natural", "TB-02-NATURAL",
     "$24.99", 380, "tote-natural.jpg"),
    ("TB-02", "Canvas Tote Bag", None, BRAND, "Bags", None, "Navy", "tb-02-navy", "24.99", 380, "tote-navy.jpg"),
    ("TB-02", "Canvas Tote Bag", None, BRAND, "Bags", None, "Navy", "tb-02-navy", "24.99", 380, "tote-navy.jpg"),
    ("MG-03", "STONEWARE MUG", "Hand-glazed stoneware, 350 ml. Dishwasher & microwave safe.", "WRENMOOR HOME",
     "Kitchen", None, "Sage", "MG-03-SAGE", "24,99", 350, "mug-sage.jpg"),
    ("MG-03", "Stoneware Mug", None, BRAND, "Kitchen", None, "Sand", "MG-03-SAND", "24.99", 350, "mug-sand.jpg"),
    ("MG-03", "Stoneware Mug", None, BRAND, "Kitchen", None, "Slate", "MG-03-SLATE", "$24.99", 350, "mug-slate.jpg"),
    ("MG-03", "Stoneware Mug", None, BRAND, "Kitchen", None, "sage", "MG-03-SAGE", "26.50", 350, "mug-sage.jpg"),
    ("TT-04", "Linen Tea Towel", "Washed linen tea towel with a hanging loop, 50 x 70 cm.", BRAND, "Kitchen", None,
     None, "TT-04", "USD 15", 90, "tea-towel.jpg; tea-towel-detail.jpg"),
    ("CU-05", "Linen Cushion Cover", "Washed linen with a hidden zip. Pick an insert 5 cm bigger than the cover "
     "(45 cm cover -> 50 cm insert).", BRAND, "Living", "45 x 45 cm", "rust", "CU-05-45X45CM-RUST", "$38.00", 210,
     "cushion-rust.jpg"),
    ("CU-05", "Linen Cushion Cover", None, BRAND, "Living", "45 x 45 cm", "Oat", "CU-05-45X45CM-OAT", "38", 210,
     "cushion-oat.jpg"),
    ("CU-05", "linen cushion cover", None, BRAND, "Living", "50 x 50 cm", "RUST", "CU-05-50X50CM-RUST", "42.00", 260,
     "cushion-rust.jpg"),
    ("CU-05", "Linen Cushion Cover", None, BRAND, "Living", " 50 x 50 cm", "oat ", "CU-05-50X50CM-OAT", "$42", 260,
     "cushion-oat.jpg"),
    ("BT-06", "Waffle Bath Towel", "Quick-drying waffle cotton, 450 g/m\u00b2.", BRAND, "Bath", "hand", "White",
     "BT-06-HAND-WHITE", "18", 220, "towel-white.jpg"),
    ("BT-06", "waffle bath towel", None, BRAND, "Bath", "Hand", "Clay", "BT-06-HAND-CLAY", "18,00", 220,
     "towel-clay.jpg"),
    (" bt-06", "Waffle Bath Towel", None, BRAND, "Bath", "bath", "white", "BT-06-BATH-WHITE", "34", 520,
     "towel-white.jpg"),
    ("BT-06", "WAFFLE BATH TOWEL", None, BRAND, "Bath", "BATH", "Clay", None, "USD 34", 520, "towel-clay.jpg"),
    ("CD-07", "Beeswax Pillar Candle", "Pure beeswax with a cotton wick. Burns for about 40 hours.", BRAND, "Living",
     None, None, "CD-07", "$19.50", 410, "candle.jpg"),
    ("TH-08", "Merino Wool Throw Blanket - Soft Merino Wool Blend, 130 x 170 cm, Fringed Edges, Gift Boxed, Ideal "
     "for Sofa, Bed or Reading Nook", "A soft merino wool blend throw with fringed edges, 130 x 170 cm.", BRAND,
     "Living", None, None, "TH-08", 129, 1150, "throw.jpg"),
    ("PL-09", "Ceramic Planter", "Glazed stoneware with a drainage hole & a matching saucer.", BRAND, "Garden",
     "small", None, "PL-09-SMALL", "16", 600, "planter-small.jpg"),
    ("PL-09", "Ceramic Planter", None, BRAND, "Garden", "MEDIUM", None, "PL-09-MEDIUM", "22", 950,
     "planter-medium.jpg"),
    ("PL-09", "Ceramic Planter", None, BRAND, "garden", "Large", None, "PL-09-LARGE", "$29.00", 1600,
     "planter-large.jpg"),
    ("NP-10", "cotton napkins (set of 4)", "Four 45 x 45 cm napkins in a cotton & linen blend.", BRAND, "Kitchen",
     None, "Indigo", "NP-10-INDIGO", "USD 25", 180, "napkins-indigo.jpg"),
    ("NP-10", "Cotton Napkins (Set of 4)", None, BRAND, "Kitchen", None, "Rust", "NP-10-RUST", "25", 180,
     "napkins-rust.jpg"),
    ("OM-11", "Quilted Oven Mitt", "Quilted cotton with a heat-resistant lining.", "Wrenmoor Home ", "Kitchen", None,
     None, None, "USD 12.5", 120, "oven-mitt.jpg"),
    ("BB-12", "Woven Bread Basket", "Hand-woven seagrass basket with a removable linen liner.", BRAND, "Kitchen",
     None, None, "BB-12", "$36", 300, "bread-basket.jpg"),
    ("SB-13", "Serving Board", "Solid oak serving board, 40 x 20 cm. Oil it now & then to keep it looking new.",
     BRAND, "Kitchen", None, None, "SB-13", "$45.00", 900, "board-oak.jpg"),
    ("SB-14", "Serving Board", "Solid walnut serving board, 40 x 20 cm, with a juice groove.", BRAND, "Kitchen", None,
     None, "SB-14", "55", 950, "board-walnut.jpg"),
    ("CF-15", "Glass Carafe", "Mouth-blown glass carafe with a cup lid, 1 litre.", BRAND, "Kitchen", None, None,
     "CF-15", 28, 640, "carafe.jpg"),
    ("NB-16", "recycled paper notebook a5", "A5 notebook with 120 dot-grid pages of recycled paper.", BRAND,
     "Stationery", None, None, "NB-16", "9.50", 220, "notebook.jpg"),
    ("BS-17", "Linen Bedsheet Set", "Stonewashed European linen in a soft cr\u00e8me tone.\nSet: 1 flat sheet, "
     "1 fitted sheet & 2 pillowcases.", BRAND, "Bedroom", "Double", None, "BS-17-DOUBLE", "149", 2100,
     "bedsheet-set.jpg"),
    ("BS-17", "Linen Bedsheet Set", None, BRAND, "Bedroom", "Queen", None, "BS-17-QUEEN", "$169.00", 2400,
     "bedsheet-set.jpg"),
    ("BS-17", "Linen Bedsheet Set", None, BRAND, "Bedroom", "King", None, "BS-17-KING", "USD 189", 2700,
     "bedsheet-set.jpg"),
    ("BS-17", "Linen Bedsheet Set", None, BRAND, "Bedroom", "King", None, "BS-17-KING", "USD 189", 2700,
     "bedsheet-set.jpg"),
    ("PC-18", "Linen Pillowcase Pair", "Two linen pillowcases with an envelope closure.", BRAND, "Bedroom",
     "Standard", None, "PC-18-STANDARD", "39", 260, "pillowcases.jpg"),
    ("PC-18", "Linen Pillowcase Pair", None, BRAND, "Bedroom", "King", None, "PC-18-KING", "45", 320,
     "pillowcases.jpg"),
    ("TR-19", "Linen Table Runner", "Washed linen runner, 40 x 200 cm, with mitred corners.", BRAND, "Kitchen", None,
     None, "TR-19", "$27.00", 230, None),
    ("DM-20", "Jute Doormat", "Hand-woven jute doormat, 45 x 75 cm, for indoor use.", BRAND, "Garden", None, None,
     "DM-20", None, 1800, "doormat.jpg"),
]


def make_sample(path):
    """The made-up supplier sheet: 20 products of a fictional brand in 40 rows. Empty author fields."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Products"
    ws.append(SAMPLE_HEAD)
    for row in SAMPLE:
        ws.append(list(row))
    for c in ws[1]:
        c.font = Font(bold=True)
    for col, width in zip("ABCDEFGHIJK", (11, 34, 60, 16, 11, 12, 10, 21, 12, 11, 34)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    wb.properties.creator = wb.properties.lastModifiedBy = ""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def selftest():
    assert len(HEADER) == len(set(HEADER)) == 61
    assert [parse_price(v) for v in ("$24.99", "24,99", "USD 25", "1,250.00", 32, 12.5, " 9.5 ", "25 USD")] == \
        ["24.99", "24.99", "25.00", "1250.00", "32.00", "12.50", "9.50", "25.00"]
    assert [parse_price(v) for v in (None, "", "n/a", "EUR 20", "0", "-5", "24.999", "2,4", True)] == [None] * 9
    assert tidy("  linen  APRON ") == "linen APRON" and tidy("WAFFLE BATH TOWEL") == "Waffle Bath Towel"
    assert tidy("cotton napkins (set of 4)") == "Cotton Napkins (Set of 4)" and tidy("a5 notebook") == "A5 Notebook"
    assert tidy_size(" xl") == "XL" and tidy_size("50  x 50 cm") == "50 x 50 cm" and tidy_size("QUEEN") == "Queen"
    assert slug("Cr\u00e8me Caf\u00e9: 2 Mugs!") == "creme-cafe-2-mugs" and len(slug("linen " * 30)) <= HANDLE_MAX
    assert to_html('15" & <b>\nok') == '<p>15" &amp; &lt;b&gt;</p><p>ok</p>'
    guards = [dict(row=2, style="X-1", title="A", size="S", sku="X", price="10"),
              dict(row=3, style="X-1", title="A", size=None, sku="X2", price="10"),  # option blank on one row
              dict(row=4, style="Y-2", title="B", sku="Y", price="call us"),  # price can't be read
              dict(row=5, style="Z-3", title="C", sku="Q", price="5", image="c.jpg"),
              dict(row=6, style="W-4", title="D", sku="Q", price="5", image="d.jpg"),  # SKU already used by Z-3
              dict(row=7, style="V-5", title="E", sku="V", price="5"), dict(row=8, style="V-5", title="F", price="5")]
    products, held, _, _ = convert(guards)
    assert [p["style"] for p in products] == ["Z-3"] and [s for s, *_ in held] == ["X-1", "Y-2", "W-4", "V-5"], held
    assert "Size is blank on row 3" in held[0][3] and "'call us'" in held[1][3] and "SKU Q is on rows 5, 6" in held[2][3]
    assert "disagree on the product name (E vs F)" in held[3][3]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "supplier_products.xlsx"
        make_sample(src)
        with zipfile.ZipFile(src) as z:
            core = z.read("docProps/core.xml").decode()
        assert not re.search(r"<(dc:creator|cp:lastModifiedBy)>[^<]", core), "author fields must be empty"
        run(src, tmp)
        blocks = check_csv(tmp / "shopify_products.csv")
        md = (tmp / "review.md").read_text(encoding="utf-8")
        listed = read_md_table(md, "Products in the CSV")
        held = read_md_table(md, "Decisions needed")
        drafts = read_md_table(md, "Imported as draft")
        # The review and the CSV agree: same products in the same order, same status and row counts
        assert [r["Handle"] for r in listed] == list(blocks)
        for r in listed:
            b = blocks[r["Handle"]]
            assert (r["Status"], int(r["CSV rows"])) == (b[0]["Status"], len(b)), r
            assert int(r["Variants"]) == sum(1 for d in b if d["Option1 value"]), r
        assert {r["Handle"] for r in drafts} == {h for h, b in blocks.items() if b[0]["Status"] == "draft"}
        assert {r["Handle"] for r in drafts} == {"linen-table-runner", "merino-wool-throw-blanket-soft-merino-wool-blend-130-x-170"}
        # Held products are out of the CSV, and every style in the sheet is either in the CSV or held
        held_styles = {r["Style"] for r in held}
        assert held_styles == {"MG-03", "DM-20"} and not held_styles & {r["Style"] for r in listed}
        assert held_styles | {r["Style"] for r in listed} == {row[0].strip().upper() for row in SAMPLE}
        assert not {r["Product"] for r in held} & {b[0]["Title"] for b in blocks.values()}
        assert not any(d["SKU"].startswith(("MG-03", "DM-20")) for b in blocks.values() for d in b)
        assert "24.99 vs 26.50" in md and "Row 41 has no price" in md
        # 40 rows - 2 exact duplicates - 5 rows of held products, + 1 image-only row for the tea towel's second photo
        assert sum(map(len, blocks.values())) == 40 - 2 - 5 + 1 == 34 and len(blocks) == 18
        assert "| 7 | removed: exact duplicate of row 6 |" in md and "| 37 | removed: exact duplicate of row 36 |" in md
        towel = blocks["waffle-bath-towel"]
        assert (towel[0]["Option1 name"], towel[0]["Option2 name"]) == ("Size", "Color")
        assert [(d["Option1 value"], d["Option2 value"], d["SKU"], d["Price"]) for d in towel] == [
            ("Hand", "White", "BT-06-HAND-WHITE", "18.00"), ("Hand", "Clay", "BT-06-HAND-CLAY", "18.00"),
            ("Bath", "White", "BT-06-BATH-WHITE", "34.00"), ("Bath", "Clay", "BT-06-BATH-CLAY", "34.00")]
        assert blocks["canvas-tote-bag"][0]["Description"] == (
            '<p>Heavy 12 oz cotton canvas with a 15" laptop sleeve &amp; an inner zip pocket.</p>'
            "<p>Straps are &gt; 60 cm long, so it sits on the shoulder.</p>")
        assert [d["SKU"] for d in blocks["canvas-tote-bag"]] == ["TB-02-NATURAL", "TB-02-NAVY"]
        tea = blocks["linen-tea-towel"]
        assert tea[0]["Price"] == "15.00" and tea[1]["Image position"] == "2" and not tea[1]["SKU"]
        apron = blocks["linen-apron"]  # Charcoal has no photo, so the Sage photo stays on the Sage row
        assert [(d["Option1 value"], d["Image position"]) for d in apron] == [("Natural", "1"), ("Charcoal", ""), ("Sage", "2")]
        assert apron[2]["SKU"] == "AP-01-SAGE" and blocks["quilted-oven-mitt"][0]["SKU"] == "OM-11"
        assert blocks["quilted-oven-mitt"][0]["Price"] == "12.50" and blocks["cotton-napkins-set-of-4"][0]["Price"] == "25.00"
        assert blocks["cotton-napkins-set-of-4"][0]["Title"] == "Cotton Napkins (Set of 4)"
        assert "serving-board" in blocks and "serving-board-2" in blocks
        assert not blocks["linen-table-runner"][0]["Product image URL"]
        assert all(d["Product image URL"].startswith(IMAGE_BASE) for b in blocks.values() for d in b if d["Product image URL"])
        for name in ("shopify_products.csv", "review.md"):  # the files in output/ are what the script writes
            if (HERE / "output" / name).exists():
                assert (HERE / "output" / name).read_bytes() == (tmp / name).read_bytes(), f"output/{name} is out of date"
    print("selftest ok: 61-column header, 18 products in 34 rows, 2 held, 2 drafts, the review matches the CSV")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("xlsx", nargs="?", type=Path, default=HERE / "input" / "supplier_products.xlsx")
    ap.add_argument("-o", "--out", type=Path, default=HERE / "output", help="folder for the CSV and review.md")
    ap.add_argument("--image-base", default=IMAGE_BASE, help="URL the image file names are appended to")
    ap.add_argument("--make-sample", metavar="XLSX", type=Path, help="write the made-up supplier sheet")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.make_sample:
        make_sample(a.make_sample)
        return print("wrote", a.make_sample.name)
    products, held = run(a.xlsx, a.out, a.image_base.rstrip("/") + "/")
    drafts = sum(p["status"] == "draft" for p in products)
    print(f"{len(products)} products in {sum(map(csv_length, products))} rows -> shopify_products.csv; "
          f"{len(held)} held for a decision, {drafts} drafts -> review.md")


if __name__ == "__main__":
    main()
