"""Research sample: 20 online booking tools compared for a made-up hair salon, written to Excel with openpyxl.

The salon and its brief are made up. The tools are real, and every fact was read on the vendor's own site on
22 December 2026. Each one has its link, and anything that could not be read on the vendor's page says so.

  uv run --with openpyxl python build_workbook.py               writes sample/booking_tools_research.xlsx
  uv run --with openpyxl python build_workbook.py --selftest    checks the data and the workbook, no Excel needed
"""
import datetime as dt
import re
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.properties import PageSetupProperties

CHECKED = dt.date(2026, 12, 22)
OPENED, EXCERPT, NONE = "Vendor page", "Search excerpt", "No page found"
QUESTIONS = ("Free plan", "Lowest paid price", "Online card payment", "Text reminders", "Korean booking page")
ALLOWED = {
    "Free plan": {"Yes", "Likely yes", "Trial only", "No", "Not found"},
    "Online card payment": {"Yes", "Likely yes", "Not found"},
    "Text reminders": {"Free plan", "Likely free plan", "Paid plan", "Likely paid plan", "Costs extra", "Likely extra",
                       "Not found"},
    "Korean booking page": {"Yes", "No", "Likely no", "Not found"},
}
SHORT, ASK, OUT, CHECK = "Shortlist", "Ask about Korean", "Out: no Korean", "Check the rest"

# tool, vendor domain, made for, free plan, price, currency, price basis, payment, texts, Korean, worth knowing,
# then one (detail, link, how it was read) for each of the five questions
TOOLS = [
    ("Calendly", "calendly.com", "Meetings, one person or a team", "Yes", 10, "USD",
     "per seat a month; the page does not say monthly or yearly billing", "Yes", "Paid plan", "No",
     "Made for meetings. Card payment and texts start on the Standard plan.",
     ("1 event type and 1 calendar; no payments or reminders", "https://calendly.com/pricing", OPENED),
     ("Standard, USD 10 per seat a month; yearly billing saves up to 20%", "https://calendly.com/pricing", OPENED),
     ("Stripe and PayPal, from Standard", "https://calendly.com/pricing", OPENED),
     ("From Standard; not in the trial",
      "https://calendly.com/help/how-to-send-text-messages-with-automations", OPENED),
     ("The language list has 7 languages and Korean is not one of them",
      "https://calendly.com/help/how-to-change-your-event-type-language", OPENED)),
    ("Acuity Scheduling", "acuityscheduling.com", "Service businesses that take appointments", "Trial only", 16, "USD",
     "a month, billed yearly (20 billed monthly)", "Yes", "Paid plan", "Likely no",
     "Texts need Standard: USD 27 a month billed yearly.",
     ("7-day trial, no card needed", "https://acuityscheduling.com/pricing", OPENED),
     ("Starter, USD 16 billed yearly or USD 20 billed monthly", "https://acuityscheduling.com/pricing", OPENED),
     ("Stripe, Square and PayPal, on every plan", "https://acuityscheduling.com/pricing", OPENED),
     ("Standard and Premium, not Starter", "https://acuityscheduling.com/pricing", OPENED),
     ("The 12 languages in the excerpt do not include Korean",
      "https://help.acuityscheduling.com/hc/en-us/articles/16676948508685-Changing-your-account-and-scheduling-page-language",
      EXCERPT)),
    ("Square Appointments", "squareup.com", "Salons, spas and shops on Square", "Yes", 49, "USD",
     "per location a month", "Yes", "Likely free plan", "Not found",
     "Free for one location. Online card fee on the free plan: 3.3% + 30 cents.",
     ("USD 0 a month, 1 location", "https://squareup.com/us/en/appointments/pricing", OPENED),
     ("Plus, USD 49 per location a month; Premium is USD 149", "https://squareup.com/us/en/appointments/pricing", OPENED),
     ("Square only; 3.3% + 30 cents online on Free", "https://squareup.com/us/en/appointments/pricing", OPENED),
     ("Square's UK page says texts come with every plan; the US page did not show that line",
      "https://squareup.com/gb/en/appointments/features/reminders", OPENED),
     ("No Square page lists the booking page languages", "https://squareup.com/us/en/appointments", NONE)),
    ("Setmore", "setmore.com", "Small salons, clinics and studios", "Yes", 5, "USD",
     "per user a month, billed yearly", "Yes", "Paid plan", "Yes",
     "The free plan covers 4 users and takes card payment. Its reminders are email only.",
     ("Up to 4 users, with online payments and email reminders", "https://www.setmore.com/pricing", OPENED),
     ("Pro, $5 per user a month billed yearly", "https://www.setmore.com/pricing", OPENED),
     ("Square, Stripe, PayPal and LawPay, on Free and Pro", "https://www.setmore.com/pricing", OPENED),
     ("Pro: 500 text credits a month per team member; 'availability varies by country'",
      "https://www.setmore.com/pricing", OPENED),
     ("Korean is one of the 32 booking page languages",
      "https://support.setmore.com/en/articles/13452950-choose-your-booking-page-language", OPENED)),
    ("SimplyBook.me", "simplybook.me", "Service businesses that want add-ons", "Yes", 11.90, "EUR",
     "a month, billed yearly (13.90 billed monthly)", "Yes", "Costs extra", "Not found",
     "The free plan stops at 10 bookings and 1 provider.",
     ("10 bookings, 1 provider, 1 custom feature", "https://simplybook.me/en/pricing", OPENED),
     ("Basic, EUR 11.90 billed yearly or EUR 13.90 billed monthly", "https://simplybook.me/en/pricing", OPENED),
     ("Stripe, PayPal, Square, Authorize.net and others", "https://simplybook.me/en/pricing", OPENED),
     ("100 text credits for USD 8, on top of the plan", "https://simplybook.me/en/pricing", OPENED),
     ("Its own website has a Korean version, but no page says the booking page does",
      "https://help.simplybook.me/index.php/Google_Translate_custom_feature", OPENED)),
    ("Fresha", "fresha.com", "Salons, spas and barbers", "Trial only", 20000, "KRW",
     "a month for one person", "Yes", "Paid plan", "Not found",
     "The page showed prices in Korean won, so ask for the US price.",
     ("7-day trial; no free plan on the page", "https://www.fresha.com/pricing", OPENED),
     ("Independent, KRW 20,000; Team, KRW 13,500 per team member", "https://www.fresha.com/pricing", OPENED),
     ("Optional add-on, pay per use; the rate is not on the page", "https://www.fresha.com/pricing", OPENED),
     ("20 free texts a month, then pay as you go", "https://www.fresha.com/pricing", OPENED),
     ("No page lists the booking page languages", "https://www.fresha.com/for-business", NONE)),
    ("Vagaro", "vagaro.com", "Salons, spas and fitness studios", "Trial only", 23.99, "USD",
     "a month for the first 6 months, then 30", "Yes", "Not found", "Not found",
     "Also a plan 'as low as USD 0' when enough card sales run through it.",
     ("30-day trial", "https://www.vagaro.com/pro/pricing", OPENED),
     ("Standard, USD 23.99 for 6 months, regular price USD 30", "https://www.vagaro.com/pro/pricing", OPENED),
     ("Vagaro Merchant Services; the rate is not on the page", "https://www.vagaro.com/pro/pricing", OPENED),
     ("'Unlimited automated reminders', but not whether by text or email",
      "https://www.vagaro.com/pro/pricing", OPENED),
     ("No page lists the booking page languages", "https://www.vagaro.com/pro/pricing", NONE)),
    ("Booksy", "booksy.com", "Barbers, salons and beauty pros", "Trial only", 34.99, "USD",
     "a month plus tax, and 20 more per extra user", "Yes", "Paid plan", "Not found",
     "Reminders are included. Three people come to USD 74.99 a month before tax.",
     ("14-day trial", "https://biz.booksy.com/en-us/pricing", OPENED),
     ("USD 34.99 plus tax, and USD 20 for each extra user", "https://biz.booksy.com/en-us/pricing", OPENED),
     ("2.69% + 30 cents for mobile payments", "https://biz.booksy.com/en-us/pricing", OPENED),
     ("Confirmations and reminders are free", "https://biz.booksy.com/en-us/pricing", OPENED),
     ("Its website comes in 6 languages, not Korean; no page covers the booking page",
      "https://biz.booksy.com/llms.txt", OPENED)),
    ("Mindbody", "mindbodyonline.com", "Fitness, yoga and wellness studios", "Not found", 99, "USD",
     "per location a month; the FAQ on the same page says 79", "Yes", "Paid plan", "Not found",
     "Texts need the Accelerate plan. Starter sends email only.",
     ("No free plan or trial on the pricing page", "https://www.mindbodyonline.com/business/pricing", OPENED),
     ("Starter, USD 99 at the top of the page and USD 79 in its FAQ",
      "https://www.mindbodyonline.com/business/pricing", OPENED),
     ("Mindbody Payments, or an outside provider", "https://www.mindbodyonline.com/business/pricing", OPENED),
     ("Accelerate and up", "https://www.mindbodyonline.com/business/pricing", OPENED),
     ("No page lists the booking page languages", "https://www.mindbodyonline.com/business/pricing", NONE)),
    ("GlossGenius", "glossgenius.com", "Solo beauty pros and small salons", "Trial only", 24, "USD",
     "a month, billed yearly (28 billed monthly)", "Yes", "Paid plan", "Not found",
     "Text and email reminders come at no added charge.",
     ("14-day trial, no card needed", "https://glossgenius.com/pricing", OPENED),
     ("Standard, $24 billed yearly or $28 billed monthly", "https://glossgenius.com/pricing", OPENED),
     ("2.9% + 30 cents for online invoices, 2.4% + 15 cents in person",
      "https://glossgenius.com/payment-processing", OPENED),
     ("Text and email, no added charge; no limit stated",
      "https://glossgenius.com/client-communication-and-notifications", OPENED),
     ("No page lists the booking page languages", "https://glossgenius.com/pricing", NONE)),
    ("Zoho Bookings", "zoho.com", "One person to larger teams", "Yes", 6, "USD",
     "per user a month, billed yearly (8 billed monthly)", "Yes", "Paid plan", "Likely no",
     "Card payment and texts both need Premium: USD 9 per user billed yearly.",
     ("1 user, email reminder", "https://www.zoho.com/bookings/pricing.html", OPENED),
     ("Basic, USD 6 per user billed yearly or USD 8 billed monthly",
      "https://www.zoho.com/bookings/pricing.html", OPENED),
     ("Premium only", "https://www.zoho.com/bookings/plan-comparison.html", OPENED),
     ("Premium only, through an outside text provider", "https://www.zoho.com/bookings/plan-comparison.html", OPENED),
     ("9 languages listed without Korean, in an undated community post",
      "https://help.zoho.com/portal/en/community/topic/tip-3-how-to-change-your-booking-page-language", OPENED)),
    ("Microsoft Bookings", "microsoft.com", "Businesses already on Microsoft 365", "No", None, "",
     "not sold alone; part of Microsoft 365 business plans", "Not found", "Costs extra", "Not found",
     "Only worth a look if the salon already pays for Microsoft 365.",
     ("Needs a paid Microsoft 365 plan",
      "https://learn.microsoft.com/en-us/microsoft-365/bookings/bookings-overview?view=o365-worldwide", OPENED),
     ("Part of plans such as Business Basic; no price of its own",
      "https://learn.microsoft.com/en-us/microsoft-365/bookings/bookings-overview?view=o365-worldwide", OPENED),
     ("Not mentioned on the pages read",
      "https://learn.microsoft.com/en-us/microsoft-365/bookings/bookings-overview?view=o365-worldwide", NONE),
     ("Needs a Teams Premium license; North America and UK only",
      "https://learn.microsoft.com/en-us/office365/servicedescriptions/microsoft-bookings-service-description", OPENED),
     ("Not mentioned on the pages read",
      "https://learn.microsoft.com/en-us/microsoft-365/bookings/bookings-overview?view=o365-worldwide", NONE)),
    ("YouCanBook.me", "youcanbook.me", "Meetings booked from a calendar", "Yes", None, "",
     "not shown; the page has US$0 next to 'Contact Sales'", "Yes", "Costs extra", "Not found",
     "The help page says 'over 44 languages' but gives no list.",
     ("1 calendar, 1 booking page, 30 bookings a month", "https://youcanbook.me/pricing", OPENED),
     ("Paid plans show US$0 next to 'Contact Sales'", "https://youcanbook.me/pricing", OPENED),
     ("Stripe, with Stripe's own fees", "https://youcanbook.me/pricing", OPENED),
     ("Paid extra on every plan", "https://youcanbook.me/pricing", OPENED),
     ("'Over 44 languages', no list", "https://ycbm.capacity.com/article/931516/different-languages-and-timedate-formats",
      OPENED)),
    ("Picktime", "picktime.com", "Small service businesses with staff", "Yes", 3, "USD",
     "per user a month, billed yearly", "Yes", "Paid plan", "Yes",
     "Lowest price here, but its pricing page puts booking page languages under Pro (10 users or more).",
     ("3 users, 2 locations", "https://www.picktime.com/pricing", OPENED),
     ("Starter, USD 3 per user a month billed yearly", "https://www.picktime.com/pricing", OPENED),
     ("PayPal on Free; PayPal, Stripe and Square on Starter", "https://www.picktime.com/pricing", OPENED),
     ("Starter: 50 text credits a month, or 600 a year on yearly billing", "https://www.picktime.com/pricing", OPENED),
     ("Korean is one of the 32 booking page languages; the plan is not stated",
      "https://support.picktime.com/en/article/booking-page-languages-ag25y2/", OPENED)),
    ("Appointy", "appointy.com", "Salons, spas and clinics", "Likely yes", None, "",
     "the pricing page did not open", "Likely yes", "Likely extra", "Likely no",
     "Its pricing and help pages did not open for us, so treat this row as a lead only.",
     ("'Free forever' in the excerpt", "https://www.appointy.com/", EXCERPT),
     ("The page did not open and no current price was found", "https://www.appointy.com/pricing/", NONE),
     ("Stripe, Square, PayPal and Authorize.Net",
      "https://help.appointy.com/hc/en-us/articles/360033624071-Integration-with-payment-gateways-in-Appointy", EXCERPT),
     ("From 5 cents a message, on an old pricing page", "https://old.appointy.com/pricing/", EXCERPT),
     ("20+ languages; Korean is not among those in the excerpt",
      "https://help.appointy.com/hc/en-us/articles/215053906-What-languages-does-Appointy-support", EXCERPT)),
    ("Jane App", "jane.app", "Health clinics: physio, chiro, massage", "No", 59, "CAD",
     "a month, up to 20 appointments a month", "Yes", "Paid plan", "Not found",
     "Made for clinics. Texts start on Practice: CAD 79 a month.",
     ("No free plan or trial; a demo account instead", "https://jane.app/pricing", OPENED),
     ("Balance, CAD 59; Practice, CAD 79", "https://jane.app/pricing", OPENED),
     ("Jane Payments, 2.75% for online cards", "https://jane.app/pricing", OPENED),
     ("Practice and Thrive, unlimited; varies by region", "https://jane.app/pricing", OPENED),
     ("The language guide names French, Spanish and German as examples; no full list",
      "https://jane.app/guide/customizing-language-in-jane", OPENED)),
    ("Cliniko", "cliniko.com", "Clinics and allied health", "Trial only", 45, "USD",
     "a month for 1 practitioner", "Yes", "Costs extra", "Not found",
     "Made for clinics, not salons.",
     ("30-day trial, no payment details needed", "https://www.cliniko.com/pricing/", OPENED),
     ("USD 45 for 1 practitioner; yearly billing gives 1 month free", "https://www.cliniko.com/pricing/", OPENED),
     ("Stripe, switched on per appointment type",
      "https://www.cliniko.com/features/transactions/online-payments/", OPENED),
     ("10 cents a message, prepaid", "https://www.cliniko.com/pricing/", OPENED),
     ("No page lists the booking page languages", "https://www.cliniko.com/", NONE)),
    ("Timely", "gettimely.com", "Salons, spas and beauty businesses", "Trial only", None, "",
     "the pricing page opened without any prices", "Likely yes", "Likely paid plan", "Likely no",
     "A help article excerpt says Timely comes in English only.",
     ("14-day trial", "https://www.gettimely.com/get-started/", OPENED),
     ("No price could be read on the page", "https://www.gettimely.com/pricing/", NONE),
     ("TimelyPay; only the page title could be read", "https://www.gettimely.com/timelypay/online-payments/", EXCERPT),
     ("A monthly allowance, then a charge per text",
      "https://help.gettimely.com/hc/en-gb/articles/360060710234-Introduction-SMS-and-email-messaging", EXCERPT),
     ("'Only offered in English' in the excerpt",
      "https://help.gettimely.com/hc/en-gb/articles/360060710334-Can-I-use-Timely-in-different-languages", EXCERPT)),
    ("Phorest", "phorest.com", "Growing salons, 3 staff or more", "No", None, "",
     "quote only", "Yes", "Costs extra", "Not found",
     "No free trial and no public price. A demo comes first.",
     ("No free trial; a demo instead", "https://www.phorest.com/us/pricing/", OPENED),
     ("Request a quote", "https://www.phorest.com/us/pricing/", OPENED),
     ("PhorestPay", "https://www.phorest.com/us/pricing/", OPENED),
     ("5 cents a text; Grow and up include 1,000 or more a month", "https://www.phorest.com/us/pricing/", OPENED),
     ("No page lists the booking page languages", "https://www.phorest.com/us/", NONE)),
    ("Cal.com", "cal.com", "Meetings, one person or a team", "Yes", 12, "USD",
     "per user a month, billed yearly (16 billed monthly)", "Yes", "Free plan", "Not found",
     "Made for meetings. 'Over 25 languages', but no list.",
     ("1 user, free forever", "https://cal.com/pricing", OPENED),
     ("Teams, $12 per user billed yearly or $16 billed monthly", "https://cal.com/pricing", OPENED),
     ("Stripe and PayPal, on every plan", "https://cal.com/pricing", OPENED),
     ("Listed on the free plan", "https://cal.com/pricing", OPENED),
     ("'Over 25 languages', no list", "https://calcom.gitbook.io/docs/core-features/i18n-internationalization", OPENED)),
]
# help and documentation sites these vendors run on another domain
OTHER_HOSTS = {"YouCanBook.me": "ycbm.capacity.com", "Cal.com": "calcom.gitbook.io"}

TO_CONFIRM = [
    ("Setmore", "Do text reminders reach US numbers?", "'Availability varies by country', with no list of countries",
     "Ask support before paying for Pro"),
    ("Setmore", "Does the free plan include the Korean page?", "The help article does not name a plan",
     "Set up the free plan and switch the language"),
    ("Setmore", "What does Pro cost when billed monthly?", "The page shows '$12 and $5' in one block and '$125' in a table",
     "Read the amount at checkout"),
    ("Picktime", "Is the Korean page part of Starter?",
     "The help page lists Korean; the pricing page has 'Booking Page in 20+ languages' under Pro only", "Ask support"),
    ("The 13 marked 'Ask about Korean'", "Can customers see the booking page in Korean?",
     "No list of languages on the vendor's site", "One short email to each vendor you like"),
    ("Fresha", "What is the US price?", "The page showed Korean won", "Open the pricing page from the US"),
    ("Square Appointments", "Are texts free on the US free plan?", "Stated on the UK page only", "Ask Square"),
    ("Mindbody", "Is Starter USD 99 or USD 79?", "Both are on the same page", "Ask for a written quote"),
    ("Vagaro", "Do reminders go out by text?", "'Automated reminders', channel not stated", "Ask in the free trial"),
    ("YouCanBook.me", "What do the paid plans cost?", "US$0 next to 'Contact Sales'", "Ask sales"),
    ("Timely", "Price, texts and languages", "No prices on the page; the help pages did not open", "Open them by hand"),
    ("Appointy", "Everything in the row", "The pricing and help pages did not open", "Open them by hand"),
    ("Acuity Scheduling", "Has Korean been added?", "The help page did not open; the list is from an excerpt",
     "Open the help page by hand"),
    ("Zoho Bookings", "Is the list of 9 languages current?", "It is an undated community post", "Ask Zoho"),
]

INK, MUTED, HEAD, LINE = "1F2933", "616E7C", "17475A", "D5DBE1"
GREEN, AMBER, RED, GREY, BLUE = "DCEFE1", "FBEBC8", "F6DCD8", "EBEDEF", "0B5CAD"
THIN = Border(bottom=Side(style="thin", color=LINE))


def result(tool):
    pay, text, korean = tool[7:10]
    if korean == "Yes":
        return SHORT if pay == "Yes" and text != "Not found" else CHECK
    return OUT if korean in ("No", "Likely no") else ASK


def font(size=10, bold=False, color=INK, **kw):
    return Font(name="Calibri", size=size, bold=bold, color=color, **kw)


def put(ws, ref, value, size=10, bold=False, color=INK, fill=None, wrap=True, align="left", fmt=None, border=THIN):
    c = ws[ref]
    c.value, c.font, c.border = value, font(size, bold, color), border or Border()
    c.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap, indent=1 if align == "right" else 0)
    if fill:
        c.fill = PatternFill("solid", fgColor=fill)
    if fmt:
        c.number_format = fmt
    return c


def link(ws, ref, url, text=None):
    c = put(ws, ref, text or url, color=BLUE, wrap=False)
    c.hyperlink = url
    c.font = font(color=BLUE, underline="single")


def headers(ws, row, texts, first="A"):
    for i, text in enumerate(texts):
        put(ws, f"{chr(ord(first) + i)}{row}", text, bold=True, color="FFFFFF", fill=HEAD)
    ws.row_dimensions[row].height = 32


def page(ws, area, widths, freeze=None, title_rows=None):
    for col, width in widths.items():
        ws.column_dimensions[col].width = width
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = freeze
    ws.print_area = area
    ws.print_title_rows = title_rows
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5


def colors(ws, area):
    cell = area.split(":")[0]
    good = ("Yes", "Free plan", SHORT)
    soft = ("Likely yes", "Likely free plan", "Likely paid plan", "Likely extra", "Trial only", "Paid plan", "Costs extra")
    for words, fill in ((good, GREEN), (soft, AMBER), (("No", "Likely no", OUT), RED), (("Not found", ASK), GREY)):
        test = "OR(" + ",".join(f'{cell}="{w}"' for w in words) + ")"
        ws.conditional_formatting.add(area, FormulaRule(formula=[test], fill=PatternFill("solid", bgColor=fill)))


def comparison(ws):
    put(ws, "A1", "20 booking tools side by side", 15, True, HEAD, wrap=False, border=None)
    put(ws, "A2", "Likely = read only in a search excerpt, on another country's page or in an undated post. "
        "Not found = the vendor's site does not say. Full details and links are on the Facts sheet.",
        color=MUTED, wrap=False, border=None)
    headers(ws, 4, ("#", "Tool", "Made for", "Free plan", "Lowest paid price", "Currency", "What the price covers",
                    "Online card payment", "Text reminders", "Korean booking page", "Result", "Worth knowing"))
    for i, t in enumerate(TOOLS, 1):
        r = i + 4
        name, domain, made_for, free, price, currency, basis, pay, text, korean, note = t[:11]
        fmt = "#,##0" if price and float(price).is_integer() else "#,##0.00"
        for col, value in zip("ACDEFGHIJL", (i, made_for, free, "Not shown" if price is None else price, currency, basis,
                                             pay, text, korean, note)):
            put(ws, f"{col}{r}", value, align="right" if col == "E" else "center" if col == "A" else "left",
                fmt=fmt if col == "E" else None, color=MUTED if col in "AG" or value == "Not shown" else INK)
        link(ws, f"B{r}", "https://" + ("www." if domain not in ("simplybook.me", "jane.app", "cal.com", "youcanbook.me")
                                        else "") + domain, name)
        put(ws, f"K{r}", f'=IF(J{r}="Yes",IF(AND(H{r}="Yes",I{r}<>"Not found"),"{SHORT}","{CHECK}"),'
            f'IF(OR(J{r}="No",J{r}="Likely no"),"{OUT}","{ASK}"))', bold=True)
        ws.row_dimensions[r].height = 30
    last = len(TOOLS) + 4
    ws.auto_filter.ref = f"A4:L{last}"
    for area in (f"D5:D{last}", f"H5:H{last}", f"I5:I{last}", f"J5:J{last}", f"K5:K{last}"):
        colors(ws, area)
    page(ws, f"A1:L{last}", dict(A=5, B=20, C=30, D=11, E=13, F=9.5, G=34, H=13, I=15, J=14, K=18, L=54), "C5", "4:4")


def facts(ws):
    put(ws, "A1", "Every answer with its link", 15, True, HEAD, wrap=False, border=None)
    put(ws, "A2", "Vendor page = opened and read. Search excerpt = the page did not open, so only the vendor's text in the "
        "search result was read. No page found = nothing on the vendor's site answers it.", color=MUTED, wrap=False, border=None)
    headers(ws, 4, ("Tool", "Question", "Answer", "Detail", "How it was read", "Checked", "Link"))
    r = 5
    for t in TOOLS:
        price = "Not shown" if t[4] is None else f"{t[5]} {t[4]:,.2f}".replace(".00", "")
        for question, answer, (detail, url, how) in zip(QUESTIONS, (t[3], price, *t[7:10]), t[11:]):
            for col, value in zip("ABCDEF", (t[0], question, answer, detail, how, CHECKED)):
                put(ws, f"{col}{r}", value, bold=col == "A", fmt="d mmm yyyy" if col == "F" else None,
                    color=MUTED if col == "F" else INK)
            link(ws, f"G{r}", url)
            r += 1
    ws.auto_filter.ref = f"A4:G{r - 1}"
    ws.conditional_formatting.add(f"E5:E{r - 1}", FormulaRule(
        formula=[f'E5="{EXCERPT}"'], fill=PatternFill("solid", bgColor=AMBER)))
    ws.conditional_formatting.add(f"E5:E{r - 1}", FormulaRule(
        formula=[f'E5="{NONE}"'], fill=PatternFill("solid", bgColor=GREY)))
    page(ws, f"A1:G{r - 1}", dict(A=20, B=20, C=16, D=62, E=16, F=12, G=70), "C5", "4:4")


def to_confirm(ws):
    put(ws, "A1", "Still open: ask before paying", 15, True, HEAD, wrap=False, border=None)
    put(ws, "A2", "What the vendors' own pages left open or say two ways. The shortlist comes first.",
        color=MUTED, wrap=False, border=None)
    headers(ws, 4, ("Tool", "Question", "What the pages say", "How to settle it"))
    for r, row in enumerate(TO_CONFIRM, 5):
        for col, value in zip("ABCD", row):
            put(ws, f"{col}{r}", value, bold=col == "A")
        ws.row_dimensions[r].height = 30
    page(ws, f"A1:D{len(TO_CONFIRM) + 4}", dict(A=30, B=42, C=62, D=42), "B5", "4:4")


def summary(ws):
    last = len(TOOLS) + 4
    col = {q: f"Comparison!${c}$5:${c}${last}" for q, c in zip(QUESTIONS, "DEHIJ")}
    res = f"Comparison!$K$5:$K${last}"
    put(ws, "A1", "Online booking for a small salon: 20 tools compared", 18, True, HEAD, wrap=False, border=None)
    put(ws, "A2", "Practice sample. The salon is made up. The tools are real, and the facts come from each vendor's own site "
        "on 22 December 2026. Prices change, so open the link before you buy.", color=MUTED, wrap=False, border=None)
    put(ws, "A4", "The brief", 12, True, HEAD, border=None)
    put(ws, "A5", "A three-chair hair salon in Los Angeles with many Korean-speaking customers wants online booking. "
        "It needs a booking page in Korean, online card payment and text reminders, for as little a month as possible.",
        border=None)
    ws.merge_cells("A5:G5")
    ws.row_dimensions[5].height = 32
    put(ws, "A7", "The answer", 12, True, HEAD, border=None)
    put(ws, "A8", "Start with Setmore. Its free plan covers four people, takes card payment and sends email reminders, and "
        "Korean is on its list of booking page languages. Text reminders need Pro. Picktime costs less per person, but its "
        "pricing page ties booking page languages to a plan with a 10-user minimum, so ask before you choose it.", border=None)
    ws.merge_cells("A8:G8")
    ws.row_dimensions[8].height = 48

    put(ws, "A10", "What the two would cost", 12, True, HEAD, border=None)
    put(ws, "E10", "People who take bookings", color=MUTED, align="right", border=None, wrap=False)
    put(ws, "F10", 3, 12, True, BLUE, "EAF2FB", align="center", fmt="0")
    headers(ws, 11, ("Plan", "Price per user a month", "Fewest users billed", "Users billed", "USD a month",
                     "Text reminders", "Ask first"))
    plans = (
        ("Setmore Pro", 5, 1, "500 credits a month per person", "Do texts reach US numbers?"),
        ("Picktime Starter", 3, 1, "50 credits a month", "Is the Korean page included?"),
        ("Picktime Pro", 2.25, 10, "Included; amount not checked", "Is this the plan with Korean?"),
    )
    for r, (plan, price, fewest, texts, ask) in enumerate(plans, 12):
        put(ws, f"A{r}", plan, bold=True)
        put(ws, f"B{r}", price, align="right", fmt="0.00")
        put(ws, f"C{r}", fewest, align="right")
        put(ws, f"D{r}", f"=MAX($F$10,C{r})", align="right")
        put(ws, f"E{r}", f"=B{r}*D{r}", bold=True, align="right", fmt="#,##0.00")
        put(ws, f"F{r}", texts)
        put(ws, f"G{r}", ask)
        ws.row_dimensions[r].height = 30
    put(ws, "A15", "Prices are for yearly billing. Change the blue number to match the salon.", color=MUTED, wrap=False,
        border=None)

    put(ws, "A17", "All 20 at a glance", 12, True, HEAD, border=None)
    headers(ws, 18, ("Result", "Tools", "What it means"))
    for r, (label, meaning) in enumerate((
            (SHORT, "Korean booking page, card payment and texts are all on the vendor's own pages"),
            (ASK, "Everything else may fit, but no page says whether customers can book in Korean"),
            (OUT, "The vendor's list of languages leaves Korean out")), 19):
        put(ws, f"A{r}", label, bold=True)
        put(ws, f"B{r}", f'=COUNTIF({res},A{r})', align="right")
        put(ws, f"C{r}", meaning, wrap=False)
        ws.merge_cells(f"C{r}:G{r}")
        ws.row_dimensions[r].height = 20
    ws.merge_cells("C18:G18")
    colors(ws, "A19:A21")

    headers(ws, 23, ("Question", "Yes", "Meaning of yes"))
    ws.merge_cells("C23:G23")
    for r, (question, formula, meaning) in enumerate((
            ("Free plan", f'=COUNTIF({col["Free plan"]},"Yes")', "A plan that stays free, not a trial"),
            ("Online card payment", f'=COUNTIF({col["Online card payment"]},"Yes")',
             "On at least one plan, read on the vendor's page"),
            ("Texts on a free plan", f'=COUNTIF({col["Text reminders"]},"Free plan")', "Read on the vendor's page"),
            ("Price shown", f'=COUNT({col["Lowest paid price"]})', "A price for the cheapest paid plan is public"),
            ("Korean booking page", f'=COUNTIF({col["Korean booking page"]},"Yes")',
             "Korean is on the vendor's list of booking page languages")), 24):
        put(ws, f"A{r}", question, bold=True)
        put(ws, f"B{r}", formula, align="right")
        put(ws, f"C{r}", meaning, wrap=False)
        ws.merge_cells(f"C{r}:G{r}")
        ws.row_dimensions[r].height = 20
    page(ws, "A1:G28", dict(A=24, B=14, C=14, D=12, E=14, F=30, G=32))


def build(path):
    wb = Workbook()
    summary(wb.active)
    wb.active.title = "Summary"
    for name, fill in (("Comparison", comparison), ("Facts", facts), ("To confirm", to_confirm)):
        fill(wb.create_sheet(name))
    wb.properties.creator = wb.properties.lastModifiedBy = ""  # no author names in the file
    wb.properties.title = "Online booking tools compared (practice sample)"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def selftest():
    assert len(TOOLS) == 20 and len({t[0] for t in TOOLS}) == 20
    for t in TOOLS:
        name, domain = t[:2]
        assert len(t) == 16, name
        for question, answer in zip(QUESTIONS, (t[3], None, *t[7:10])):
            assert answer is None or answer in ALLOWED[question], (name, question, answer)
        assert (t[4] is None) == (t[5] == ""), name
        for (detail, url, how), answer in zip(t[11:], (t[3], t[4], *t[7:10])):
            host = urlparse(url).hostname
            assert host == domain or host.endswith("." + domain) or host == OTHER_HOSTS.get(name), (name, url)
            assert detail and how in (OPENED, EXCERPT, NONE), (name, detail)
            if how == EXCERPT:  # an answer that rests on an excerpt must never read as certain
                assert str(answer).startswith("Likely"), (name, answer)
            if how == NONE:
                assert answer in (None, "Not found"), (name, answer)
    counts = Counter(map(result, TOOLS))
    assert counts == {SHORT: 2, ASK: 13, OUT: 5}, counts
    assert [t[0] for t in TOOLS if result(t) == SHORT] == ["Setmore", "Picktime"]
    assert f"The {counts[ASK]} marked" in TO_CONFIRM[4][0]
    names = {t[0] for t in TOOLS}
    assert all(row[0] in names or row[0].startswith("The ") for row in TO_CONFIRM)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.xlsx"
        build(path)
        wb = load_workbook(path)
        assert wb.sheetnames == ["Summary", "Comparison", "Facts", "To confirm"]
        assert wb["Facts"].max_row == 4 + 5 * len(TOOLS)
        assert all(wb["Facts"][f"G{r}"].hyperlink for r in range(5, wb["Facts"].max_row + 1))
        with zipfile.ZipFile(path) as z:
            core = z.read("docProps/core.xml").decode()
            assert not re.search(r"<(dc:creator|cp:lastModifiedBy)>[^<]", core)
    print("selftest ok:", dict(counts))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        out = Path(__file__).parent / "sample" / "booking_tools_research.xlsx"
        build(out)
        print("wrote", out)
