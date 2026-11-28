# Brand design pack: label, flyer, social posts and slide deck (sample)

One brand look across four kinds of small design jobs, for a made-up hot sauce maker, Tindervale Pepper Co.: a product label, a market flyer, two Instagram feed posts and a story, and a wholesale pitch deck. Everything is drawn in code: SVG rendered by headless Chrome, and the deck built by PowerPoint from native shapes. There are no stock photos or icons to license, and every piece was checked by looking at the rendered PNG.

![Label and flyer](portfolio/pf-1-label-flyer.png)

## Pieces

| Piece | Files | Size |
|---|---|---|
| Product label | [label/label-print.pdf](label/label-print.pdf), [label.svg](label/label.svg), [label.png](label/label.png), [label-guides.png](label/label-guides.png) | 3 × 2 in trim + 0.125 in bleed = 3.25 × 2.25 in page; text 0.125 in inside the trim |
| Flyer | [flyer/flyer-print.pdf](flyer/flyer-print.pdf), [flyer.svg](flyer/flyer.svg), [flyer.png](flyer/flyer.png), [flyer-guides.png](flyer/flyer-guides.png) | US Letter 8.5 × 11 in + 0.125 in bleed = 8.75 × 11.25 in page; text at least 0.25 in inside the trim |
| Instagram feed posts | [social/post-1-launch.png](social/post-1-launch.png), [post-2-heat-guide.png](social/post-2-heat-guide.png), and their .svg | 1080 × 1350 px (4:5) |
| Instagram story | [social/story-market.png](social/story-market.png) and .svg | 1080 × 1920 px (9:16) |
| Slide deck | [deck/wholesale-deck.pptx](deck/wholesale-deck.pptx), [wholesale-deck.pdf](deck/wholesale-deck.pdf), deck/slide-1..7.png | 7 slides, 16:9 (13.33 × 7.5 in); PNGs 1920 × 1080 |
| Portfolio images | [label + flyer](portfolio/pf-1-label-flyer.png), [social](portfolio/pf-2-social.png), [deck](portfolio/pf-3-deck.png) | 1600 × 1200 |

The `-print.pdf` files are what goes to a printer; the `.png` files are previews (label at 400 dpi, flyer at 200 dpi, trimmed); the `-guides.png` files show the bleed (pink, cut off), the trim line (red) and the safe area (green), for checking only.

## Print details

- Each PDF is exactly the bleed size, with the TrimBox (the cut) 0.125 in inside the page and the BleedBox on the page edge, so print software knows where to cut.
- Backgrounds run into the bleed; text, the logo and the heat badge stay inside the safe area.
- Fonts are embedded, and text stays text: sharp at any size and selectable.
- Label: the statement of identity ("Hot sauce") and the net contents are on the front. "5 FL OZ (148 mL)" sits in the bottom 30% of the front panel with numerals 1/8 in tall, which is what US labeling rules ask for on a front panel of 5 to 25 sq in. A real bottle also needs an information panel (ingredients, Nutrition Facts, maker's name and address); that is not part of this sample.
- Smallest print text: 6 pt on the label, 7 pt on the flyer.

![Social posts](portfolio/pf-2-social.png)

## Social posts

- Two feed posts at 1080 × 1350, the 4:5 portrait size that fills the most screen in the feed, and a 1080 × 1920 story.
- The story keeps text out of the top 250 px and the bottom 340 px, where Instagram puts its own buttons and the reply bar.
- The posts reuse the label's colours, type, logo, heat scale and bottle drawing, so the feed matches the shelf.

![Deck slides](portfolio/pf-3-deck.png)

## Slide deck

A 7-slide wholesale pitch to shops: cover, who we are, the three sauces, wholesale pricing, what a stockist gets, how ordering works, and contact.

- Native PowerPoint all the way through: text boxes, shapes, freeform paths for the logo, bottles and chili icons, and a real PowerPoint table for the prices. No slide is a picture, so every word, number and colour can be edited.
- Parts are grouped and named (for example "Logo mark", "Bottle - Smoky Chipotle", "Price table"), so they are easy to find in the Selection Pane.
- The PDF export and a 1920 × 1080 PNG of each slide are included.

## How it's built

- `build.py` draws each piece as SVG in Python. The pieces share one set of brand colours, the logo mark (a chili rising over two hills, the "vale"), the bottle drawing and the heat scale, so a change to any of them shows up everywhere.
- Headless Chrome renders the SVG to PDF and PNG, the same method as [kdp-cover-aplus](../kdp-cover-aplus/). Chrome rounds PDF page sizes by up to half a point, so PyMuPDF places Chrome's page on an exact-size page, sets the trim and bleed boxes and clears the metadata. Pillow writes the PNGs without text chunks and lays out the portfolio images.
- Text widths are measured with the same Windows font files, so a long line shrinks to fit instead of running past the margin, and the build stops if the label's net contents line would have to shrink below the 1/8 in rule.
- `build_deck.ps1` drives PowerPoint through COM, saves the PPTX, the PDF and the PNGs, removes the document properties, then runs `python build.py deck` to clear the creator and producer that PowerPoint writes into the PDF and the PNG chunks. It will not start while PowerPoint is open (COM would attach to that window), opens nothing in a window, and quits only the PowerPoint it started.

## What a client gets

- **Print PDFs** ready for a print shop or an online printer.
- **Editable SVGs** that open in Illustrator, Inkscape, Figma and Canva. In Illustrator, Inkscape and Figma the text stays live text and every shape stays a vector shape. Canva brings an SVG in as one graphic whose colours can be changed; to edit the words there, retype them with Canva's text tool.
- **A PPTX** for PowerPoint, Google Slides or Keynote. Georgia is available in all three. Segoe UI is a Windows font, so Google Slides and Keynote show a similar sans-serif instead and line breaks can move slightly; for a client who works there I'd set the deck in a font they have.

## Check it

```
pip install pymupdf pillow             # for build.py only; check.py needs nothing
python build.py                        # label, flyer, social posts, portfolio images
pwsh -NoProfile -File build_deck.ps1   # the deck (needs PowerPoint), then tidies its PDF and PNGs
python check.py
```

`check.py` fails if a print PDF is not exactly the bleed size or its trim box is not 0.125 in inside the page, if any PDF has a font that is not embedded, a non-empty author, creator or producer, an XMP metadata stream or a home-folder path; if a PNG has the wrong size or carries metadata chunks; if an SVG has the wrong size or loads anything from outside (links, images, web fonts); or if the PPTX is not 7 slides at 16:9, has a slide without native text, contains a picture, or still names a creator or last editor.

## Notes

- The brand, products, prices and terms are fictional: the address is "Sample Road, Anytown", the phone is a 555 number and the email and website use example.com. There are no reviews, testimonials, awards or sales figures. A web search in November 2026 found no business using the name Tindervale.
- No stock photos, icons or downloaded fonts: every shape is drawn in code.
- Fonts: Georgia and Segoe UI from Windows. Both allow embedding in documents (their embedding setting is "editable"), which covers PDFs and slides like these, and that is fine for a portfolio piece. For a client's real packaging I'd use their licensed brand fonts or an open-license family (SIL Open Font License); the font names are set in one place in each script.
- Colour: the PDFs are RGB. If the printer needs CMYK, convert with the printer's profile, for example in Acrobat Pro (Print Production > Convert Colors) or by exporting from Illustrator or Affinity with their CMYK profile, then check a proof: bright oranges and reds shift the most.
- Built and checked with Claude, an AI agent.
