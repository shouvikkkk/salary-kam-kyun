"""Command line: compare two payslips, or check one.

    python -m salary_kam_kyun compare september.txt october.txt
    python -m salary_kam_kyun check october.txt
    python -m salary_kam_kyun compare a.txt b.txt --format json

Exit codes: 0 = difference fully explained / checks clean,
1 = something unexplained or a check warned, 2 = input problem.
"""

import argparse
import json
import sys
from decimal import Decimal

from . import __version__
from .checks import check_arithmetic, check_pf
from .explain import compare
from .parse import parse_payslip


def _read(path):
    with open(path, "rb") as f:
        raw = f.read()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _fmt(amount):
    return f"Rs {amount:,.0f}"


def _signed(amount):
    sign = "+" if amount > 0 else ("-" if amount < 0 else "")
    return f"{sign}Rs {abs(amount):,.0f}"


def _render_compare(report, old, new):
    lines = []
    old_name = report.old_label or "last month"
    new_name = report.new_label or "this month"
    lines.append(f"Take-home: {_fmt(report.net_old)} ({old_name}) -> "
                 f"{_fmt(report.net_new)} ({new_name})")
    if report.net_diff == 0:
        lines.append("No change in take-home pay.")
    elif report.net_diff < 0:
        lines.append(f"Your salary is {_fmt(-report.net_diff)} LESS this month.")
    else:
        lines.append(f"Your salary is {_fmt(report.net_diff)} MORE this month.")
    lines.append("")
    if report.causes:
        lines.append("Where the difference comes from (biggest first):")
        for cause in report.causes:
            tag = " [one-time]" if cause.one_time else ""
            lines.append(f"  {_signed(cause.delta):>12}  {cause.component}{tag}")
            lines.append(f"               {cause.explanation}")
    if report.lop:
        lines.append("")
        lines.append(f"Loss-of-pay check: your earnings look prorated to "
                     f"{report.lop.ratio:.0%} of last month, which fits "
                     f"about {report.lop.days_30:g} unpaid days on a 30-day "
                     "basis. If you took unpaid leave, that is the reason; "
                     "if not, ask payroll for your attendance record.")
    if report.unexplained != 0:
        lines.append("")
        lines.append(f"Unexplained remainder: {_signed(report.unexplained)}. "
                     "The lines you typed do not fully add up to the "
                     "take-home difference — a component may be missing "
                     "from one of the files.")
    for slip, name in ((old, old_name), (new, new_name)):
        findings = check_arithmetic(slip)
        pf = check_pf(slip)
        if pf:
            findings = findings + [pf]
        for f in findings:
            mark = "OK " if f.severity == "ok" else "WARN"
            lines.append(f"[{mark}] ({name}) {f.message}")
    return "\n".join(lines)


def _report_dict(report, findings=()):
    return {
        "old_label": report.old_label,
        "new_label": report.new_label,
        "net_old": str(report.net_old),
        "net_new": str(report.net_new),
        "net_diff": str(report.net_diff),
        "unexplained": str(report.unexplained),
        "lop": ({"ratio": report.lop.ratio, "days_30": report.lop.days_30}
                if report.lop else None),
        "causes": [
            {"component": c.component, "side": c.side, "old": str(c.old),
             "new": str(c.new), "delta": str(c.delta),
             "one_time": c.one_time, "explanation": c.explanation}
            for c in report.causes
        ],
        "findings": [
            {"slip": name, "severity": f.severity, "message": f.message}
            for name, f in findings
        ],
    }


def _load(path):
    try:
        text = _read(path)
    except OSError as e:
        print(f"Cannot read {path}: {e.strerror or e}", file=sys.stderr)
        return None
    slip = parse_payslip(text)
    if not slip.earnings and not slip.deductions:
        print(f"No payslip lines found in {path}. Expected lines like "
              "'Basic Pay: 25000'.", file=sys.stderr)
        return None
    return slip


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="salary-kam-kyun",
        description="Find out why this month's salary is less — compares two "
                    "payslips and explains every rupee difference in plain words.")
    parser.add_argument("--version", action="version",
                        version=f"salary-kam-kyun {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    cmp_p = sub.add_parser("compare", help="compare two payslips (old, new)")
    cmp_p.add_argument("old")
    cmp_p.add_argument("new")
    cmp_p.add_argument("--format", choices=("text", "json"), default="text")
    chk_p = sub.add_parser("check", help="check one payslip's maths and PF")
    chk_p.add_argument("file")
    chk_p.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    if args.command == "check":
        slip = _load(args.file)
        if slip is None:
            return 2
        findings = check_arithmetic(slip)
        pf = check_pf(slip)
        if pf:
            findings = findings + [pf]
        if args.format == "json":
            print(json.dumps(
                {"label": slip.label, "net": str(slip.effective_net()),
                 "findings": [{"severity": f.severity, "message": f.message}
                              for f in findings]}, indent=2))
        else:
            print(f"Payslip: {slip.label or args.file}")
            print(f"Take-home (computed): {_fmt(slip.effective_net())}")
            for f in findings:
                mark = "OK " if f.severity == "ok" else "WARN"
                print(f"[{mark}] {f.message}")
            if not findings:
                print("[OK ] The slip adds up.")
        return 1 if any(f.severity == "warn" for f in findings) else 0

    old = _load(args.old)
    new = _load(args.new)
    if old is None or new is None:
        return 2
    report = compare(old, new)
    findings = []
    for slip, name in ((old, report.old_label or "last month"),
                       (new, report.new_label or "this month")):
        slip_findings = check_arithmetic(slip)
        pf = check_pf(slip)
        if pf:
            slip_findings = slip_findings + [pf]
        findings.extend((name, f) for f in slip_findings)
    if args.format == "json":
        print(json.dumps(_report_dict(report, findings), indent=2))
    else:
        print(_render_compare(report, old, new))
    warned = any(f.severity == "warn" for _, f in findings)
    return 1 if report.unexplained != 0 or warned else 0


if __name__ == "__main__":
    sys.exit(main())
