"""Five-year financial model for a made-up coffee roaster, written to Excel as live formulas with openpyxl.

Wrenfield Roasting Co. (made up) roasts coffee and sells it wholesale to cafes and offices and in its own web shop.
Sheets: Summary (key numbers, break-even year, lowest cash, funding need, two charts), Assumptions (blue inputs and a
Base / Low / High switch), Revenue build, P&L, Cash Flow (indirect method), Balance Sheet (with a check row) and the
Schedules behind them (equipment, working capital, bank loan, tax with losses carried forward). Only the Assumptions
sheet holds typed numbers; every other number is a formula.

  uv run --with openpyxl python build_model.py                  writes sample/financial_model.xlsx
  uv run --with openpyxl python build_model.py --selftest       checks the Python side, no Excel needed
  uv run --with openpyxl python build_model.py --check sample/financial_model.xlsx
      Windows with Excel: recalculates the workbook in Excel for each scenario, compares every line with the same
      model worked out in Python, then closes it without saving and quits Excel.
"""
import argparse
import datetime as dt
import re
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference, Series
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

BUSINESS = "Wrenfield Roasting Co."
SCENARIOS = ("Base", "Low", "High")
COLS = "CDEFG"  # the five years sit in the same columns on every sheet
NOT_YET = "Not in 5 years"
MONEY, PRICE, PCT, COUNT, ONE_DP, KG, YEAR, CHECK = (
    '#,##0;(#,##0);"-"', "#,##0.00", '0.0%;(0.0%);"-"', "#,##0", "#,##0.0", "0.00", '"FY"0', "0.00")

# ---- Assumptions: (name, label, unit, value(s), number format, note) ----
DRIVERS = [  # change with the scenario: (Base, Low, High)
    ("accounts_won", "Wholesale accounts won per year", "accounts", (8, 6, 11), COUNT,
     "New cafes, restaurants and offices each year, net of the ones lost"),
    ("kg_per_account", "Coffee per wholesale account", "kg per month", (30, 27, 34), COUNT,
     "Average of busy cafes and smaller offices"),
    ("online_growth", "Online order growth", "% per year", (0.30, 0.18, 0.40), PCT,
     "Web shop orders compared with the year before"),
    ("green_cost", "Green coffee cost", "$ per kg", (11.00, 12.00, 10.25), PRICE,
     "Unroasted beans, delivered. Low assumes dearer beans"),
]
OTHER = [  # the same in every scenario
    ("Timing", [
        ("first_year", "First year of the model", "year", 2027, "0", "The five years follow on from here")]),
    ("Sales", [
        ("accounts_y1", "Wholesale accounts in Year 1", "accounts", 10, COUNT, "Average number buying during Year 1"),
        ("ws_price", "Wholesale price", "$ per kg", 27.00, PRICE, "Roasted coffee for cafes and offices, Year 1"),
        ("orders_y1", "Online orders in Year 1", "orders", 2400, COUNT, "About 200 web shop orders a month"),
        ("kg_per_order", "Coffee per online order", "kg", 0.75, KG, "Three 250 g bags"),
        ("online_price", "Online price", "$ per kg", 54.00, PRICE, "$13.50 for a 250 g bag, Year 1"),
        ("price_up", "Price increase", "% per year", 0.03, PCT, "Both prices, from Year 2"),
    ]),
    ("Cost of sales", [
        ("roast_loss", "Roast weight loss", "% of green weight", 0.16, PCT, "1 kg of green beans gives 0.84 kg roasted"),
        ("pack_ws", "Packaging, wholesale", "$ per kg", 0.90, PRICE, "5 kg bulk bags"),
        ("pack_online", "Packaging, online", "$ per kg", 1.60, PRICE, "Printed 250 g bags and labels"),
        ("ship", "Shipping and packing", "$ per online order", 7.50, PRICE,
         "Free shipping for customers, paid by the business"),
        ("fees", "Payment and web shop fees", "% of online sales", 0.035, PCT, "Card processing and the shop platform"),
        ("cost_up", "Cost increase", "% per year", 0.03, PCT,
         "Beans, packaging, shipping, rent and overheads, from Year 2"),
    ]),
    ("Operating costs", [
        ("staff_cost", "Cost per full-time person", "$ per year", 42000, MONEY, "Wages plus payroll taxes, Year 1"),
        ("wage_up", "Wage increase", "% per year", 0.03, PCT, "From Year 2"),
        ("rent", "Rent and utilities", "$ per year", 30000, MONEY, "Small roastery unit, Year 1"),
        ("marketing", "Marketing", "% of revenue", 0.05, PCT, "Samples, ads and trade shows"),
        ("overheads", "Other overheads", "$ per year", 18000, MONEY,
         "Insurance, software, accounting and repairs, Year 1"),
    ]),
    ("Equipment and working capital", [
        ("life", "Equipment life", "years", 7, COUNT, "Straight-line depreciation, a full year in the year of purchase"),
        ("ar_days", "Receivable days", "days", 30, COUNT, "Days of wholesale sales; online orders are paid at checkout"),
        ("inv_days", "Inventory days", "days", 60, COUNT, "Days of coffee and packaging cost; beans are bought in lots"),
        ("ap_days", "Payable days", "days", 30, COUNT, "Days of coffee and packaging cost owed to suppliers"),
    ]),
    ("Funding and tax", [
        ("cash_open", "Founders' cash already in the business", "$", 10000, MONEY,
         "Cash at the start of Year 1, counted as share capital"),
        ("equity", "Equity raised at the start of Year 1", "$", 200000, MONEY, "Founders and an angel investor"),
        ("loan", "Bank loan drawn at the start of Year 1", "$", 80000, MONEY, "Equipment loan"),
        ("loan_rate", "Loan interest rate", "% per year", 0.075, PCT, "On the balance at the start of each year"),
        ("loan_years", "Loan term", "years", 5, COUNT, "Equal yearly repayments"),
        ("tax_rate", "Income tax rate", "% of taxable profit", 0.21, PCT,
         "Paid only on profit left after past losses are used"),
        ("tax_losses_open", "Tax losses brought in", "$", 0, MONEY, "Losses from before Year 1 (none for a new business)"),
        ("min_cash", "Minimum cash to keep", "$", 25000, MONEY, "Safety buffer for the funding need on the Summary"),
    ]),
]
PLANS = [  # one value per year
    ("fte", "Staff", "full-time people", (2, 2, 2.5, 3, 3.5), ONE_DP, "Founders included"),
    ("capex", "Equipment purchases", "$", (95000, 5000, 40000, 5000, 8000), MONEY,
     "Roaster and packing line, upkeep, a second roaster in Year 3"),
]
DRIVER_KEYS = {d[0] for d in DRIVERS}


def assumption_rows():
    """Row of every input on the Assumptions sheet (the writer and the --check reader both use this)."""
    rows, r = {"scenario": 5, "scen_no": 6}, 9  # 4: header, 7: blank, 8: drivers header
    for d in DRIVERS:
        rows[d[0]], r = r, r + 1
    r += 2  # blank row, header row
    for _, items in OTHER:
        r += 1  # section row
        for it in items:
            rows[it[0]], r = r, r + 1
    rows["years"], r = r + 1, r + 2  # blank row, then the year header of the plans
    for p in PLANS:
        rows[p[0]], r = r, r + 1
    return rows


AROW = assumption_rows()


def A(key):
    """An input on the Assumptions sheet (for scenario drivers: the Live column)."""
    return f"Assumptions!$C${AROW[key]}"


def n(c):
    """Whole years since the first year, from the year in row 4 of the same sheet."""
    return f"({c}$4-{A('first_year')})"


def grown(key, rate, c):
    return f"={A(key)}*(1+{A(rate)})^{n(c)}"


def change(r, key, c, p, sign):
    """Yearly change in a balance for the cash flow. A new business starts Year 1 with none."""
    return f"={sign}{r(key, c)}" if not p else f"={sign}({r(key, c)}-{r(key, p)})"


def row_range(key):
    """The five years of one row on the same sheet."""
    return f"$C${ROW[key]}:$G${ROW[key]}"


# ---- Other sheets: (key, label, unit, number format, formula(r, c, p), style). r(key, col) is a reference to that
# line in that year's column (with the sheet name if it lives on another sheet), c the column, p the year before. ----
REVENUE = [
    ("sec", "Wholesale: cafes, restaurants and offices"),
    ("accounts", "Active wholesale accounts (average)", "accounts", COUNT,
     lambda r, c, p: f"={A('accounts_y1')}+{A('accounts_won')}*{n(c)}"),
    ("kg_acct", "Coffee per account", "kg per month", COUNT, lambda r, c, p: f"={A('kg_per_account')}"),
    ("ws_kg", "Coffee sold wholesale", "kg", COUNT, lambda r, c, p: f"={r('accounts', c)}*{r('kg_acct', c)}*12"),
    ("ws_unit", "Wholesale price", "$ per kg", PRICE, lambda r, c, p: grown("ws_price", "price_up", c)),
    ("ws_rev", "Wholesale revenue", "$", MONEY, lambda r, c, p: f"={r('ws_kg', c)}*{r('ws_unit', c)}", "total"),
    None,
    ("sec", "Online shop"),
    ("orders", "Online orders", "orders", COUNT, lambda r, c, p: grown("orders_y1", "online_growth", c)),
    ("kg_order", "Coffee per order", "kg", KG, lambda r, c, p: f"={A('kg_per_order')}"),
    ("on_kg", "Coffee sold online", "kg", COUNT, lambda r, c, p: f"={r('orders', c)}*{r('kg_order', c)}"),
    ("on_unit", "Online price", "$ per kg", PRICE, lambda r, c, p: grown("online_price", "price_up", c)),
    ("on_rev", "Online revenue", "$", MONEY, lambda r, c, p: f"={r('on_kg', c)}*{r('on_unit', c)}", "total"),
    ("aov", "Average order value", "$ per order", PRICE, lambda r, c, p: f"={r('on_rev', c)}/{r('orders', c)}"),
    None,
    ("sec", "Both channels"),
    ("kg", "Coffee sold", "kg", COUNT, lambda r, c, p: f"={r('ws_kg', c)}+{r('on_kg', c)}"),
    ("rev", "Total revenue", "$", MONEY, lambda r, c, p: f"={r('ws_rev', c)}+{r('on_rev', c)}", "total"),
    ("rev_growth", "Revenue growth", "%", PCT, lambda r, c, p: p and f"={r('rev', c)}/{r('rev', p)}-1"),
    ("online_share", "Online share of revenue", "%", PCT, lambda r, c, p: f"={r('on_rev', c)}/{r('rev', c)}"),
    None,
    ("sec", "Unit costs"),
    ("green", "Green coffee cost", "$ per kg green", PRICE, lambda r, c, p: grown("green_cost", "cost_up", c)),
    ("roasted", "Coffee cost per roasted kg", "$ per kg", PRICE,
     lambda r, c, p: f"={r('green', c)}/(1-{A('roast_loss')})"),
    ("pack_ws_u", "Packaging, wholesale", "$ per kg", PRICE, lambda r, c, p: grown("pack_ws", "cost_up", c)),
    ("pack_on_u", "Packaging, online", "$ per kg", PRICE, lambda r, c, p: grown("pack_online", "cost_up", c)),
    ("ship_u", "Shipping and packing", "$ per order", PRICE, lambda r, c, p: grown("ship", "cost_up", c)),
]
PL = [
    ("sec", "Revenue"),
    ("pl_ws", "Wholesale", "$", MONEY, lambda r, c, p: f"={r('ws_rev', c)}"),
    ("pl_on", "Online", "$", MONEY, lambda r, c, p: f"={r('on_rev', c)}"),
    ("pl_rev", "Total revenue", "$", MONEY, lambda r, c, p: f"={r('pl_ws', c)}+{r('pl_on', c)}", "total"),
    None,
    ("sec", "Cost of sales"),
    ("c_coffee", "Coffee (roasted, after weight loss)", "$", MONEY, lambda r, c, p: f"={r('kg', c)}*{r('roasted', c)}"),
    ("c_pack", "Packaging", "$", MONEY,
     lambda r, c, p: f"={r('ws_kg', c)}*{r('pack_ws_u', c)}+{r('on_kg', c)}*{r('pack_on_u', c)}"),
    ("c_ship", "Shipping and packing", "$", MONEY, lambda r, c, p: f"={r('orders', c)}*{r('ship_u', c)}"),
    ("c_fees", "Payment and web shop fees", "$", MONEY, lambda r, c, p: f"={r('on_rev', c)}*{A('fees')}"),
    ("cogs", "Total cost of sales", "$", MONEY, lambda r, c, p: f"=SUM({r('c_coffee', c)}:{r('c_fees', c)})", "total"),
    None,
    ("gp", "Gross profit", "$", MONEY, lambda r, c, p: f"={r('pl_rev', c)}-{r('cogs', c)}", "total"),
    ("gm", "Gross margin", "%", PCT, lambda r, c, p: f"={r('gp', c)}/{r('pl_rev', c)}"),
    None,
    ("sec", "Operating costs"),
    ("staff", "Staff", "$", MONEY,
     lambda r, c, p: f"=Assumptions!{c}${AROW['fte']}*{A('staff_cost')}*(1+{A('wage_up')})^{n(c)}"),
    ("rent_c", "Rent and utilities", "$", MONEY, lambda r, c, p: grown("rent", "cost_up", c)),
    ("mkt", "Marketing", "$", MONEY, lambda r, c, p: f"={r('pl_rev', c)}*{A('marketing')}"),
    ("ovh", "Other overheads", "$", MONEY, lambda r, c, p: grown("overheads", "cost_up", c)),
    ("opex", "Total operating costs", "$", MONEY, lambda r, c, p: f"=SUM({r('staff', c)}:{r('ovh', c)})", "total"),
    None,
    ("ebitda", "EBITDA", "$", MONEY, lambda r, c, p: f"={r('gp', c)}-{r('opex', c)}", "total"),
    ("ebitda_m", "EBITDA margin", "%", PCT, lambda r, c, p: f"={r('ebitda', c)}/{r('pl_rev', c)}"),
    ("dep", "Depreciation", "$", MONEY, lambda r, c, p: f"={r('dep_total', c)}"),
    ("ebit", "Operating profit (EBIT)", "$", MONEY, lambda r, c, p: f"={r('ebitda', c)}-{r('dep', c)}", "total"),
    ("interest", "Interest on the bank loan", "$", MONEY, lambda r, c, p: f"={r('loan_int', c)}"),
    ("ebt", "Profit before tax", "$", MONEY, lambda r, c, p: f"={r('ebit', c)}-{r('interest', c)}", "total"),
    ("tax", "Income tax", "$", MONEY, lambda r, c, p: f"={r('tax_due', c)}"),
    ("ni", "Net income", "$", MONEY, lambda r, c, p: f"={r('ebt', c)}-{r('tax', c)}", "net"),
]
CF = [
    ("sec", "Operating activities"),
    ("cf_ni", "Net income", "$", MONEY, lambda r, c, p: f"={r('ni', c)}"),
    ("cf_dep", "Add back depreciation", "$", MONEY, lambda r, c, p: f"={r('dep', c)}"),
    ("cf_ar", "(Increase) in receivables", "$", MONEY, lambda r, c, p: change(r, "ar", c, p, "-")),
    ("cf_inv", "(Increase) in inventory", "$", MONEY, lambda r, c, p: change(r, "inv", c, p, "-")),
    ("cf_ap", "Increase in payables", "$", MONEY, lambda r, c, p: change(r, "ap", c, p, "")),
    ("cfo", "Cash from operations", "$", MONEY, lambda r, c, p: f"=SUM({r('cf_ni', c)}:{r('cf_ap', c)})", "total"),
    None,
    ("sec", "Investing activities"),
    ("cf_capex", "Equipment purchases", "$", MONEY, lambda r, c, p: f"=-{r('capex_s', c)}"),
    ("cfi", "Cash from investing", "$", MONEY, lambda r, c, p: f"={r('cf_capex', c)}", "total"),
    None,
    ("sec", "Financing activities"),
    ("cf_eq", "Equity raised", "$", MONEY, lambda r, c, p: f"=IF({c}$4={A('first_year')},{A('equity')},0)"),
    ("cf_loan", "Bank loan drawn", "$", MONEY, lambda r, c, p: f"=IF({c}$4={A('first_year')},{A('loan')},0)"),
    ("cf_repay", "Bank loan repaid", "$", MONEY, lambda r, c, p: f"=-{r('loan_repay', c)}"),
    ("cff", "Cash from financing", "$", MONEY, lambda r, c, p: f"=SUM({r('cf_eq', c)}:{r('cf_repay', c)})", "total"),
    None,
    ("cf_net", "Net change in cash", "$", MONEY, lambda r, c, p: f"={r('cfo', c)}+{r('cfi', c)}+{r('cff', c)}", "total"),
    ("cash_start", "Cash at start of year", "$", MONEY,
     lambda r, c, p: f"={r('cash_end', p)}" if p else f"={A('cash_open')}"),
    ("cash_end", "Cash at end of year", "$", MONEY, lambda r, c, p: f"={r('cash_start', c)}+{r('cf_net', c)}", "net"),
]
BS = [
    ("sec", "Assets"),
    ("bs_cash", "Cash", "$", MONEY, lambda r, c, p: f"={r('cash_end', c)}"),
    ("bs_ar", "Receivables", "$", MONEY, lambda r, c, p: f"={r('ar', c)}"),
    ("bs_inv", "Inventory", "$", MONEY, lambda r, c, p: f"={r('inv', c)}"),
    ("bs_cost", "Equipment at cost", "$", MONEY, lambda r, c, p: f"={r('cum_capex', c)}"),
    ("bs_accdep", "Less accumulated depreciation", "$", MONEY, lambda r, c, p: f"=-{r('acc_dep', c)}"),
    ("bs_ppe", "Equipment, net", "$", MONEY, lambda r, c, p: f"={r('bs_cost', c)}+{r('bs_accdep', c)}"),
    ("bs_ta", "Total assets", "$", MONEY,
     lambda r, c, p: f"={r('bs_cash', c)}+{r('bs_ar', c)}+{r('bs_inv', c)}+{r('bs_ppe', c)}", "total"),
    None,
    ("sec", "Liabilities"),
    ("bs_ap", "Payables", "$", MONEY, lambda r, c, p: f"={r('ap', c)}"),
    ("bs_loan", "Bank loan", "$", MONEY, lambda r, c, p: f"={r('loan_close', c)}"),
    ("bs_tl", "Total liabilities", "$", MONEY, lambda r, c, p: f"={r('bs_ap', c)}+{r('bs_loan', c)}", "total"),
    None,
    ("sec", "Equity"),
    ("bs_sc", "Share capital", "$", MONEY,
     lambda r, c, p: f"={A('cash_open')}+SUM({r('cf_eq', '$C')}:{c}{ROW['cf_eq']})"),
    ("bs_re", "Retained earnings", "$", MONEY, lambda r, c, p: f"=SUM({r('ni', '$C')}:{c}{ROW['ni']})"),
    ("bs_te", "Total equity", "$", MONEY, lambda r, c, p: f"={r('bs_sc', c)}+{r('bs_re', c)}", "total"),
    None,
    ("bs_tle", "Total liabilities and equity", "$", MONEY, lambda r, c, p: f"={r('bs_tl', c)}+{r('bs_te', c)}", "net"),
    None,
    ("bs_check", "Check: total assets minus liabilities and equity (must be 0)", "$", CHECK,
     lambda r, c, p: f"=ROUND({r('bs_ta', c)}-{r('bs_tle', c)},2)", "check"),
]
SCHED = [
    ("sec", "Equipment and depreciation"),
    ("capex_s", "Equipment purchases", "$", MONEY, lambda r, c, p: f"=Assumptions!{c}${AROW['capex']}"),
    *[(f"dep_{j + 1}", f"Depreciation of Year {j + 1} purchases", "$", MONEY,
       lambda r, c, p, v=COLS[j]:
       f"=IF(AND({c}$4>={v}$4,{c}$4<{v}$4+{A('life')}),{v}${ROW['capex_s']}/{A('life')},0)")
      for j in range(5)],
    ("dep_total", "Depreciation", "$", MONEY, lambda r, c, p: f"=SUM({r('dep_1', c)}:{r('dep_5', c)})", "total"),
    ("cum_capex", "Equipment at cost, end of year", "$", MONEY,
     lambda r, c, p: f"=SUM({r('capex_s', '$C')}:{c}{ROW['capex_s']})"),
    ("acc_dep", "Accumulated depreciation", "$", MONEY,
     lambda r, c, p: f"=SUM({r('dep_total', '$C')}:{c}{ROW['dep_total']})"),
    None,
    ("sec", "Working capital, end of year"),
    ("ar", "Receivables", "$", MONEY, lambda r, c, p: f"={r('ws_rev', c)}*{A('ar_days')}/365"),
    ("inv", "Inventory", "$", MONEY,
     lambda r, c, p: f"=({r('c_coffee', c)}+{r('c_pack', c)})*{A('inv_days')}/365"),
    ("ap", "Payables", "$", MONEY, lambda r, c, p: f"=({r('c_coffee', c)}+{r('c_pack', c)})*{A('ap_days')}/365"),
    None,
    ("sec", "Bank loan"),
    ("loan_open", "Balance at start of year, after drawdown", "$", MONEY,
     lambda r, c, p: f"={r('loan_close', p)}" if p else f"={A('loan')}"),
    ("loan_repay", "Repaid at end of year", "$", MONEY,
     lambda r, c, p: f"=MIN({r('loan_open', c)},{A('loan')}/{A('loan_years')})"),
    ("loan_close", "Balance at end of year", "$", MONEY,
     lambda r, c, p: f"={r('loan_open', c)}-{r('loan_repay', c)}", "total"),
    ("loan_int", "Interest", "$", MONEY, lambda r, c, p: f"={r('loan_open', c)}*{A('loan_rate')}"),
    None,
    ("sec", "Income tax with losses carried forward"),
    ("t_ebt", "Profit before tax", "$", MONEY, lambda r, c, p: f"={r('ebt', c)}"),
    ("t_bf", "Tax losses brought forward", "$", MONEY,
     lambda r, c, p: f"={r('t_cf', p)}" if p else f"={A('tax_losses_open')}"),
    ("t_used", "Losses used this year", "$", MONEY, lambda r, c, p: f"=MIN(MAX({r('t_ebt', c)},0),{r('t_bf', c)})"),
    ("t_new", "New losses this year", "$", MONEY, lambda r, c, p: f"=MAX(-{r('t_ebt', c)},0)"),
    ("t_cf", "Tax losses carried forward", "$", MONEY,
     lambda r, c, p: f"={r('t_bf', c)}-{r('t_used', c)}+{r('t_new', c)}", "total"),
    ("t_taxable", "Taxable profit", "$", MONEY, lambda r, c, p: f"=MAX({r('t_ebt', c)},0)-{r('t_used', c)}"),
    ("tax_due", "Income tax", "$", MONEY, lambda r, c, p: f"={r('t_taxable', c)}*{A('tax_rate')}", "total"),
]
SUMMARY = [
    ("sec", "Key numbers by year"),
    ("s_rev", "Revenue", "$", MONEY, lambda r, c, p: f"={r('pl_rev', c)}"),
    ("s_growth", "Revenue growth", "%", PCT, lambda r, c, p: p and f"={r('s_rev', c)}/{r('s_rev', p)}-1"),
    ("s_gp", "Gross profit", "$", MONEY, lambda r, c, p: f"={r('gp', c)}"),
    ("s_gm", "Gross margin", "%", PCT, lambda r, c, p: f"={r('gm', c)}"),
    ("s_ebitda", "EBITDA", "$", MONEY, lambda r, c, p: f"={r('ebitda', c)}"),
    ("s_em", "EBITDA margin", "%", PCT, lambda r, c, p: f"={r('ebitda_m', c)}"),
    ("s_ni", "Net income", "$", MONEY, lambda r, c, p: f"={r('ni', c)}"),
    ("s_cash", "Cash at end of year", "$", MONEY, lambda r, c, p: f"={r('bs_cash', c)}", "total"),
    ("s_check", "Balance sheet check (0 = it balances)", "$", CHECK, lambda r, c, p: f"={r('bs_check', c)}", "check"),
    ("s_profit", "Net profit this year (1 = yes)", "1 or 0", "0", lambda r, c, p: f"=IF({r('s_ni', c)}>0,1,0)", "small"),
    None,
    ("sec", "Headlines"),
    ("h_cagr", "Revenue growth per year, Year 1 to Year 5", "% per year", PCT,
     lambda r, c, p: f"=({r('s_rev', 'G')}/{r('s_rev', 'C')})^(1/4)-1", "one"),
    ("h_break", "Break-even year (first year with a net profit)", "year", YEAR,
     lambda r, c, p: f'=IFERROR(INDEX($C$4:$G$4,MATCH(1,{row_range("s_profit")},0)),"{NOT_YET}")', "one"),
    ("h_low", "Lowest cash at a year end", "$", MONEY, lambda r, c, p: f"=MIN({row_range('s_cash')})", "one"),
    ("h_low_year", "Year of the lowest cash", "year", YEAR,
     lambda r, c, p: f"=INDEX($C$4:$G$4,MATCH({r('h_low', 'C')},{row_range('s_cash')},0))", "one"),
    ("h_min", "Minimum cash to keep", "$", MONEY, lambda r, c, p: f"={A('min_cash')}", "one"),
    ("h_need", "Extra funding needed to keep that minimum", "$", COUNT,
     lambda r, c, p: f"=MAX(0,{r('h_min', 'C')}-{r('h_low', 'C')})", "one"),
    ("h_raised", "Equity and bank loan already in the plan", "$", MONEY,
     lambda r, c, p: f"={A('equity')}+{A('loan')}", "one"),
    ("h_ok", "Balance sheet balances in every year", "", "General",
     lambda r, c, p: f'=IF(AND(MAX({row_range("s_check")})=0,MIN({row_range("s_check")})=0),"Yes","No")', "one"),
]
SHEETS = [  # (sheet name, title, lines); Assumptions is written separately
    ("Summary", f"{BUSINESS}: five-year financial plan", SUMMARY),
    ("Assumptions", None, None),
    ("Revenue build", "Revenue build: volumes, prices and unit costs", REVENUE),
    ("P&L", "Profit and loss", PL),
    ("Cash Flow", "Cash flow (indirect method)", CF),
    ("Balance Sheet", "Balance sheet at the end of each year", BS),
    ("Schedules", "Schedules: equipment, working capital, bank loan and tax", SCHED),
]


def statement_rows():
    rows, sheet_of = {}, {}
    for name, _, lines in SHEETS:
        for r, e in enumerate(lines or [], start=5):
            if e and e[0] != "sec":
                rows[e[0]], sheet_of[e[0]] = r, name
    return rows, sheet_of


ROW, SHEET_OF = statement_rows()


def font(**kw):
    """The theme body font (Calibri), like Excel's own default, so Excel in any language keeps one font."""
    return Font(name="Calibri", family=2, scheme="minor", **kw)


HEAD_FONT, HEAD_FILL = font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
INPUT_FONT, INPUT_FILL = font(color="0000FF"), PatternFill("solid", fgColor="DDEBF7")
GREY, BOLD = font(color="7F7F7F"), font(bold=True)
TOP, NET = Border(top=Side(style="thin")), Border(top=Side(style="thin"), bottom=Side(style="double"))
RED = (PatternFill("solid", fgColor="F8CBAD"), font(color="9C0006", bold=True))


def sheet_ref(name):
    return name if name.isalnum() else f"'{name}'"


def refs_from(here):
    def r(key, col):
        other = SHEET_OF[key] != here
        return (f"{sheet_ref(SHEET_OF[key])}!" if other else "") + f"{col}{ROW[key]}"
    return r


def head(ws, row, texts, last="G"):
    for col, text in zip("ABCDEFGH", texts):
        if text:
            ws[f"{col}{row}"] = text
        if text in ("Value", "Live", *SCENARIOS):  # over numbers
            ws[f"{col}{row}"].alignment = Alignment(horizontal="right")
    for col in "ABCDEFGH"[:"ABCDEFGH".index(last) + 1]:
        ws[f"{col}{row}"].font, ws[f"{col}{row}"].fill = HEAD_FONT, HEAD_FILL


def page(ws, last_col, last_row, freeze, widths):
    for col, w in zip("ABCDEFGH", widths):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = freeze
    ws.print_area = f"A1:{last_col}{last_row}"
    ws.print_title_rows = "1:4"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_options.horizontalCentered = True


def write_assumptions(ws):
    ws["A1"], ws["A1"].font = f"Assumptions: {BUSINESS}", font(bold=True, size=14)
    ws["A2"], ws["A2"].font = ("Blue cells are inputs; the other sheets are formulas that read them. "
                               "Made-up business and numbers, US dollars. Not financial advice."), GREY

    def put(row, col, value, fmt):
        cell = ws.cell(row, col, value)
        cell.number_format, cell.font, cell.fill = fmt, INPUT_FONT, INPUT_FILL
        cell.alignment = Alignment(horizontal="right")

    head(ws, 4, ["Scenario", "Unit", "Value", "Note"], last="H")
    r = AROW["scenario"]
    ws.cell(r, 1, "Scenario in use"), ws.cell(r, 2, "Base, Low or High"), put(r, 3, "Base", "General")
    ws.cell(r, 4, "Pick from the list in the blue cell; every sheet follows it")
    dv = DataValidation(type="list", formula1='"Base,Low,High"', allow_blank=False, showErrorMessage=True,
                        errorTitle="Scenario", error="Pick Base, Low or High")
    ws.add_data_validation(dv)
    dv.add(f"C{r}")
    r = AROW["scen_no"]
    ws.cell(r, 1, "Scenario number"), ws.cell(r, 2, "1, 2 or 3")
    ws.cell(r, 3, f"=MATCH(C{AROW['scenario']},$D${r + 2}:$F${r + 2},0)")
    ws.cell(r, 4, "Which column the Live values below come from")
    head(ws, AROW["scen_no"] + 2, ["Drivers that change with the scenario", "Unit", "Live", *SCENARIOS, "Note"],
         last="H")
    for key, label, unit, values, fmt, note in DRIVERS:
        r = AROW[key]
        ws.cell(r, 1, label), ws.cell(r, 2, unit), ws.cell(r, 7, note)
        ws.cell(r, 3, f"=INDEX(D{r}:F{r},$C${AROW['scen_no']})").number_format = fmt
        for col, v in enumerate(values, start=4):
            put(r, col, v, fmt)
    head(ws, AROW[OTHER[0][1][0][0]] - 2, ["Other assumptions (the same in every scenario)", "Unit", "Value", "Note"],
         last="H")
    for section, items in OTHER:
        ws.cell(AROW[items[0][0]] - 1, 1, section).font = BOLD
        for key, label, unit, value, fmt, note in items:
            r = AROW[key]
            ws.cell(r, 1, label), ws.cell(r, 2, unit), put(r, 3, value, fmt), ws.cell(r, 4, note)
    r = AROW["years"]
    head(ws, r, ["Plans by year", "Unit", "", "", "", "", "", "Note"], last="H")
    for i, c in enumerate(COLS):
        ws[f"{c}{r}"] = f"=$C${AROW['first_year']}" if i == 0 else f"={COLS[i - 1]}{r}+1"
        ws[f"{c}{r}"].number_format = YEAR
    for key, label, unit, values, fmt, note in PLANS:
        ws.cell(AROW[key], 1, label), ws.cell(AROW[key], 2, unit), ws.cell(AROW[key], 8, note)
        for col, v in enumerate(values, start=3):
            put(AROW[key], col, v, fmt)
    page(ws, "H", ws.max_row, "C4", (44, 20, 12, 12, 12, 12, 12, 62))


def write_lines(ws, title, lines):
    ws["A1"], ws["A1"].font = title, font(bold=True, size=14)
    ws["A2"], ws["A2"].font = f'="Scenario: "&{A("scenario")}&". US dollars, made-up numbers."', GREY
    head(ws, 4, ["", "Unit"])
    for c in COLS:
        ws[f"{c}4"], ws[f"{c}4"].number_format = f"=Assumptions!{c}${AROW['years']}", YEAR
        ws[f"{c}4"].alignment = Alignment(horizontal="right")
    r = refs_from(ws.title)
    for row, e in enumerate(lines, start=5):
        if e is None:
            continue
        if e[0] == "sec":
            ws.cell(row, 1, e[1]).font = BOLD
            continue
        key, label, unit, fmt, formula, *style = e
        style = style[0] if style else ""
        assert ROW[key] == row, key
        a = ws.cell(row, 1, label)
        if unit:
            ws.cell(row, 2, unit).font = GREY
        cols = "C" if style == "one" else COLS
        for i, c in enumerate(cols):
            cell = ws[f"{c}{row}"]
            f = formula(r, c, COLS[i - 1] if i else None)
            if f:
                cell.value = f
            cell.number_format, cell.alignment = fmt, Alignment(horizontal="right")
            if style in ("total", "net"):
                cell.font, cell.border = BOLD, TOP if style == "total" else NET
            elif style == "small" or (fmt == PCT and style != "one"):
                cell.font = font(color="7F7F7F", italic=fmt == PCT)
        if style in ("total", "net"):
            a.font = BOLD
        elif style == "check":
            a.font = font(italic=True)
            ws.conditional_formatting.add(f"C{row}:G{row}", CellIsRule(operator="notEqual", formula=["0"],
                                                                         fill=RED[0], font=RED[1]))
        else:
            a.alignment = Alignment(indent=1)
            if style == "small" or (fmt == PCT and style != "one"):
                a.font = font(color="7F7F7F", italic=fmt == PCT)


def add_charts(ws, top):
    years = Reference(ws, min_col=3, max_col=7, min_row=4)
    charts = []
    for title, keys, width in (("Revenue and EBITDA", (("s_rev", "Revenue", "2F5D7C"),
                                                       ("s_ebitda", "EBITDA", "2F7D5B")), 13.2),
                               ("Cash at end of year", (("s_cash", "Cash", "1F4E78"),), 10.0)):
        ch = BarChart()
        ch.type, ch.title, ch.width, ch.height, ch.gapWidth = "col", title, width, 7.4, 60
        for key, name, color in keys:
            s = Series(Reference(ws, min_col=3, max_col=7, min_row=ROW[key]), title=name)
            s.graphicalProperties = GraphicalProperties(solidFill=color)
            s.graphicalProperties.line.solidFill = color
            s.invertIfNegative = False
            ch.series.append(s)
        ch.set_categories(years)
        ch.y_axis.number_format, ch.x_axis.number_format = "#,##0", '"FY"0'
        ch.x_axis.delete = ch.y_axis.delete = False
        ch.x_axis.tickLblPos = "low"  # year labels under the plot, clear of negative bars
        ch.y_axis.majorGridlines = ChartLines(spPr=GraphicalProperties(ln=LineProperties(solidFill="D9D9D9")))
        ch.title.overlay = False  # title and legend take their own space instead of covering the bars
        if len(keys) == 1:
            ch.legend = None
        else:
            ch.legend.position, ch.legend.overlay = "t", False
        charts.append(ch)
    ws.add_chart(charts[0], f"A{top}")
    ws.add_chart(charts[1], f"D{top}")


def build(path):
    wb = Workbook()
    wb.remove(wb.active)
    for name, title, lines in SHEETS:
        ws = wb.create_sheet(name)
        if lines is None:
            write_assumptions(ws)
            continue
        write_lines(ws, title, lines)
        last = 4 + len(lines)
        if name == "Summary":
            ws.sheet_view.showGridLines = False
            add_charts(ws, last + 2)
            page(ws, "G", last + 17, "C5", (46, 11, 13, 13, 13, 13, 13))
        else:
            page(ws, "G", last, "C5", (50, 16, 13, 13, 13, 13, 13))
    wb.properties.creator = wb.properties.lastModifiedBy = ""  # no author names in the file
    wb.properties.created = wb.properties.modified = dt.datetime(2026, 12, 21)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


# ---- The same model in plain Python, year by year. Used only to check the workbook, never to write it. ----
LINKS = {  # lines that only repeat another line
    "pl_ws": "ws_rev", "pl_on": "on_rev", "pl_rev": "rev", "dep_total": "dep", "loan_int": "interest",
    "tax_due": "tax", "t_ebt": "ebt", "cf_ni": "ni", "cf_dep": "dep", "cfi": "cf_capex", "bs_cash": "cash_end",
    "bs_ar": "ar", "bs_inv": "inv", "bs_cost": "cum_capex", "bs_ap": "ap", "bs_loan": "loan_close",
    "s_rev": "rev", "s_growth": "rev_growth", "s_gp": "gp", "s_gm": "gm", "s_ebitda": "ebitda", "s_em": "ebitda_m",
    "s_ni": "ni", "s_cash": "cash_end", "s_check": "bs_check", "t_taxable": "taxable", "kg_acct": "kg_per_account",
    "kg_order": "kg_per_order", "capex_s": "capex",
}


def tax_year(ebt, losses, rate):
    """Tax for one year and the tax losses carried forward: losses are used up before any tax is paid."""
    used = min(max(ebt, 0), losses)
    taxable = max(ebt, 0) - used
    return taxable * rate, losses - used + max(-ebt, 0), used, taxable


def model(inp, scenario):
    v = {k: (val[SCENARIOS.index(scenario)] if k in DRIVER_KEYS else val) for k, val in inp.items()}
    years = []
    cash, losses, loan = v["cash_open"], v["tax_losses_open"], v["loan"]
    before = {"ar": 0.0, "inv": 0.0, "ap": 0.0}
    for t in range(5):
        y = {"kg_per_account": v["kg_per_account"], "kg_per_order": v["kg_per_order"], "capex": v["capex"][t]}
        price, cost = (1 + v["price_up"]) ** t, (1 + v["cost_up"]) ** t
        y["accounts"] = v["accounts_y1"] + v["accounts_won"] * t
        y["ws_kg"] = y["accounts"] * v["kg_per_account"] * 12
        y["ws_unit"] = v["ws_price"] * price
        y["ws_rev"] = y["ws_kg"] * y["ws_unit"]
        y["orders"] = v["orders_y1"] * (1 + v["online_growth"]) ** t
        y["on_kg"] = y["orders"] * v["kg_per_order"]
        y["on_unit"] = v["online_price"] * price
        y["on_rev"] = y["on_kg"] * y["on_unit"]
        y["aov"] = y["on_rev"] / y["orders"]
        y["kg"], y["rev"] = y["ws_kg"] + y["on_kg"], y["ws_rev"] + y["on_rev"]
        y["rev_growth"] = y["rev"] / years[-1]["rev"] - 1 if t else None
        y["online_share"] = y["on_rev"] / y["rev"]
        y["green"] = v["green_cost"] * cost
        y["roasted"] = y["green"] / (1 - v["roast_loss"])
        y["pack_ws_u"], y["pack_on_u"], y["ship_u"] = v["pack_ws"] * cost, v["pack_online"] * cost, v["ship"] * cost

        y["c_coffee"] = y["kg"] * y["roasted"]
        y["c_pack"] = y["ws_kg"] * y["pack_ws_u"] + y["on_kg"] * y["pack_on_u"]
        y["c_ship"] = y["orders"] * y["ship_u"]
        y["c_fees"] = y["on_rev"] * v["fees"]
        y["cogs"] = y["c_coffee"] + y["c_pack"] + y["c_ship"] + y["c_fees"]
        y["gp"] = y["rev"] - y["cogs"]
        y["gm"] = y["gp"] / y["rev"]
        y["staff"] = v["fte"][t] * v["staff_cost"] * (1 + v["wage_up"]) ** t
        y["rent_c"], y["ovh"], y["mkt"] = v["rent"] * cost, v["overheads"] * cost, y["rev"] * v["marketing"]
        y["opex"] = y["staff"] + y["rent_c"] + y["mkt"] + y["ovh"]
        y["ebitda"] = y["gp"] - y["opex"]
        y["ebitda_m"] = y["ebitda"] / y["rev"]
        for j in range(5):  # straight line, a full year in the year of purchase, nothing after the life ends
            y[f"dep_{j + 1}"] = v["capex"][j] / v["life"] if j <= t < j + v["life"] else 0.0
        y["dep"] = sum(y[f"dep_{j + 1}"] for j in range(5))
        y["ebit"] = y["ebitda"] - y["dep"]
        y["loan_open"] = loan
        y["loan_repay"] = min(loan, v["loan"] / v["loan_years"])
        y["loan_close"] = loan = loan - y["loan_repay"]
        y["interest"] = y["loan_open"] * v["loan_rate"]
        y["ebt"] = y["ebit"] - y["interest"]
        y["t_bf"] = losses
        y["tax"], losses, y["t_used"], y["taxable"] = tax_year(y["ebt"], losses, v["tax_rate"])
        y["t_new"], y["t_cf"] = max(-y["ebt"], 0), losses
        y["ni"] = y["ebt"] - y["tax"]

        y["ar"] = y["ws_rev"] * v["ar_days"] / 365
        y["inv"] = (y["c_coffee"] + y["c_pack"]) * v["inv_days"] / 365
        y["ap"] = (y["c_coffee"] + y["c_pack"]) * v["ap_days"] / 365
        y["cf_ar"], y["cf_inv"], y["cf_ap"] = before["ar"] - y["ar"], before["inv"] - y["inv"], y["ap"] - before["ap"]
        before = {k: y[k] for k in before}
        y["cfo"] = y["ni"] + y["dep"] + y["cf_ar"] + y["cf_inv"] + y["cf_ap"]
        y["cf_capex"] = -v["capex"][t]
        y["cf_eq"], y["cf_loan"] = (v["equity"], v["loan"]) if t == 0 else (0, 0)
        y["cf_repay"] = -y["loan_repay"]
        y["cff"] = y["cf_eq"] + y["cf_loan"] + y["cf_repay"]
        y["cf_net"] = y["cfo"] + y["cf_capex"] + y["cff"]
        y["cash_start"], y["cash_end"] = cash, cash + y["cf_net"]
        cash = y["cash_end"]

        y["cum_capex"] = sum(v["capex"][:t + 1])
        y["acc_dep"] = sum(z["dep"] for z in years) + y["dep"]
        y["bs_accdep"] = -y["acc_dep"]
        y["bs_ppe"] = y["cum_capex"] - y["acc_dep"]
        y["bs_ta"] = cash + y["ar"] + y["inv"] + y["bs_ppe"]
        y["bs_tl"] = y["ap"] + loan
        y["bs_sc"] = v["cash_open"] + v["equity"]
        y["bs_re"] = sum(z["ni"] for z in years) + y["ni"]
        y["bs_te"] = y["bs_sc"] + y["bs_re"]
        y["bs_tle"] = y["bs_tl"] + y["bs_te"]
        y["bs_check"] = round(y["bs_ta"] - y["bs_tle"], 2)
        y["s_profit"] = 1 if y["ni"] > 0 else 0
        for k, src in LINKS.items():
            y[k] = y[src]
        years.append(y)
    out = {k: [y[k] for y in years] for k in years[0]}
    cash_ends, first = out["cash_end"], v["first_year"]
    low = min(cash_ends)
    out.update(
        h_cagr=(out["rev"][4] / out["rev"][0]) ** (1 / 4) - 1,
        h_break=next((first + t for t in range(5) if out["ni"][t] > 0), NOT_YET),
        h_low=low, h_low_year=first + cash_ends.index(low), h_min=v["min_cash"],
        h_need=max(0, v["min_cash"] - low), h_raised=v["equity"] + v["loan"],
        h_ok="Yes" if all(x == 0 for x in out["bs_check"]) else "No")
    return out


def default_inputs():
    inp = {d[0]: d[3] for d in DRIVERS}
    inp.update({it[0]: it[3] for _, items in OTHER for it in items})
    inp.update({p[0]: list(p[3]) for p in PLANS})
    return inp


def inputs_from(wb):
    """The blue input cells of a workbook, as the Python model reads them."""
    ws = wb["Assumptions"]
    inp = {d[0]: tuple(ws.cell(AROW[d[0]], col).value for col in (4, 5, 6)) for d in DRIVERS}
    inp.update({it[0]: ws.cell(AROW[it[0]], 3).value for _, items in OTHER for it in items})
    inp.update({p[0]: [ws.cell(AROW[p[0]], col).value for col in range(3, 8)] for p in PLANS})
    return inp


def typed_numbers(wb):
    """Numbers typed outside the Assumptions sheet (there should be none: everything else is a formula)."""
    return [f"{ws.title}!{c.coordinate}" for ws in wb.worksheets if ws.title != "Assumptions"
            for row in ws.iter_rows() for c in row if type(c.value) in (int, float)]


def metadata_problems(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        core = z.read("docProps/core.xml").decode("utf-8")
        app = z.read("docProps/app.xml").decode("utf-8") if "docProps/app.xml" in names else ""
        book = z.read("xl/workbook.xml").decode("utf-8")
    problems = [t for t in ("dc:creator", "cp:lastModifiedBy") if re.search(rf"<{t}>[^<]", core)]
    problems += [t for t in ("Company", "Manager") if re.search(rf"<{t}>[^<]", app)]
    problems += ["file path (absPath)"] if "absPath" in book else []
    return problems + [n for n in names if "printerSettings" in n]


# ---- Excel through COM (Windows PowerShell): recalculate each scenario, read every cell back ----
PS_RECALC = r"""
param([string]$Xlsx, [string]$Out, [string]$Cell, [string]$Scenarios)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture
$lines = [Collections.Generic.List[string]]::new()
$xl = New-Object -ComObject Excel.Application
try {
    $xl.Visible = $false; $xl.DisplayAlerts = $false; $xl.ScreenUpdating = $false
    $books = $xl.Workbooks
    $wb = $books.Open($Xlsx, 0, $true)                      # read-only
    $sheets = $wb.Worksheets
    $pick = $sheets.Item('Assumptions').Range($Cell)
    foreach ($sc in $Scenarios.Split(',')) {
        $pick.Value2 = $sc
        $xl.CalculateFullRebuild()
        for ($k = 1; $k -le $sheets.Count; $k++) {
            $ws = $sheets.Item($k); $used = $ws.UsedRange
            $v = $used.Value2; $r0 = $used.Row; $c0 = $used.Column
            for ($i = 1; $i -le $v.GetLength(0); $i++) { for ($j = 1; $j -le $v.GetLength(1); $j++) {
                $x = $v[$i, $j]
                if ($null -eq $x) { continue }
                if ($x -is [double]) { $t = 'n'; $s = $x.ToString('R', $inv) }
                elseif ($x -is [string]) { $t = 's'; $s = $x -replace '[\t\r\n]', ' ' }
                else { $t = 'e'; $s = [string]$x }               # error cells (#NAME?, #DIV/0! ...) come as Int32 codes
                $lines.Add("$sc`t$($ws.Name)`t$($r0 + $i - 1)`t$($c0 + $j - 1)`t$t`t$s")
            } }
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($used)
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($ws)
        }
    }
    $wb.Close($false)                                        # never saved
}
finally {
    $xl.Quit()
    foreach ($o in @($pick, $sheets, $wb, $books, $xl)) { if ($o) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($o) } }
    Remove-Variable pick, sheets, wb, books, xl, ws, used -ErrorAction SilentlyContinue
    [GC]::Collect(); [GC]::WaitForPendingFinalizers(); [GC]::Collect()
    [IO.File]::WriteAllLines($Out, $lines.ToArray(), [Text.UTF8Encoding]::new($false))
}
"""
ERRORS = {-2146826281: "#DIV/0!", -2146826246: "#N/A", -2146826259: "#NAME?", -2146826288: "#NULL!",
          -2146826252: "#NUM!", -2146826265: "#REF!", -2146826273: "#VALUE!"}


def excel_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq EXCEL.EXE", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return {int(p) for p in re.findall(r'^"EXCEL\.EXE","(\d+)"', out, re.M | re.I)}


def excel_values(xlsx):
    """{scenario: {(sheet, row, col): value}} after Excel recalculated the workbook for each scenario."""
    before = excel_pids()
    with tempfile.TemporaryDirectory() as tmp:
        ps1, out = Path(tmp) / "recalc.ps1", Path(tmp) / "values.tsv"
        ps1.write_text(PS_RECALC, encoding="utf-8-sig")
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
                        str(Path(xlsx).resolve()), str(out), f"C{AROW['scenario']}", ",".join(SCENARIOS)], check=True)
        rows = [line.split("\t") for line in out.read_text(encoding="utf-8").splitlines()]
    for _ in range(60):  # the Excel this check started must be gone
        left = excel_pids() - before
        if not left:
            break
        time.sleep(0.5)
    assert not left, f"Excel process {sorted(left)} is still running after the check"
    values = {sc: {} for sc in SCENARIOS}
    for sc, sheet, row, col, kind, text in rows:
        values[sc][sheet, int(row), int(col)] = (float(text) if kind == "n" else text if kind == "s"
                                                 else ("error", ERRORS.get(int(text), text)))
    return values


def check(path):
    wb = load_workbook(path)
    typed = typed_numbers(wb)
    assert not typed, f"typed numbers outside Assumptions: {typed[:5]}"
    problems = metadata_problems(path)
    assert not problems, f"clean the file first: {problems}"
    inp = inputs_from(wb)
    values = excel_values(path)
    print(f"Excel recalculated {Path(path).name} for each scenario (hidden, read-only) and Python worked out the same "
          "model from the blue inputs:")
    for sc in SCENARIOS:
        got, want = values[sc], model(inp, sc)
        errors = sorted(f"{s}!{chr(64 + c)}{r} {v[1]}" for (s, r, c), v in got.items() if isinstance(v, tuple))
        assert not errors, f"{sc}: error cells {errors[:5]}"
        compared = 0
        for name, _, lines in SHEETS:
            for e in lines or []:
                if not e or e[0] == "sec":
                    continue
                key, unit, one = e[0], e[2], e[5:] == ("one",)
                for i, c in enumerate("C" if one else COLS):
                    w, h = want[key] if one else want[key][i], got.get((name, ROW[key], 3 + i))
                    ok = (h == w if w is None or isinstance(w, str) else
                          isinstance(h, float) and abs(h - w) <= (0.005 if unit == "$" else 1e-6))
                    assert ok, f"{sc}: {name}!{c}{ROW[key]} ({key}) is {h}, Python says {w}"
                    compared += 1
        check_row = [got["Balance Sheet", ROW["bs_check"], 3 + i] for i in range(5)]
        assert check_row == [0] * 5, f"{sc}: balance check {check_row}"
        cf_end = [got["Cash Flow", ROW["cash_end"], 3 + i] for i in range(5)]
        cf_start = [got["Cash Flow", ROW["cash_start"], 3 + i] for i in range(5)]
        bs_cash = [got["Balance Sheet", ROW["bs_cash"], 3 + i] for i in range(5)]
        assert cf_end == bs_cash and cf_start[1:] == cf_end[:-1], f"{sc}: cash does not tie out"
        assert all(abs(a - b) <= 0.005 for a, b in zip(cf_end, want["cash_end"])), f"{sc}: cash differs from Python"
        brk = want["h_break"]
        print(f"  {sc + ':':5} {compared} values match. Balance check " + " ".join(f"{x:.2f}" for x in check_row)
              + f". Cash ties out (cash flow = balance sheet = Python).\n"
              f"        Break-even {'FY' + str(brk) if isinstance(brk, int) else brk.lower()}, "
              f"lowest cash {want['h_low']:,.0f} in FY{want['h_low_year']}, "
              f"extra funding needed {want['h_need']:,.0f}")
    print("No error values on any sheet. Closed without saving; Excel quit and no Excel process is left.")
    print("check ok")


def selftest():
    inp = default_inputs()
    for sc in SCENARIOS:  # the Python model balances and its cash ties out in every scenario
        m = model(inp, sc)
        assert m["bs_check"] == [0] * 5 and m["h_ok"] == "Yes", (sc, m["bs_check"])
        assert all(abs(m["cash_end"][t] - m["cash_start"][t] - m["cf_net"][t]) < 1e-9 for t in range(5))
        assert all(m["cash_start"][t + 1] == m["cash_end"][t] for t in range(4))
        assert all(x >= 0 for x in m["tax"]) and all(m["tax"][t] == 0 for t in range(5) if m["ebt"][t] <= 0)
    taxes, losses = [], 0
    for ebt in (-100, -50, 80, 100, -20):  # losses are used up before any tax is paid
        tax, losses, _, _ = tax_year(ebt, losses, 0.2)
        taxes.append((round(tax, 9), losses))
    assert taxes == [(0, 100), (0, 150), (0, 70), (6, 0), (0, 20)], taxes
    short = dict(inp, life=2, capex=[100, 0, 50, 0, 0])  # depreciation stops when the life ends
    assert model(short, "Base")["dep"] == [50, 50, 25, 25, 0]
    base, low, high = (model(inp, sc) for sc in SCENARIOS)
    assert low["rev"][4] < base["rev"][4] < high["rev"][4] and low["h_low"] < base["h_low"] < high["h_low"]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.xlsx"
        build(path)
        wb = load_workbook(path)
        assert wb.sheetnames == [s[0] for s in SHEETS], wb.sheetnames
        assert not typed_numbers(wb) and inputs_from(wb) == inp and not metadata_problems(path)
        cell = r"\$?([A-H])\$?(\d+)"
        ref = re.compile(rf"(?:'([^']+)'!|\b([A-Za-z]+)!)?{cell}(?::{cell})?")
        formulas = 0
        for ws in wb.worksheets:  # every cell a formula points at exists and is filled
            for row in ws.iter_rows():
                for c in row:
                    if not (isinstance(c.value, str) and c.value.startswith("=")):
                        continue
                    formulas += 1
                    for m in ref.finditer(re.sub(r'"[^"]*"', "", c.value)):
                        target = wb[m[1] or m[2] or ws.title]
                        for col, r in ((m[3], m[4]), (m[5], m[6])):
                            assert col is None or target[f"{col}{r}"].value is not None, (ws.title, c.coordinate)
        assert formulas > 500, formulas
    print(f"selftest ok: {formulas} formulas, no typed numbers outside Assumptions, every reference filled, "
          "Python model balances in all 3 scenarios")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out", default=Path(__file__).parent / "sample" / "financial_model.xlsx")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check", metavar="XLSX", help="recalculate in Excel for each scenario and compare with Python")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.check:
        return check(a.check)
    build(a.out)
    print("wrote", Path(a.out).name)


if __name__ == "__main__":
    main()
