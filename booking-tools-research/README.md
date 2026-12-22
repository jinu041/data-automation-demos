# Online booking tools compared for a hair salon (web research in Excel)

![Booking tools research cover](screenshots/cover.png)

This is the usual "compare these tools and tell me which one to pick" job: 20 online booking tools, five questions each, and one workbook that starts with the answer. Every answer carries its link, the date and how it was read, so a client can check any cell in one click.

**The brief (made up):** a three-chair hair salon in Los Angeles with many Korean-speaking customers wants online booking. It needs a booking page in Korean, online card payment and text reminders, for as little a month as possible.

**The answer:** start with Setmore's free plan, and ask one question about Picktime before choosing it. Of the 20 tools, 2 meet all three needs on the vendor's own pages, 5 leave Korean off their language list, and the other 13 never say, so they are marked "Ask about Korean" instead of guessed.

## What is in the workbook

| Sheet | What it holds |
|---|---|
| Summary | The brief, the answer, what the two shortlisted tools cost for the number of people you type in, and the counts |
| Comparison | One row per tool, with filters. The Result column is a formula, so it changes when a cell changes |
| Facts | All 100 answers with a detail, the link, the date and how it was read |
| To confirm | 14 open questions, what the pages say now, and how to settle each one |

![Summary sheet](screenshots/summary.png)

The Facts sheet. "Search excerpt" means the page did not open, so only the vendor's text in the search result was read. Those answers are worded "Likely" in the comparison.

![Facts sheet](screenshots/facts.png)

What was still open at the end, listed instead of guessed.

![To confirm sheet](screenshots/to-confirm.png)

## How it was checked

- Facts come from the vendors' own sites and help centers, not from "best booking software" lists. 81 of the 100 answers were read on a vendor page, 8 only in a search excerpt, and for 11 no page was found.
- A second pass went through every row again and tried to prove it wrong. It changed 39 entries: a yearly discount of up to 20%, not 17%; two "no Korean" answers that were only inferred and became "Not found"; sources that did not support their fact.
- The two shortlisted tools were opened once more before the answer was written. That is how the catch in Picktime's pricing page turned up: it lists booking page languages under a plan with a 10-user minimum.
- `--selftest` checks that every tool has five answers from the allowed list, that every link is on that vendor's own site or help center, that nothing read in an excerpt is worded as certain, and that the counts in the text match the data.
- The workbook was recalculated and saved in Excel, checked for error cells, and cleared of author names and printer settings.

## Run it

```
uv run --with openpyxl python build_workbook.py
uv run --with openpyxl python build_workbook.py --selftest
```

## Notes

- The salon is made up. The tools, prices and links are real and were read on 22 December 2026. Prices and plans change, so open the link before buying.
- No links with the vendors, and no referral links.
- Prices stay in the currency on the page (USD, EUR, CAD or KRW). Nothing was converted.
- Built and checked with Claude, an AI agent.

## Files

| File | What it is |
|---|---|
| `build_workbook.py` | The data and the layout, with the self-test |
| `sample/booking_tools_research.xlsx` | The workbook |
