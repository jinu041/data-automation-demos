# Review: supplier_products.xlsx -> shopify_products.csv

40 supplier rows, 2 exact duplicate rows removed, 20 products. 18 products (33 variants, 34 CSV rows) are in `shopify_products.csv`: 16 active and 2 as drafts. 2 are held back until you decide.

## Decisions needed (held back, not in the CSV)

| Style | Product | Rows | Question |
|---|---|---|---|
| MG-03 | Stoneware Mug | 8, 9, 10, 11 | Sage is on rows 8 and 11 with a different price (24.99 vs 26.50): which is right? |
| DM-20 | Jute Doormat | 41 | Row 41 has no price: what should it sell for? |

## Imported as draft (hidden until set to Active)

| Style | Handle | Rows | Why |
|---|---|---|---|
| TH-08 | merino-wool-throw-blanket-soft-merino-wool-blend-130-x-170 | 22 | Title is 128 characters. It imports, but it is long for the product page and search results (Shopify's SEO title allows 70). Send a shorter title or confirm this one; the handle comes from the title, so it gets shorter too. |
| TR-19 | linen-table-runner | 40 | No image: add a photo, then set it to Active. |

## Good to know

| Style | Handle | Row | Note |
|---|---|---|---|
| AP-01 | linen-apron | 3 | Charcoal has no image, so this variant has no photo of its own. |
| SB-14 | serving-board-2 | 31 | Same title as SB-13, so the handle got -2. Customers will see two products called 'Serving Board'. |

## Products in the CSV

| Style | Handle | Title | Variants | Images | CSV rows | Status |
|---|---|---|---|---|---|---|
| AP-01 | linen-apron | Linen Apron | 3 | 2 | 3 | active |
| TB-02 | canvas-tote-bag | Canvas Tote Bag | 2 | 2 | 2 | active |
| TT-04 | linen-tea-towel | Linen Tea Towel | 1 | 2 | 2 | active |
| CU-05 | linen-cushion-cover | Linen Cushion Cover | 4 | 2 | 4 | active |
| BT-06 | waffle-bath-towel | Waffle Bath Towel | 4 | 2 | 4 | active |
| CD-07 | beeswax-pillar-candle | Beeswax Pillar Candle | 1 | 1 | 1 | active |
| TH-08 | merino-wool-throw-blanket-soft-merino-wool-blend-130-x-170 | Merino Wool Throw Blanket - Soft Merino Wool Blend, 130 x 170 cm, Fringed Edges, Gift Boxed, Ideal for Sofa, Bed or Reading Nook | 1 | 1 | 1 | draft |
| PL-09 | ceramic-planter | Ceramic Planter | 3 | 3 | 3 | active |
| NP-10 | cotton-napkins-set-of-4 | Cotton Napkins (Set of 4) | 2 | 2 | 2 | active |
| OM-11 | quilted-oven-mitt | Quilted Oven Mitt | 1 | 1 | 1 | active |
| BB-12 | woven-bread-basket | Woven Bread Basket | 1 | 1 | 1 | active |
| SB-13 | serving-board | Serving Board | 1 | 1 | 1 | active |
| SB-14 | serving-board-2 | Serving Board | 1 | 1 | 1 | active |
| CF-15 | glass-carafe | Glass Carafe | 1 | 1 | 1 | active |
| NB-16 | recycled-paper-notebook-a5 | Recycled Paper Notebook A5 | 1 | 1 | 1 | active |
| BS-17 | linen-bedsheet-set | Linen Bedsheet Set | 3 | 1 | 3 | active |
| PC-18 | linen-pillowcase-pair | Linen Pillowcase Pair | 2 | 1 | 2 | active |
| TR-19 | linen-table-runner | Linen Table Runner | 1 | 0 | 1 | draft |

## Every change, by supplier row

| Row | Change |
|---|---|
| 2 | price `'$32.00'` -> 32.00 |
| 3 | product name `'linen apron'` -> `'Linen Apron'`; category `'kitchen'` -> `'Kitchen'`; colour `'charcoal'` -> `'Charcoal'` |
| 4 | product name `' Linen Apron '` -> `'Linen Apron'`; brand `'wrenmoor home'` -> `'Wrenmoor Home'`; colour `'SAGE'` -> `'Sage'`; SKU missing -> `AP-01-SAGE` (style code + option values) |
| 5 | price `'$24.99'` -> 24.99; description: `&` `>` escaped for HTML |
| 6 | SKU `'tb-02-navy'` -> `'TB-02-NAVY'` |
| 7 | removed: exact duplicate of row 6 |
| 8 | product name `'STONEWARE MUG'` -> `'Stoneware Mug'`; brand `'WRENMOOR HOME'` -> `'Wrenmoor Home'`; price `'24,99'` -> 24.99; description: `&` escaped for HTML |
| 10 | price `'$24.99'` -> 24.99 |
| 11 | colour `'sage'` -> `'Sage'` |
| 12 | price `'USD 15'` -> 15.00 |
| 13 | colour `'rust'` -> `'Rust'`; price `'$38.00'` -> 38.00; description: `>` escaped for HTML |
| 15 | product name `'linen cushion cover'` -> `'Linen Cushion Cover'`; colour `'RUST'` -> `'Rust'` |
| 16 | size `' 50 x 50 cm'` -> `'50 x 50 cm'`; colour `'oat '` -> `'Oat'`; price `'$42'` -> 42.00 |
| 17 | size `'hand'` -> `'Hand'` |
| 18 | product name `'waffle bath towel'` -> `'Waffle Bath Towel'`; price `'18,00'` -> 18.00 |
| 19 | style code `' bt-06'` -> `'BT-06'`; size `'bath'` -> `'Bath'`; colour `'white'` -> `'White'` |
| 20 | product name `'WAFFLE BATH TOWEL'` -> `'Waffle Bath Towel'`; size `'BATH'` -> `'Bath'`; price `'USD 34'` -> 34.00; SKU missing -> `BT-06-BATH-CLAY` (style code + option values) |
| 21 | price `'$19.50'` -> 19.50 |
| 23 | size `'small'` -> `'Small'`; description: `&` escaped for HTML |
| 24 | size `'MEDIUM'` -> `'Medium'` |
| 25 | category `'garden'` -> `'Garden'`; price `'$29.00'` -> 29.00 |
| 26 | product name `'cotton napkins (set of 4)'` -> `'Cotton Napkins (Set of 4)'`; price `'USD 25'` -> 25.00; description: `&` escaped for HTML |
| 28 | brand `'Wrenmoor Home '` -> `'Wrenmoor Home'`; price `'USD 12.5'` -> 12.50; SKU missing -> `OM-11` (style code + option values) |
| 29 | price `'$36'` -> 36.00 |
| 30 | price `'$45.00'` -> 45.00; description: `&` escaped for HTML |
| 33 | product name `'recycled paper notebook a5'` -> `'Recycled Paper Notebook A5'` |
| 34 | description: `&` escaped for HTML |
| 35 | price `'$169.00'` -> 169.00 |
| 36 | price `'USD 189'` -> 189.00 |
| 37 | removed: exact duplicate of row 36 |
| 40 | price `'$27.00'` -> 27.00 |

## Rules used

- Text: spaces trimmed. Text typed in all capitals or all lower case gets Title Case (mixed case is left as typed), and letter sizes (S, M, XL) are in capitals.
- Prices: `$`, `US$` and `USD` are removed. A comma before exactly two digits is a decimal comma (`24,99` -> 24.99) and a comma before three digits separates thousands. A missing price, 0, or anything else that can't be read holds the product back.
- Duplicates: a row that matches an earlier row in every column after this tidying is removed.
- Products: rows are grouped by style code. Size is option 1 and Colour is option 2 (named `Color`). A product with neither has one variant (Option1 name `Title`, value `Default Title`).
- SKUs: in capitals. A missing SKU is the style code plus the option values, letters and digits only (`AP-01-SAGE`), the pattern of the supplier's own SKUs.
- Handles: made from the title with lower-case letters, digits and dashes, at most 60 characters. A handle already taken gets `-2`.
- Descriptions: each line becomes an HTML paragraph, with `&`, `<` and `>` escaped.
- Images: each file name is appended to `https://example.com/images/`, a stand-in for wherever the photos are uploaded. A photo goes on the row of the variant it is first listed with, a second photo in the same cell gets a row of its own, and positions follow the rows. On products with options, the row's photo is also that variant's image.
- Drafts: products with no image, or with a title over 70 characters (Shopify's SEO title limit).
- Held back: a missing or unreadable price, two rows for the same variant with different values, rows that disagree on the name, description, brand or category, an option filled on some rows only, or a SKU used twice.
- Left empty, so Shopify uses its defaults: product category, tags, barcodes, compare-at price, cost and stock (not tracked).
