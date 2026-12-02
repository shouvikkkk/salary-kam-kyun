# Changelog

## 0.2.0 — 2026-12-02

Real payslip labels no longer triple your salary.

- Recognises more total labels: `Gross Earnings`, `Total Gross`,
  `Gross Total`, `Gross Amount` as the gross total, and
  `Net Salary Payable`, `Take Home Salary`, `Take Home Pay`,
  `Net Payable`, `Net Amount` as take-home pay. Before this, those
  lines were counted as earnings, so a Rs 33,200 salary could be
  reported as Rs 101,400 and the maths check never ran.
- Employer PF/ESI lines (`Employer PF`, `Employer Contribution`, ...)
  are ignored — the employer's share is not your earning or deduction.
- A combined `Basic + DA` line now feeds the PF 12% check (and the
  EPF-ceiling explanation) instead of reporting "no Basic pay line".
- `=` works as a separator: `Basic Pay = 25000`.
- CSV column order is read from the header, so
  `component,type,amount` works as well as `component,amount,type`.
- `compare` now exits 1 when a check warns (as the README always
  promised), and `--format json` includes the `findings` list.

## 0.1.0 — 2026-11-30

First release: compare two payslips and explain every rupee of the
take-home difference in plain words (EPF wage-ceiling change, new PF
coverage, loss-of-pay proration, one-time arrears, TDS jumps), with
arithmetic and PF-pattern checks on each slip.
