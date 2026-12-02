"""Parse a payslip from plain text or CSV into earnings and deductions.

Accepted input, one component per line:

    Basic Pay: 25,000
    HRA - 10000
    PF 1800

or CSV (header optional):

    component,amount,type
    Basic Pay,25000,earning
    PF,1800,deduction

Section headers ("Earnings" / "Deductions") set the side for following
lines; without them, known deduction names (PF, PT, TDS, ...) are treated
as deductions and everything else as earnings.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

ALIASES = {
    "basic": "Basic", "basic pay": "Basic", "basic salary": "Basic", "bp": "Basic",
    "da": "DA", "dearness allowance": "DA",
    "hra": "HRA", "house rent allowance": "HRA", "house rent": "HRA",
    "conveyance": "Conveyance", "conveyance allowance": "Conveyance",
    "medical": "Medical Allowance", "medical allowance": "Medical Allowance",
    "special allowance": "Special Allowance", "spl allowance": "Special Allowance",
    "bonus": "Bonus", "incentive": "Incentive", "performance bonus": "Bonus",
    "arrears": "Arrears", "arrear": "Arrears",
    "pf": "PF", "epf": "PF", "provident fund": "PF", "employee pf": "PF",
    "employees provident fund": "PF",
    "pt": "PT", "professional tax": "PT", "prof tax": "PT",
    "tds": "TDS", "income tax": "TDS", "tax deducted at source": "TDS",
    "esi": "ESI", "esic": "ESI",
    "lop": "LOP", "loss of pay": "LOP",
    "recovery": "Recovery", "advance recovery": "Recovery",
    "loan": "Loan", "loan recovery": "Loan",
    "pf arrears": "PF Arrears", "epf arrears": "PF Arrears",
    "basic + da": "Basic + DA", "basic+da": "Basic + DA",
}

DEDUCTION_NAMES = {
    "PF", "PT", "TDS", "ESI", "LOP", "Recovery", "Loan", "PF Arrears",
}

GROSS_NAMES = {"total earnings", "gross", "gross pay", "gross salary",
               "total earning", "earnings total", "gross earnings",
               "total gross", "gross total", "gross amount"}
DEDUCTION_TOTAL_NAMES = {"total deductions", "total deduction", "deductions total"}
NET_NAMES = {"net pay", "net salary", "take home", "take-home", "net",
             "amount credited", "in hand", "in-hand", "net salary payable",
             "take home salary", "take home pay", "net payable", "net amount"}

# The employer's share of PF/ESI is not the employee's earning or
# deduction, so these lines are ignored rather than counted.
IGNORED_NAMES = {"employer pf", "employer epf", "employer contribution",
                 "employers pf", "employer esi", "employer esic"}


def canonical_name(name):
    cleaned = re.sub(r"\s+", " ", name.strip().strip(":").strip())
    return ALIASES.get(cleaned.lower(), cleaned)


def parse_amount(text):
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1]
    s = s.replace("₹", " ").replace(",", "").strip()
    s = re.sub(r"^(rs\.?|inr)\s*", "", s, flags=re.I)
    s = re.sub(r"/-\s*$", "", s).strip()
    if s.startswith("-"):
        negative = True
        s = s[1:].strip()
    try:
        value = Decimal(s)
    except InvalidOperation:
        return None
    return -value if negative else value


@dataclass
class Payslip:
    label: str = ""
    earnings: dict = field(default_factory=dict)
    deductions: dict = field(default_factory=dict)
    gross: Decimal = None
    total_deductions: Decimal = None
    net: Decimal = None

    def computed_gross(self):
        return sum(self.earnings.values(), Decimal("0"))

    def computed_deductions(self):
        return sum(self.deductions.values(), Decimal("0"))

    def computed_net(self):
        return self.computed_gross() - self.computed_deductions()

    def effective_net(self):
        return self.net if self.net is not None else self.computed_net()


def _place(slip, raw_name, amount, side=None):
    lowered = re.sub(r"\s+", " ", raw_name.strip().lower()).strip(":").strip()
    if lowered in IGNORED_NAMES:
        return
    if lowered in GROSS_NAMES:
        slip.gross = amount
        return
    if lowered in DEDUCTION_TOTAL_NAMES:
        slip.total_deductions = amount
        return
    if lowered in NET_NAMES:
        slip.net = amount
        return
    name = canonical_name(raw_name)
    if side is None:
        side = "deduction" if name in DEDUCTION_NAMES else "earning"
    target = slip.deductions if side == "deduction" else slip.earnings
    target[name] = target.get(name, Decimal("0")) + amount


def _parse_csv(text, slip):
    rows = [r for r in csv.reader(io.StringIO(text)) if any(c.strip() for c in r)]
    if not rows:
        return False
    # Column order: component,amount,type unless a header row says
    # otherwise (exports also come as component,type,amount).
    name_i, amount_i, type_i = 0, 1, 2
    header = [c.strip().lower() for c in rows[0]]
    name_cols = ("component", "name", "item")
    if "amount" in header and any(h in name_cols for h in header):
        name_i = next(i for i, h in enumerate(header) if h in name_cols)
        amount_i = header.index("amount")
        type_i = header.index("type") if "type" in header else None
        rows = rows[1:]
        if not rows:
            return False
    # Heuristic: CSV if most rows have an amount cell that parses as money.
    money_rows = sum(1 for r in rows
                     if len(r) > amount_i and parse_amount(r[amount_i]) is not None)
    if money_rows < max(1, len(rows) // 2):
        return False
    for row in rows:
        if len(row) <= max(name_i, amount_i):
            continue
        amount = parse_amount(row[amount_i])
        if amount is None:
            continue  # header row
        side = None
        if type_i is not None and len(row) > type_i:
            t = row[type_i].strip().lower()
            if t in ("deduction", "deductions", "ded", "d"):
                side = "deduction"
            elif t in ("earning", "earnings", "earn", "e"):
                side = "earning"
            elif t == "net":
                slip.net = amount
                continue
        _place(slip, row[name_i], amount, side)
    return True


_LINE_RE = re.compile(r"^(.+?)\s*[:\-–=]\s*(.+)$")
_BARE_RE = re.compile(r"^(.+?)\s+([₹(]?[\d][\d,\.]*\s*(?:/-)?\)?)$")


_MONTHS = {"january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december",
           "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept",
           "oct", "nov", "dec"}
_MONTH_YEAR_RE = re.compile(r"^([A-Za-z]+)\s+((?:19|20)\d{2})$")


def _parse_text(text, slip):
    side = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        my = _MONTH_YEAR_RE.match(line)
        if my and my.group(1).lower() in _MONTHS:
            if not slip.label:
                slip.label = line
            continue
        lowered = line.lower().strip(":").strip()
        if lowered in ("earnings", "earning"):
            side = "earning"
            continue
        if lowered in ("deductions", "deduction"):
            side = "deduction"
            continue
        m = _LINE_RE.match(line) or _BARE_RE.match(line)
        if m:
            amount = parse_amount(m.group(2))
            if amount is not None:
                _place(slip, m.group(1), amount, side)
                continue
        if not slip.label:
            slip.label = line


def parse_payslip(text):
    slip = Payslip()
    # Colon/dash style lines ("Basic Pay: 25,000") mean text mode — the
    # comma inside the amount must not be mistaken for a CSV separator.
    text_like = 0
    for raw in text.splitlines():
        line = raw.strip()
        m = _LINE_RE.match(line) or _BARE_RE.match(line)
        if m and parse_amount(m.group(2)) is not None:
            text_like += 1
    if text_like >= 2:
        _parse_text(text, slip)
    elif not _parse_csv(text, slip):
        _parse_text(text, slip)
    return slip
