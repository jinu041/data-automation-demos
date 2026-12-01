# Supplier sheet to Shopify product CSV (Python)

`shopify_csv.py` turns a messy supplier product sheet into a CSV that Shopify imports in the admin (**Products > Import**), plus a review file. The client imports the file themselves, so nobody needs to log in to their store. Case, spaces and prices are tidied, duplicate rows are dropped, variants are grouped under one product, and handles and SKUs are made unique. Anything the script can't decide for sure (two prices for one variant, a missing price) is held back as a question for the client instead of being guessed.

## What it shows

`input/supplier_products.xlsx` is a made-up supplier sheet: 20 products of a fictional brand, Wrenmoor Home, in 40 rows. It has the usual problems: case and spaces typed every which way, two rows pasted twice, prices typed as `$24.99`, `24,99` and `USD 25`, missing SKUs, a colour listed twice at two prices, missing photos, `&`, `>` and quotes in descriptions, a 128-character title and a product with no price.

The towel's four rows, as the supplier typed them:

| Row | Style code | Product name | Size | Colour | SKU | Retail price |
|---|---|---|---|---|---|---|
| 17 | `BT-06` | `Waffle Bath Towel` | `hand` | `White` | `BT-06-HAND-WHITE` | `18` |
| 18 | `BT-06` | `waffle bath towel` | `Hand` | `Clay` | `BT-06-HAND-CLAY` | `18,00` |
| 19 | ` bt-06` | `Waffle Bath Towel` | `bath` | `white` | `BT-06-BATH-WHITE` | `34` |
| 20 | `BT-06` | `WAFFLE BATH TOWEL` | `BATH` | `Clay` | *(empty)* | `USD 34` |

The same product in `output/shopify_products.csv` (9 of the 61 columns):

| Title | URL handle | Option1 name | Option1 value | Option2 name | Option2 value | SKU | Price | Image position |
|---|---|---|---|---|---|---|---|---|
| Waffle Bath Towel | waffle-bath-towel | Size | Hand | Color | White | BT-06-HAND-WHITE | 18.00 | 1 |
| | waffle-bath-towel | | Hand | | Clay | BT-06-HAND-CLAY | 18.00 | 2 |
| | waffle-bath-towel | | Bath | | White | BT-06-BATH-WHITE | 34.00 | |
| | waffle-bath-towel | | Bath | | Clay | BT-06-BATH-CLAY | 34.00 | |

The first row of a product carries the product fields (title, description, vendor, type, status, option names). The rows under it carry only the handle plus variant and image fields, as in Shopify's sample file. The missing SKU follows the supplier's own pattern (style code + option values), and the review lists it as a change.

The whole sheet gives 18 products in 34 rows. [`output/review.md`](output/review.md) holds back 2 products with a question each (the mug's Sage colour at 24.99 and at 26.50, the doormat with no price). It imports 2 as drafts (the long title, the runner with no photo), notes 2 things to check and lists every change by supplier row.

## How the client imports it

1. In the Shopify admin, go to **Products** and click **Import**.
2. Click **Add file** and choose `shopify_products.csv`. For a first import, leave **Overwrite products with matching handles** off.
3. Click **Upload and continue**, look over the summary and click **Import products**. Shopify sends a confirmation email.

Drafts stay hidden from customers until someone sets them to Active.

## Run it

```
uv run --with openpyxl python shopify_csv.py
uv run --with openpyxl python shopify_csv.py --make-sample input/supplier_products.xlsx
uv run --with openpyxl python shopify_csv.py --selftest
```

The first line reads `input/supplier_products.xlsx` and writes both files to `output/`. `--image-base` sets the address the image file names are added to. Other supplier headers go in `COLUMNS` at the top of the script.

## What the script checks

`--selftest` builds the sample sheet in a temporary folder, converts it, reads the CSV back and checks:

- the header is the 61 columns of Shopify's sample file in the same order, saved as UTF-8 without a BOM and with LF line ends
- handles are unique and URL-safe, and SKUs are filled and unique
- every variant row has a price like `24.99`, above zero
- option names are on the first row only, every variant has a value for each option, and no variant is listed twice
- the first row of each product has the product fields and later rows only variant and image fields; photo-only rows come last and image positions run 1, 2, 3
- descriptions are HTML paragraphs with `&`, `<` and `>` escaped
- the row count: 40 rows, minus 2 duplicates and the 5 rows of held products, plus 1 photo-only row, is 34
- the review and the CSV agree: held products are not in the CSV, drafts are drafts, and every product in the sheet is in one or the other

It also tests the price, case, size and handle rules on edge cases, the hold rules that the sample doesn't trigger (an option blank on one row, a price like "call us", a SKU used twice, rows that disagree on the name), and checks that the sheet stores no author name and that the files in `output/` are exactly what the script writes.

## Format source

The header and the multi-row layout follow Shopify's help page [Using CSV files to import and export products](https://help.shopify.com/en/manual/products/import-export/using-csv) and the [sample product CSV](https://help.shopify.com/cdn/shopifycloud/product-knowledge/production/csv/product_template.csv) it links to, checked on 2 December 2026.

## Limits

- Not imported into a live Shopify store (no store access). The format was checked against the official template only.
- The image URLs are placeholders on example.com. A real import needs real image URLs, for example files uploaded to Shopify Files or the client's CDN (`--image-base`). Shopify downloads each image during the import.
- Product category, tags, barcodes and stock are left empty for Shopify's defaults.

## How this was made

Built with help from Claude (AI); the output was checked by the script's tests. The brand, products, prices and SKUs are made up.
