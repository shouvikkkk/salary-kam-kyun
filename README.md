# salary-kam-kyun — why is my salary less this month?

Your salary credit is smaller this month, but your CTC did not change.
Nobody told you why. This small tool compares last month's payslip with
this month's and explains, in plain words, where every rupee went.

## The real-life problem

In October 2026, thousands of salaried people in India asked the same
question on Reddit and LinkedIn: *"why is my salary lower even though my
cost-to-company (CTC) stayed exactly the same?"* The reason was the EPF
wage ceiling rising from Rs 15,000 to Rs 25,000 on 17 September 2026 —
PF for many people jumped from Rs 1,800 to Rs 3,000, take-home fell by
Rs 1,200, and October slips also carried one-time arrears for the second
half of September. Most people had no way to see that from the payslip
alone. The standard advice — "put this month's payslip next to last
month's and compare every line" — is exactly what this tool does for you.

## What it does

- Reads two payslips you type or paste as simple text (or CSV).
- Shows the take-home difference and lists every changed line, biggest
  first, with a plain-words explanation.
- Recognises common Indian payroll patterns:
  - **PF up because of the EPF ceiling change** (Rs 15,000 → Rs 25,000,
    17 Sep 2026), including the one-time arrears that followed.
  - **New PF deduction** — you were brought under EPF coverage.
  - **ESI starting, changing or stopping** — ESI covers wages up to
    Rs 21,000 a month (your share 0.75%, employer adds 3.25%). Crossing
    the limit mid-period keeps ESI running until the period ends
    (September or March); it stops when a new period starts.
  - **Loss of pay** — if all your earnings shrank by the same fraction,
    it estimates how many unpaid days that fits.
  - **One-time payments** — bonus/incentive paid last month, arrears,
    recoveries — marked so you don't expect them every month.
  - **TDS jumps** — flagged with what usually causes them.
- Checks each slip's own maths (earnings − deductions = net pay),
  whether PF matches 12% of Basic + DA (capped or full), and whether
  ESI matches your 0.75% share — on gross pay, or on "wages" as the new
  labour code defines them (total pay without HRA, conveyance and
  overtime, never below half of total pay). If ESI looks like your
  share plus the employer's 3.25% together, it says so.
- Tells you honestly if part of the difference is **unexplained** —
  usually a line you forgot to type.

## How to use it

You need Python 3.10 or newer. No installs, no accounts, no internet —
everything runs on your own computer and your salary details never leave it.

1. Make two text files, one per month. Copy the lines from your payslip
   like this (see `examples/september-2026.txt`):

   ```
   September 2026
   Earnings
   Basic Pay: 25,000
   HRA: 10,000
   Special Allowance: 8,000
   Total Earnings: 43,000
   Deductions
   PF: 1,800
   Professional Tax: 200
   TDS: 1,500
   Total Deductions: 3,500
   Net Pay: 39,500
   ```

   CSV also works (`component,amount,type` — see `examples/payslip.csv`;
   `component,type,amount` is fine too, the header decides).
   Amounts can have commas, `Rs`, `₹`, or `/-`; names like `BASIC PAY`,
   `EPF`, `Income Tax` are understood, totals like `Gross Earnings` and
   `Net Salary Payable` are recognised, and `Employer PF` lines are
   ignored (that money is not part of your take-home).

2. Run:

   ```
   python -m salary_kam_kyun compare september.txt october.txt
   ```

3. Read the answer. Real output for the example files in this repo:

   ```
   Take-home: Rs 39,500 (September 2026) -> Rs 37,740 (October 2026)
   Your salary is Rs 1,760 LESS this month.

   Where the difference comes from (biggest first):
        -Rs 1,200  PF
                  PF went up because the EPF wage ceiling rose from Rs 15,000 to Rs 25,000 on 17 Sep 2026. Your PF is now 12% of a bigger amount, so take-home falls but your PF savings grow faster. This is the new normal, not a one-month cut.
          -Rs 560  PF Arrears [one-time]
                  Arrears are a one-time back-dated adjustment. When the EPF ceiling changed on 17 Sep 2026, many employers recovered the extra PF for the rest of September in the next payslip. It should not repeat next month.
   [OK ] (September 2026) PF Rs 1,800 = 12% of Rs 15,000 (the old EPF wage ceiling). That is a normal pattern.
   [OK ] (October 2026) PF Rs 3,000 = 12% of your full Basic + DA. That is a normal pattern.
   ```

   To check a single payslip's maths, PF and ESI, run
   `python -m salary_kam_kyun check october.txt`.
   Add `--format json` to either command for machine-readable output.

Exit codes: `0` = difference fully explained, `1` = something
unexplained or a check warned, `2` = input problem.

## Honest limitations

- **No PDF or photo reading.** You type or paste the lines yourself.
  Reading payslip PDFs reliably needs tools this project deliberately
  avoids so it stays dependency-free and offline.
- **It does not recompute your income tax.** Full TDS depends on your
  regime, declarations and proofs. The tool flags TDS jumps and tells
  you what usually causes them; for the exact tax maths, ask payroll
  for the calculation sheet.
- **It never declares a legal violation.** The PF and ESI checks only
  say which common pattern your deduction matches. "Does not match"
  means *ask payroll*, not *your employer broke the law* — voluntary PF
  above the ceiling is legal and common, and ESI above Rs 21,000 is
  normal until the contribution period ends.
- **Loss-of-pay days are an estimate** on a 30-day basis. Employers
  differ (calendar days vs fixed 30); treat it as a clue, then confirm
  with your attendance record.
- Component names it doesn't know are kept as-is and compared by name —
  if your company renames a line between months, it will show as one
  line stopping and another starting.

## How this differs from other tools

Salary dashboards chart your pay history; paystub converters turn PDFs
into spreadsheets; AI skills summarise a slip if you paste it into a
chatbot. None of them takes two months, applies the Indian payroll
rules (PF 12% and the two ceilings, ESI 0.75% and the Rs 21,000 limit,
PT cap, loss-of-pay proration, arrears), and accounts for the difference rupee by rupee — offline,
with no account and no upload of your salary details.

## Tests

```
python -m unittest discover -s tests
```

65 tests cover messy amounts (Indian digit grouping, `₹`, `/-`,
parentheses), component aliases, real-world total labels, employer
contribution lines, CSV column orders, text formats, the PF patterns,
arithmetic checks, the EPF-ceiling story, ESI on gross and on
code wages (including the 50% floor and the employer-share hint),
loss-of-pay estimation, and
the CLI exit codes.

## Licence

MIT — see `LICENSE`.
