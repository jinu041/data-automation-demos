# Cart to PDF quote for WooCommerce (PHP)

![A quote made from the cart, with the fields above the paper](screenshots/quote-page.png)

`cart-quote.php` is a small WooCommerce plugin. It puts a "Get a PDF quote" button on the cart page. The button opens a quote with the shop's address, a date and everything in the cart. **Save as PDF** gives the quote a number, stores it in the shop and opens the browser's own print window. That window makes the PDF.

The whole plugin is one PHP file. It has no library and no build step, and it loads nothing from another site.

The shop, Wednesday Fern, its products and its customers are made up.

| File | What it is |
|---|---|
| [`cart-quote.php`](cart-quote.php) | The plugin |
| [`sample/quote-Q-1004.pdf`](sample/quote-Q-1004.pdf) | A quote with line prices, a discount and a note |
| [`sample/quote-Q-1005.pdf`](sample/quote-Q-1005.pdf) | The same cart, grouped by category, with the line prices hidden and space for a signature |
| `screenshots/` | [The cart page](screenshots/cart-button.png), the quote page [on a computer](screenshots/quote-page.png) and [on a phone](screenshots/phone.png), [the PDF](screenshots/quote-pdf.png), [the list of quotes](screenshots/quotes-list.png) and [the settings](screenshots/settings.png) |
| `test/` | The checks, and the throwaway shop they run in |

## What it does

- The button stands under the checkout button, with the Cart block and with the older `[woocommerce_cart]` page. It is not there when the cart is empty.
- On the quote page you can type a customer name, a company and a reference. They show in the paper at once. An empty field leaves no empty line.
- Shop staff can also take off a discount and add a note.
- **Hide line prices** hides the price columns and every sum except the total. An amount inside a product's name or options stays.
- When the cart needs shipping but has no rate for it yet, "Shipping: Not included" stands right above the total, also with the line prices hidden.
- The browser offers the number and the customer as the file name, for example `Quote Q-1004 Fernhill Studio`. Pressing **Save as PDF** again without a change keeps the number and stores nothing new.
- On paper (A4 or Letter) every page has a page number and every page with items has the table header. An item or the sums are never split over two pages, unless one is longer than a page. The browser's own lines with the date and the web address stay off the paper.

Stored quotes are under **WooCommerce > Quotes**. A click opens the quote as it was made, even if a price, a category or the terms have changed since. It can be printed again.

![The list of quotes in the dashboard](screenshots/quotes-list.png)

Two settings change the paper: the items can stand in groups by product category, and there can be space for a signature at the end. This is the same cart with both, and with the line prices hidden:

![A quote grouped by category, without line prices, with space for a signature](screenshots/quote-grouped.png)

## Install

It needs WooCommerce 9.9, WordPress 6.8 and PHP 7.4, or newer.

1. Put `cart-quote.php` in a folder named `cart-quote` and zip the folder.
2. In the dashboard, go to **Plugins > Add Plugin** (**Add New** in some versions) and click **Upload Plugin**.
3. Choose the zip, click **Install Now**, then **Activate Plugin**.

Or copy the single file to `wp-content/plugins/` and activate it on the Plugins page.

## Settings

They are under **WooCommerce > Settings > Quotes**.

| Setting | At first |
|---|---|
| Who can make quotes: everyone, logged-in users or shop staff only | Everyone |
| Number prefix | `Q-` |
| Next number | 1001 |
| Valid for how many days (0 leaves the line out) | 14 |
| Extra lines under the address, such as phone and tax number | Empty |
| Group the items by category | Off |
| Terms text | Empty |
| Space for a signature | Off |
| Button text | Get a PDF quote |
| Accent colour | `#24594a` |

The address comes from **WooCommerce > Settings > General** and the logo from the theme. Without a logo the paper shows the shop's name.

## Who can do what

- The server works out every amount from the shop's own cart. From the browser it takes only the texts, the choice to hide line prices and, from shop staff, the discount. A discount cannot go below zero or above the total.
- Shop staff are the people who can manage WooCommerce: administrators and shop managers. Only they can give a discount, add a note or open a stored quote.
- Two people who save at the same moment get two different numbers.
- The cart and the orders are never changed.
- When the plugin is deleted, its settings go and the stored quotes stay.

## When a free plugin is enough

[Cart PDF for WooCommerce](https://wordpress.org/plugins/wc-cart-pdf/) already gives a plain PDF of the cart with logo, number and customer details. It makes the file on the server and can e-mail a copy to the shop, which this sample does not do.

Its readme, read on 26 December 2026, names no grouping by category, no hidden line prices and no space for a signature. Those mean changing its template. This sample is for shops that need such rules.

## Check it

```
node test/check.cjs
```

It needs Node, Playwright, Microsoft Edge and `pdftotext`. Each part starts a new shop in WordPress Playground, which runs WordPress inside the browser page, so nothing is installed and no real shop is touched. It prints one PASS or FAIL line per check. Allow about six minutes for the whole run.

## What was tested

On 26 December 2026, in headless Edge on Windows. All 541 checks passed:

| Shop | Versions | Checks |
|---|---|---|
| Default theme, Cart block, 1280 x 900 | WooCommerce 11.4.1, WordPress 7.2, PHP 8.3.38 | 144 |
| Default theme, Cart block, 390 x 844 with touch | WooCommerce 11.4.1, WordPress 7.2, PHP 8.3.38 | 127 |
| Storefront theme, `[woocommerce_cart]` page, 1280 x 900 | WooCommerce 11.4.1, WordPress 7.2, PHP 8.3.38 | 126 |
| Default theme, Cart block, older versions, 1280 x 900 | WooCommerce 9.9.5, WordPress 6.8.13, PHP 7.4.33 | 144 |

They cover:

- the button and the quote page for a visitor, a customer and an administrator with each choice of who can make quotes, and with an empty cart
- every row of the paper against the cart's own numbers, to the cent, with a variation, a coupon, a fee, shipping, one tax, two taxes, and prices with and without tax in them
- a staff discount with tax inside the prices and with tax on top of them, and a cart that needs shipping but has no rate
- two things that other plugins do, imitated in the test shop: an old price shown struck through, and a shop closed to visitors, who must not get the quote page either
- a discount, a note, a total and a price posted by hand as a visitor and as a customer, saving without a valid security token, and twelve addresses where they could look for a stored quote
- two and ten quotes saved together, and a counter that is set back or missing
- the PDF of a cart with 40 items on A4 and on Letter, and the A4 one again with the browser's own header and footer lines switched on
- PDFs with the table or the sums at 26 different heights, to look for a category heading or a signature that stands alone, and for sums or a signature split over two pages
- no sideways scrolling, no console errors and no PHP notices from the plugin

Uploading the zip, uploading it again over the first one, and activating the single file each worked once in WordPress 7.2.

Not tested: Safari, Firefox, real phones, real printers, screen readers, a live shop, MySQL (the test shop keeps its data in SQLite), page caches, a network of several sites, other plugins, currencies other than the US dollar, and languages other than English.

## Limits

- The PDF is made in the visitor's browser. The shop keeps the quote, not the PDF file, and nothing is sent by e-mail.
- A quote does not turn into an order.
- When "Everyone" may make quotes, any visitor with a filled cart can add to the list. Choose "Logged-in users" if that is a worry.
- Stored quotes hold customer names. Delete old ones from the list. They are not part of WordPress's own export and erase tools for personal data.
- A staff discount comes off the total. A tax inside the prices gets smaller by the same share. A tax on top of the prices stays as it was, and the paper says "Discount (after tax)".
- Tax and shipping are the cart's own, worked out for the address that is entered there. For a customer somewhere else, change that address first.
- With several taxes and a fee or shipping, the older cart page can show its single tax line one cent differently. The quote uses the amount that an order would get.
- An old quote keeps its texts and amounts, but it always shows today's logo, accent colour, date format and site language.
- Products without a category stand under the name of the shop's default category, such as "Uncategorized".
- The quote page needs a browser from 2024 or later. The page numbers need Chrome or Edge from late 2024. In another browser the date and the web address can appear on the paper: switch off headers and footers in its print window.
- All texts can be translated, but no translation is included.

The plugin is under GPL-2.0-or-later, like WordPress.

## How this was made

Built with help from Claude (AI); the output was checked by the tests above. The shop, its products, prices and customers are made up.
