import unittest
from decimal import Decimal

from salary_kam_kyun.parse import parse_payslip, parse_amount, canonical_name


class TestParseAmount(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(parse_amount("25000"), Decimal("25000"))

    def test_indian_grouping(self):
        self.assertEqual(parse_amount("1,00,000"), Decimal("100000"))

    def test_western_grouping_and_paise(self):
        self.assertEqual(parse_amount("25,000.50"), Decimal("25000.50"))

    def test_rupee_symbol_and_rs(self):
        self.assertEqual(parse_amount("₹25,000"), Decimal("25000"))
        self.assertEqual(parse_amount("Rs. 25,000"), Decimal("25000"))

    def test_trailing_slash_dash(self):
        self.assertEqual(parse_amount("25000/-"), Decimal("25000"))

    def test_parentheses_negative(self):
        self.assertEqual(parse_amount("(1,200)"), Decimal("-1200"))

    def test_garbage_returns_none(self):
        self.assertIsNone(parse_amount("abc"))
        self.assertIsNone(parse_amount(""))


class TestCanonicalName(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(canonical_name("BASIC PAY"), "Basic")
        self.assertEqual(canonical_name("BP"), "Basic")
        self.assertEqual(canonical_name("House Rent Allowance"), "HRA")
        self.assertEqual(canonical_name("EPF"), "PF")
        self.assertEqual(canonical_name("Provident Fund"), "PF")
        self.assertEqual(canonical_name("Professional Tax"), "PT")
        self.assertEqual(canonical_name("Income Tax"), "TDS")
        self.assertEqual(canonical_name("Dearness Allowance"), "DA")

    def test_unknown_kept_cleaned(self):
        self.assertEqual(canonical_name("  Night   Shift Allowance "), "Night Shift Allowance")


class TestParsePayslipText(unittest.TestCase):
    SAMPLE = """September 2026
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
"""

    def test_sections_and_totals(self):
        slip = parse_payslip(self.SAMPLE)
        self.assertEqual(slip.earnings["Basic"], Decimal("25000"))
        self.assertEqual(slip.earnings["HRA"], Decimal("10000"))
        self.assertEqual(slip.deductions["PF"], Decimal("1800"))
        self.assertEqual(slip.deductions["PT"], Decimal("200"))
        self.assertEqual(slip.gross, Decimal("43000"))
        self.assertEqual(slip.total_deductions, Decimal("3500"))
        self.assertEqual(slip.net, Decimal("39500"))

    def test_label_captured(self):
        slip = parse_payslip(self.SAMPLE)
        self.assertEqual(slip.label, "September 2026")

    def test_dash_separator(self):
        slip = parse_payslip("Basic - 25000\nPF - 1800\n")
        self.assertEqual(slip.earnings["Basic"], Decimal("25000"))
        self.assertEqual(slip.deductions["PF"], Decimal("1800"))

    def test_known_deduction_without_header(self):
        slip = parse_payslip("Basic: 25000\nTDS: 1500\n")
        self.assertIn("TDS", slip.deductions)
        self.assertIn("Basic", slip.earnings)

    def test_comments_and_blank_lines_ignored(self):
        slip = parse_payslip("# my slip\n\nBasic: 25000\n")
        self.assertEqual(slip.earnings["Basic"], Decimal("25000"))


class TestParsePayslipCsv(unittest.TestCase):
    def test_csv_with_type(self):
        text = "component,amount,type\nBasic Pay,25000,earning\nPF,1800,deduction\nNet Pay,39500,net\n"
        slip = parse_payslip(text)
        self.assertEqual(slip.earnings["Basic"], Decimal("25000"))
        self.assertEqual(slip.deductions["PF"], Decimal("1800"))
        self.assertEqual(slip.net, Decimal("39500"))

    def test_csv_without_header(self):
        slip = parse_payslip("Basic,25000\nHRA,10000\nPF,1800\n")
        self.assertEqual(slip.earnings["Basic"], Decimal("25000"))
        self.assertEqual(slip.deductions["PF"], Decimal("1800"))


if __name__ == "__main__":
    unittest.main()
