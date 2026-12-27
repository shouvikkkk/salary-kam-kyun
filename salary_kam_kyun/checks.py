"""Sanity checks on a single payslip: arithmetic, PF and ESI patterns.

The checks never declare a legal violation. They only say which common
pattern a deduction matches. PF: 12% of (Basic + DA) capped at the old
Rs 15,000 ceiling, capped at the new Rs 25,000 ceiling (from 17 Sep 2026),
or 12% of full Basic + DA. ESI: the employee's 0.75% share on gross
wages (the long-standing payroll practice) or on "wages" as the Code on
Social Security defines them since 21 Nov 2025 (total pay minus HRA,
conveyance, overtime and similar exclusions, never below half of total
pay). "unknown" means: ask payroll.
"""

import math
from dataclasses import dataclass
from decimal import Decimal

OLD_CEILING = Decimal("15000")
NEW_CEILING = Decimal("25000")
PF_RATE = Decimal("0.12")
ESI_RATE = Decimal("0.0075")        # employee share; employer pays 3.25%
ESI_EMPLOYER_RATE = Decimal("0.0325")
ESI_CEILING = Decimal("21000")      # coverage up to this monthly wage
TOLERANCE = Decimal("2")  # payroll rounds to whole rupees


@dataclass
class Finding:
    severity: str  # "ok" | "warn"
    message: str


def _close(a, b):
    return abs(a - b) <= TOLERANCE


def pf_pattern(basic, da, pf):
    wages = basic + da
    if _close(pf, wages * PF_RATE):
        return "full"
    if wages > NEW_CEILING and _close(pf, NEW_CEILING * PF_RATE):
        return "capped-25000"
    if wages > OLD_CEILING and _close(pf, OLD_CEILING * PF_RATE):
        return "capped-15000"
    return "unknown"


PATTERN_WORDS = {
    "full": "12% of your full Basic + DA",
    "capped-25000": "12% of Rs 25,000 (the new EPF wage ceiling from 17 Sep 2026)",
    "capped-15000": "12% of Rs 15,000 (the old EPF wage ceiling)",
}


def basic_da(slip):
    """(Basic, DA) for the PF check; a combined 'Basic + DA' line counts
    as the full wage amount when there is no separate Basic line."""
    basic = slip.earnings.get("Basic", Decimal("0"))
    da = slip.earnings.get("DA", Decimal("0"))
    if basic == 0 and "Basic + DA" in slip.earnings:
        return slip.earnings["Basic + DA"], Decimal("0")
    return basic, da


def check_pf(slip):
    pf = slip.deductions.get("PF")
    if pf is None:
        return None
    basic, da = basic_da(slip)
    if basic == 0:
        return Finding("warn", "PF is deducted but no Basic pay line was found, "
                               "so the 12% check could not run.")
    pattern = pf_pattern(basic, da, pf)
    if pattern == "unknown":
        expected_full = (basic + da) * PF_RATE
        return Finding(
            "warn",
            f"PF Rs {pf:,.0f} does not match 12% of Basic + DA "
            f"(Rs {expected_full:,.0f}) or either ceiling cap "
            f"(Rs 1,800 / Rs 3,000). Ask payroll how it was calculated.")
    return Finding("ok", f"PF Rs {pf:,.0f} = {PATTERN_WORDS[pattern]}. That is a "
                         "normal pattern.")


# Earnings the Code on Social Security leaves out of "wages" that a
# payslip names plainly enough to recognise. Anything else stays in.
_ESI_EXCLUDED = ("HRA", "Conveyance", "Overtime")


def esi_wage_bases(slip):
    """(gross, code_wages) — the two amounts payrolls apply 0.75% to."""
    gross = slip.computed_gross()
    excluded = sum((slip.earnings.get(name, Decimal("0"))
                    for name in _ESI_EXCLUDED), Decimal("0"))
    # Code wages are never below half of total pay (the 50% add-back).
    code_wages = max(gross - excluded, gross / 2)
    return gross, code_wages


def _esi_expected(wages):
    # Each share is rounded up to the next rupee.
    return Decimal(math.ceil(wages * ESI_RATE))


def check_esi(slip):
    esi = slip.deductions.get("ESI")
    if esi is None:
        return None
    gross, code_wages = esi_wage_bases(slip)
    if gross == 0:
        return Finding("warn", "ESI is deducted but no earning lines were "
                               "found, so the 0.75% check could not run.")
    on_gross = _esi_expected(gross)
    on_code = _esi_expected(code_wages)
    if _close(esi, on_gross):
        pattern = f"0.75% of your gross pay (Rs {gross:,.0f})"
    elif _close(esi, on_code):
        pattern = (f"0.75% of your wages under the new labour code "
                   f"(Rs {code_wages:,.0f} — total pay without HRA, "
                   "conveyance and overtime, at least half of total pay)")
    else:
        hint = ""
        combined = Decimal(math.ceil(gross * (ESI_RATE + ESI_EMPLOYER_RATE)))
        if _close(esi, combined):
            hint = (" It is close to 4% of gross — your 0.75% plus the "
                    "employer's 3.25% together. The employer's share "
                    "should not come out of your salary.")
        return Finding(
            "warn",
            f"ESI Rs {esi:,.0f} does not match 0.75% of gross pay "
            f"(Rs {on_gross:,.0f}) or of code wages (Rs {on_code:,.0f})."
            f"{hint} Ask payroll how it was calculated.")
    note = ""
    if gross > ESI_CEILING:
        note = (" Your gross is above the usual Rs 21,000 ESI coverage "
                "limit; that is normal if you crossed it after the "
                "contribution period started (April or October) — ESI "
                "then continues until that period ends — or if the "
                "Rs 25,000 limit for persons with disability applies.")
    return Finding("ok", f"ESI Rs {esi:,.0f} = {pattern}. That is a "
                         f"normal pattern.{note}")


def check_arithmetic(slip):
    findings = []
    if slip.gross is not None and not _close(slip.gross, slip.computed_gross()):
        findings.append(Finding(
            "warn",
            f"Total Earnings on the slip is Rs {slip.gross:,.0f} but the "
            f"earning lines add up to Rs {slip.computed_gross():,.0f}."))
    if (slip.total_deductions is not None
            and not _close(slip.total_deductions, slip.computed_deductions())):
        findings.append(Finding(
            "warn",
            f"Total Deductions on the slip is Rs {slip.total_deductions:,.0f} "
            f"but the deduction lines add up to Rs {slip.computed_deductions():,.0f}."))
    if slip.net is not None and not _close(slip.net, slip.computed_net()):
        findings.append(Finding(
            "warn",
            f"Net Pay on the slip is Rs {slip.net:,.0f} but earnings minus "
            f"deductions comes to Rs {slip.computed_net():,.0f}. "
            "A line may be missing from what you typed."))
    return findings
