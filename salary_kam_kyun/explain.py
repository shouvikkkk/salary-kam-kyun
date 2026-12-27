"""Compare two payslips and explain the take-home difference in plain words.

Every changed line becomes a "cause" with its rupee impact on take-home
pay. Known Indian payroll patterns get a specific explanation (EPF wage
ceiling change, new PF coverage, ESI starting/stopping at the Rs 21,000
coverage limit, loss-of-pay proration, one-time arrears, TDS jumps);
anything else gets an honest generic line.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from .checks import (ESI_CEILING, OLD_CEILING, NEW_CEILING, PF_RATE,
                     basic_da)

ONE_TIME_EARNINGS = {"Bonus", "Incentive", "Arrears"}
ONE_TIME_DEDUCTIONS = {"PF Arrears", "Recovery"}


@dataclass
class Cause:
    component: str
    side: str  # "earning" | "deduction"
    old: Decimal
    new: Decimal
    delta: Decimal  # impact on take-home pay (negative = less in hand)
    explanation: str
    one_time: bool = False


@dataclass
class LopEstimate:
    ratio: float
    days_30: float
    days_calendar: float = None


@dataclass
class Report:
    old_label: str
    new_label: str
    net_old: Decimal
    net_new: Decimal
    net_diff: Decimal
    causes: list = field(default_factory=list)
    unexplained: Decimal = Decimal("0")
    lop: LopEstimate = None


def _fmt(amount):
    return f"Rs {amount:,.0f}"


def _pf_explanation(old_pf, new_pf, new_slip):
    basic, da = basic_da(new_slip)
    wages = basic + da
    if old_pf == 0:
        return ("PF deduction is new this month. Since 17 Sep 2026 the EPF "
                "wage ceiling is Rs 25,000, so employees earning up to that "
                "must be covered — about 51 lakh people were brought in. "
                "This money is not lost; it goes to your PF account.")
    if (wages > OLD_CEILING and abs(old_pf - OLD_CEILING * PF_RATE) <= 2
            and abs(new_pf - min(wages, NEW_CEILING) * PF_RATE) <= 2):
        return ("PF went up because the EPF wage ceiling rose from Rs 15,000 "
                "to Rs 25,000 on 17 Sep 2026. Your PF is now 12% of a bigger "
                "amount, so take-home falls but your PF savings grow faster. "
                "This is the new normal, not a one-month cut.")
    if new_pf > old_pf:
        return ("PF deduction increased. PF is 12% of Basic + DA (capped at "
                "the wage ceiling for many employers). If your Basic rose, "
                "or your employer switched from the capped pattern to full "
                "Basic, PF rises with it.")
    return ("PF deduction decreased. PF is 12% of Basic + DA, so this "
            "usually follows a lower Basic (for example loss-of-pay days) "
            "or a switch to the capped pattern.")


def _esi_explanation(old_esi, new_esi, new_slip):
    if old_esi == 0:
        return ("ESI deduction is new this month. ESI covers employees "
                "earning up to Rs 21,000 a month: you pay 0.75% of wages "
                "and your employer adds 3.25% on top, for medical care "
                "and cash benefits for you and your family. If you just "
                "joined or your pay came within the limit, this is "
                "expected — check you got your ESI (IP) number.")
    if new_esi == 0:
        return ("ESI stopped this month. That usually means your wages "
                "went above the Rs 21,000 coverage limit and a new "
                "contribution period started (April or October), so you "
                "moved out of ESI. Your take-home rises, but the ESI "
                "medical cover ends too — ask payroll what replaces it.")
    if new_slip.computed_gross() > ESI_CEILING:
        return ("ESI changed with your wages (your share is 0.75%). Your "
                "gross is now above the Rs 21,000 coverage limit, but "
                "ESI continues until the current contribution period "
                "ends (September or March) if you crossed the limit "
                "after it started.")
    return ("ESI changed with your wages: your share is 0.75% of wages, "
            "so it rises and falls with your pay. Your employer adds "
            "3.25% on top; that part never comes out of your salary.")


def _detect_lop(old, new):
    old_basic = old.earnings.get("Basic")
    new_basic = new.earnings.get("Basic")
    if not old_basic or not new_basic or new_basic >= old_basic:
        return None
    ratio = float(new_basic / old_basic)
    if ratio < 0.5 or ratio > 0.99:
        return None
    # Proration check: at least one other earning shrank by a similar ratio.
    others = [k for k in old.earnings if k != "Basic" and k in new.earnings
              and old.earnings[k] > 0]
    similar = [k for k in others
               if abs(float(new.earnings[k] / old.earnings[k]) - ratio) < 0.03]
    if others and not similar:
        return None
    return LopEstimate(ratio=ratio, days_30=round((1 - ratio) * 30, 1))


def compare(old, new):
    causes = []

    def add(component, side, old_v, new_v):
        if old_v == new_v:
            return
        delta = (new_v - old_v) if side == "earning" else (old_v - new_v)
        one_time = component in (ONE_TIME_EARNINGS if side == "earning"
                                 else ONE_TIME_DEDUCTIONS)
        if component == "PF":
            explanation = _pf_explanation(old_v, new_v, new)
        elif component == "ESI":
            explanation = _esi_explanation(old_v, new_v, new)
        elif component == "PF Arrears" or component == "Arrears":
            explanation = ("Arrears are a one-time back-dated adjustment. "
                           "When the EPF ceiling changed on 17 Sep 2026, many "
                           "employers recovered the extra PF for the rest of "
                           "September in the next payslip. It should not "
                           "repeat next month.")
            one_time = True
        elif component == "TDS":
            explanation = ("Income tax (TDS) changed. TDS is spread over the "
                           "year, so it jumps when payroll recalculates — "
                           "for example after a bonus, a regime switch, or "
                           "investment proofs being accepted or rejected. "
                           "This tool does not recompute your full tax; if "
                           "the jump looks wrong, ask payroll for the tax "
                           "calculation sheet.")
        elif component == "PT":
            explanation = ("Professional Tax changed. PT is a state tax "
                           "capped at Rs 2,500 per year by law; some states "
                           "charge more in one month (for example February "
                           "in Maharashtra) to stay under the cap.")
        elif component in ONE_TIME_EARNINGS and new_v == 0:
            explanation = (f"{component} was paid last month and not this "
                           "month. It is a one-time payment, not part of "
                           "your regular salary.")
            one_time = True
        elif old_v == 0:
            explanation = f"{component} is a new {'earning' if side == 'earning' else 'deduction'} this month."
        elif new_v == 0:
            explanation = f"{component} stopped this month."
        else:
            explanation = (f"{component} went from {_fmt(old_v)} to "
                           f"{_fmt(new_v)}.")
        causes.append(Cause(component, side, old_v, new_v, delta,
                            explanation, one_time))

    for name in sorted(set(old.earnings) | set(new.earnings)):
        add(name, "earning", old.earnings.get(name, Decimal("0")),
            new.earnings.get(name, Decimal("0")))
    for name in sorted(set(old.deductions) | set(new.deductions)):
        add(name, "deduction", old.deductions.get(name, Decimal("0")),
            new.deductions.get(name, Decimal("0")))

    causes.sort(key=lambda c: abs(c.delta), reverse=True)
    net_old, net_new = old.effective_net(), new.effective_net()
    net_diff = net_new - net_old
    explained = sum((c.delta for c in causes), Decimal("0"))
    return Report(old_label=old.label, new_label=new.label,
                  net_old=net_old, net_new=net_new, net_diff=net_diff,
                  causes=causes, unexplained=net_diff - explained,
                  lop=_detect_lop(old, new))
