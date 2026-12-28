# Data and automation demos

Small, tested demos: spreadsheets that do the math, a Power BI report, plus Python, JavaScript, C++ and Java tools that clean, convert, collect and serve data. Sample data is made up, except the public ECB exchange rates, the book titles from a public scraping practice site and the public-domain story in the ebook demo.

| Demo | What it shows |
|---|---|
| [lead-tracker](lead-tracker) | Lead tracker for a small service business: follow-up flags, Google Calendar reminder links and a dashboard (Excel + Google Sheets, formulas only) |
| [pdf-tables-to-excel](pdf-tables-to-excel) | Python: PDF tables to one clean Excel sheet, with the totals checked against the source |
| [scan-to-word](scan-to-word) | Scanned PDF to editable Word: a made-up scanned price list rebuilt with Word styles, a real table, a numbered list and page fields, with the raw OCR's 15 misread words listed and the Word text checked word for word against the source |
| [fx-daily-report](fx-daily-report) | Python: daily report from a public API (ECB exchange rates) straight to a formatted Excel workbook with a chart |
| [merge-excel-files](merge-excel-files) | Python: merges Excel and CSV exports with different layouts into one workbook, with a Summary in formulas and a Log of every row left out |
| [clean-messy-sheet](clean-messy-sheet) | Python: turns a hand-typed sales sheet (merged cells, dates typed six ways, subtotals, duplicates) into one flat table, with a Check sheet for anything it won't guess and a Log of every change |
| [web-scraper-to-excel](web-scraper-to-excel) | Python: polite scraper (robots.txt, delay, retries) that turns 50 pages of a practice site into CSV and Excel, checked against the site's own total |
| [file-organizer](file-organizer) | Python, standard library only: sorts a messy folder by type and month, sets duplicates aside and undoes everything from a log |
| [apps-script-sheet-cleanup](apps-script-sheet-cleanup) | JavaScript (Google Apps Script): one-click cleanup of a pasted Google Sheet, an Issues list and a daily summary e-mail, tested in Node |
| [cpp-csv-summary](cpp-csv-summary) | C++17: command-line tool that groups and totals CSV data, handles quoted fields and reports bad rows by line number |
| [java-inventory-api](java-inventory-api) | Java: small inventory REST API with the JDK only, input validation, exact money math and HTTP tests |
| [korean-aso-sample](korean-aso-sample) | Korean App Store and Google Play listing for a fictional app, with every field checked against the store limits and an English back-translation |
| [korean-l10n-qa](korean-l10n-qa) | Python, standard library only: checks an English → Korean string table for placeholders, Korean particle traps, glossary terms, consistency, numbers and UI length limits |
| [ebook-epub-demo](ebook-epub-demo) | Reflowable EPUB 3 for Kindle from a public-domain short story (Poe, 1843): clickable table of contents, title and closing artwork that scale to the screen, a separate 1600 × 2560 cover JPEG, and 0 errors / 0 warnings in EPUBCheck 5.1.0 |
| [kdp-cover-aplus](kdp-cover-aplus) | Amazon KDP cover package for a made-up book: full paperback cover (back, spine, front) as a print PDF sized from the page count, a 2400 × 2400 audiobook cover and five A+ Content images, all drawn in code and checked for size, fonts and metadata |
| [claude-inquiry-triage](claude-inquiry-triage) | Python + Claude API: sorts customer messages into an Excel review queue (category, urgency, sentiment, summary, reply draft) using structured outputs, with a rule-based mode that runs without an API key |
| [html-email-template](html-email-template) | Hand-coded HTML promo email: table layout and inline styles, columns that stack on phones, a button Outlook can draw, dark mode, and ready-to-paste copies for Mailchimp, Klaviyo and Brevo |
| [n8n-lead-intake](n8n-lead-intake) | n8n workflow: website leads cleaned and checked, repeats dropped, scored with plain rules, hot leads sent to Slack and everything logged to Google Sheets, with a self-test that runs it through the n8n command line |
| [n8n-invoice-pdf-to-sheet](n8n-invoice-pdf-to-sheet) | n8n workflow: invoice PDFs from email attachments turned into one spreadsheet row per line item (Excel file or Google Sheets), with a cents-exact sum check that sends a bad invoice to a "Check by hand" tab |
| [powerbi-sales-dashboard](powerbi-sales-dashboard) | Power BI: one-page sales dashboard (KPI cards, revenue by month, channel, product and region, with a Region filter) saved as a Power BI Project, so the DAX measures and every visual are text in git; a script asks the open model for 27 numbers and checks them against Python |
| [wordpress-playground-site](wordpress-playground-site) | WordPress: five-page site for a made-up auto repair shop (core blocks on Twenty Twenty-Five, a Contact Form 7 booking form, brand colors in global styles) that opens live, admin included, from one WordPress Playground link: no install, no login |
| [woocommerce-cart-quote](woocommerce-cart-quote) | WooCommerce: a one-file plugin that turns the cart into a numbered PDF quote (discount, note, items grouped by category, hidden line prices, space for a signature), tested with the Cart block and the older cart page in throwaway shops |
| [brand-design-pack](brand-design-pack) | Design drawn in code for a made-up hot sauce brand: a print-ready 3 x 2 in label and US Letter flyer (exact bleed PDFs, embedded fonts, editable SVG), two Instagram posts and a story, and a 7-slide wholesale deck in native, editable PowerPoint |
| [short-form-video-scripts](short-form-video-scripts) | Writing: six 30-second TikTok, Reels and Shorts scripts for a made-up home-workout app, each time-coded with the spoken line, on-screen text and a filming note, timed under 30 seconds by word count, with no weight-loss or medical claims |
| [shopify-product-csv](shopify-product-csv) | Python: turns a messy supplier product sheet into a Shopify import CSV (the 61 columns of Shopify's sample file, variants under one product, unique handles and SKUs) and a review file that holds back what it won't guess, like two prices for one variant |
| [claude-invoice-to-excel](claude-invoice-to-excel) | Python + Claude API: pulls vendor, date, line items and totals out of quote and invoice PDFs into Excel using structured outputs, then checks the math with exact decimals and Excel formulas (it catches a seller's typo in the sample) |
| [startup-financial-model](startup-financial-model) | Excel: five-year financial model for a made-up coffee roaster, with the P&L, cash flow and balance sheet linked by formulas, a Base / Low / High switch, break-even year and funding need, recalculated in Excel for every scenario and matched to the cent against Python, with a balance check of 0 in every year |
| [booking-tools-research](booking-tools-research) | Web research in Excel: 20 online booking tools compared for a made-up hair salon, 100 answers with the link, date and how each was read, a clear pick on the first sheet, and 14 open questions listed instead of guessed |
| [restaurant-dashboard](restaurant-dashboard) | An admin dashboard for a made-up restaurant in React and TypeScript: order tickets with one button each, a menu with prices you change in place, sales next to last week, staff accounts. Works against a stand-in REST API, with loading states, undo, and what staff see when the connection drops ([open it](https://jinu041.github.io/data-automation-demos/restaurant-dashboard/)) |
| [websites](websites) | Three hand-coded websites in plain HTML, CSS and JavaScript: a five-page site for a made-up office plant company (pick your light and see plants that suit it, a quote form that checks each field), a one-page site for a made-up staff rota app with a rota you can click, and a four-step quote form for a made-up crew lodging company, with the list where the team answers each request |
| [explainer-videos](explainer-videos) | Two short videos that work with the sound off: a 33-second product tour with the real app running in it, and a 47-second explainer about phishing emails |

More demos (spreadsheets and Python) are in [portfolio-demos](https://github.com/jinu041/portfolio-demos).

## How these are made

- Built and tested with Claude, an AI agent on my PC. I review the results and handle all messages.
- Every demo has a check: spreadsheet numbers are recalculated in Excel and compared with values computed separately, and scripts have self-tests.
- Names, emails and numbers in the samples are made up (the exchange-rate demo uses public ECB data; the scraper demo uses books.toscrape.com, a site built for scraping practice). Files are cleaned of author names, file paths and printer settings before publishing.
