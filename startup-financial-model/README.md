# Five-year startup financial model in Excel (Python + openpyxl)

![Startup financial model cover](screenshots/cover.png)

`build_model.py` writes a five-year financial model for a made-up coffee roaster that sells wholesale to cafes and offices and in its own web shop. It is a three-statement model: the P&L, cash flow and balance sheet are linked by formulas, so changing one blue input on the Assumptions sheet updates every sheet. It is the usual "financial projection for 5 years" or "startup model for investors" job, with a check that recalculates the file in Excel and compares every line with Python.

## What it does

- **Assumptions**: every input in one place, in blue, with its unit and a one-line note. A **Base / Low / High** drop-down feeds four drivers through `INDEX`: wholesale accounts won per year, coffee per account, online order growth and green coffee cost.
- **Revenue build**: wholesale accounts × kg per month × price, online orders × kg per order × price, and unit costs that rise each year
- **P&L**: revenue, cost of sales, gross margin, operating costs, EBITDA, depreciation, interest, income tax and net income
- **Cash Flow** (indirect method): net income, depreciation added back, changes in receivables, inventory and payables, equipment purchases, equity raised, loan drawn and repaid
- **Balance Sheet**: with a check row (assets minus liabilities and equity) that must be 0 in every year
- **Schedules**: straight-line depreciation by year of purchase, working capital from receivable, inventory and payable days, the bank loan, and income tax that is paid only once past losses are used up
- **Summary**: key numbers by year, the break-even year, the lowest year-end cash and when it happens, the extra funding needed to keep a minimum cash balance, and two native Excel charts
- Only the Assumptions sheet holds typed numbers. Everything else is a live formula (582 of them). Number formats, frozen panes, column widths, print areas and fit-to-width printing are set on every sheet.

## Run it

```
uv run --with openpyxl python build_model.py
uv run --with openpyxl python build_model.py --selftest
uv run --with openpyxl python build_model.py --check sample/financial_model.xlsx
```

The first line writes `sample/financial_model.xlsx`. `--check` needs Windows with Excel.

## The example

Wrenfield Roasting Co. is made up. It starts in 2027 with 10 wholesale accounts and about 200 web shop orders a month, $10,000 of the founders' cash, $200,000 of equity and an $80,000 equipment loan.

| Scenario | Revenue in FY2031 | Break-even year | Lowest year-end cash | Extra funding needed |
|---|---|---|---|---|
| Base | 771,934 | FY2029 | 39,258 (FY2029) | 0 |
| Low | 546,864 | Not in 5 years | -121,837 (FY2031) | 146,837 |
| High | 1,089,794 | FY2028 | 121,696 (FY2028) | 0 |

Low means fewer new accounts, smaller orders, slower online growth and dearer beans. The Summary then shows how much more money the plan needs to keep $25,000 in the bank.

![Summary sheet](screenshots/summary.png)

The Assumptions sheet. Blue cells are inputs; the Live column follows the scenario picked at the top.

![Assumptions sheet](screenshots/assumptions.png)

## How it was checked

![Balance sheet with the check row](screenshots/balance-sheet.png)

- `--check` opens the workbook in Excel through COM (hidden, read-only), sets the scenario to Base, Low and High in turn, forces a full recalculation each time and reads every cell back. Python works out the same model on its own from the blue inputs, and every line on every sheet must match: money to the cent, ratios and volumes to 0.000001.
- It also checks that the balance check is 0 in all five years, that the cash on the balance sheet equals the cash flow's closing cash and Python's, that no cell shows an error such as `#NAME?` or `#DIV/0!`, and that no typed numbers sit outside the Assumptions sheet. Then it closes the workbook without saving, quits Excel, releases it and confirms no Excel process is left.
- To make sure the check can fail, three formulas were broken on purpose in copies of the file (inventory days over 360 instead of 365, a misspelt function, share capital off by $1). `--check` stopped on each one.
- `--selftest` runs without Excel: it builds the workbook in a temporary folder, checks that every formula points at a filled cell and that the Python model balances in all three scenarios, and tests the loss carry-forward and depreciation rules on small worked cases.
- `sample/financial_model.xlsx` was recalculated and saved in Excel, so previews show numbers, and then cleared of author names, the folder path and printer settings.

```
Excel recalculated financial_model.xlsx for each scenario (hidden, read-only) and Python worked out the same model from the blue inputs:
  Base: 538 values match. Balance check 0.00 0.00 0.00 0.00 0.00. Cash ties out (cash flow = balance sheet = Python).
        Break-even FY2029, lowest cash 39,258 in FY2029, extra funding needed 0
  Low:  538 values match. Balance check 0.00 0.00 0.00 0.00 0.00. Cash ties out (cash flow = balance sheet = Python).
        Break-even not in 5 years, lowest cash -121,837 in FY2031, extra funding needed 146,837
  High: 538 values match. Balance check 0.00 0.00 0.00 0.00 0.00. Cash ties out (cash flow = balance sheet = Python).
        Break-even FY2028, lowest cash 121,696 in FY2028, extra funding needed 0
No error values on any sheet. Closed without saving; Excel quit and no Excel process is left.
check ok
```

## Notes

- This is an annual model, so cash is checked at each year end. The lowest point inside a year can be lower; a monthly sheet for Year 1 would show it.
- Kept simple on purpose: loan interest is charged on the balance at the start of each year (no circular references), tax is paid in the year it is due, past losses can be used in full, and equipment gets a full year of depreciation in the year it is bought.
- To model another business, change the blue cells in Excel, or the lists at the top of `build_model.py` (`DRIVERS`, `OTHER`, `PLANS`) and build again.
- All numbers are made up. This is a sample model, not financial or investment advice.

## Files

| File | What it is |
|---|---|
| `build_model.py` | Builds the workbook, with the self-test and the Excel check |
| `sample/financial_model.xlsx` | The model, recalculated in Excel |
| `screenshots/` | The cover and three sheets exported from Excel |

## How it was made

Built and tested with Claude, an AI agent on my PC. I review the results and handle all messages.
