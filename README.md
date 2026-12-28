# Three small websites in plain HTML, CSS and JavaScript

The businesses are made up. The names, prices, phone number and addresses are invented, and the forms send nothing.

| Folder | What it is |
|---|---|
| `office-plants/` | **Wednesday Fern**, a company that rents plants to small offices and looks after them. Five pages, one shared CSS file, one small JS file. On the home page you pick the light in your office and see three plants that suit it. |
| `shift-rota/` | **Wallrota**, a web app that plans the weekly staff rota for cafes. One page. The rota at the top works: click a shift and the hours, the week total and the days with nobody closing all update. |
| `crew-rooms/` | **Duskrow**, a company that finds rooms for working crews. A quote form in four short steps, and the list where the team answers. Send a request and it appears on the list with a reference and an answer-by time. Each request shows the rooms that are free on its dates, in one house or split over several. A quote, a place on the waiting list or other dates each open a ready letter; type a price and the total is worked out. A quote holds its rooms for 48 hours, and when nobody accepts, the first company on the waiting list that fits comes up. A request nobody answered in time is marked late. |

No library, no build step, nothing loaded from another site. The drawings are SVG inside the pages. The biggest page is 71 KB with its CSS and JS.

## Open them

Open `office-plants/index.html`, `shift-rota/index.html` or `crew-rooms/index.html` in a browser. No server is needed.

## Check them

```
python -X utf8 check.py
```

It uses only the Python standard library and fails on a broken link or anchor, a file from another site, a missing footer line or noindex tag, a phone number or e-mail that could be real, or a page over 80 KB.

## What was tested

In headless Chrome on Windows:

- Every page at 320, 360, 768, 1024, 1280 and 1920 px: no sideways scrolling, nothing past the right edge, no cut-off text in buttons or table cells, no console messages.
- With real key events: the phone menu, the light picker, the rota cells, the monthly and yearly switch, the FAQ, and both forms (empty, wrong e-mail, correct).
- With JavaScript off: all the text is there.
- Text contrast: 4.5:1 or better against its background colour.

`crew-rooms/` was tested separately in headless Edge, with 241 checks: 300 random sets of stays against a day-by-day count of the free rooms, empty, past and reversed dates, the number of nights and the total price, a draft kept after a reload, every button on the list, a company name with HTML in it, storage switched off, JavaScript off (it shows the phone number instead), and eight widths from 320 to 1920 px.

Not tested: Safari, Firefox, real phones, and screen readers.
