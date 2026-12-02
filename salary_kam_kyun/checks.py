"""Sanity checks on a single payslip: arithmetic and the PF pattern.

The PF check never declares a legal violation. It only says which common
pattern the deduction matches: 12% of (Basic + DA) capped at the old
Rs 15,000 ceiling, capped at the new Rs 25,000 ceiling (from 17 Sep 2026),
or 12% of full Basic + DA. "unknown" means: ask payroll.
"""

from dataclasses import dataclass
from decimal import Decimal

OLD_CEILING = Decimal("15000")
NEW_CEILING = Decimal("25000")
PF_RATE = Decimal("0.12")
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
