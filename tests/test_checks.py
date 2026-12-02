import unittest
from decimal import Decimal

from salary_kam_kyun.parse import parse_payslip
from salary_kam_kyun.checks import check_arithmetic, check_pf, pf_pattern


def slip(text):
    return parse_payslip(text)


class TestArithmetic(unittest.TestCase):
    def test_clean_slip_no_findings(self):
        s = slip("Basic: 25000\nHRA: 10000\nTotal Earnings: 35000\n"
                 "PF: 1800\nTotal Deductions: 1800\nNet Pay: 33200\n")
        self.assertEqual(check_arithmetic(s), [])

    def test_net_mismatch_flagged(self):
        s = slip("Basic: 25000\nTotal Earnings: 25000\nPF: 1800\n"
                 "Total Deductions: 1800\nNet Pay: 33000\n")
        findings = check_arithmetic(s)
        self.assertTrue(any("Net Pay" in f.message for f in findings))

    def test_gross_mismatch_flagged(self):
        s = slip("Basic: 25000\nHRA: 10000\nTotal Earnings: 36000\n")
        findings = check_arithmetic(s)
        self.assertTrue(any("Total Earnings" in f.message for f in findings))

    def test_missing_totals_computed_silently(self):
        s = slip("Basic: 25000\nPF: 1800\n")
        self.assertEqual(check_arithmetic(s), [])
        self.assertEqual(s.computed_net(), Decimal("23200"))


class TestPfPattern(unittest.TestCase):
    def test_old_ceiling_capped(self):
        # Basic 25000, PF 1800 = 12% of 15000 (old ceiling)
        self.assertEqual(pf_pattern(Decimal("25000"), Decimal("0"), Decimal("1800")),
                         "capped-15000")

    def test_new_ceiling_capped(self):
        # Basic 30000, PF 3000 = 12% of 25000 (new ceiling)
        self.assertEqual(pf_pattern(Decimal("30000"), Decimal("0"), Decimal("3000")),
                         "capped-25000")

    def test_full_basic(self):
        self.assertEqual(pf_pattern(Decimal("25000"), Decimal("0"), Decimal("3000")),
                         "full")

    def test_basic_plus_da(self):
        # (20000+5000)*12% = 3000 full
        self.assertEqual(pf_pattern(Decimal("20000"), Decimal("5000"), Decimal("3000")),
                         "full")

    def test_below_ceiling_full_equals_capped(self):
        # Basic 12000 < both ceilings: 1440 is just 12% of wages
        self.assertEqual(pf_pattern(Decimal("12000"), Decimal("0"), Decimal("1440")),
                         "full")

    def test_no_match(self):
        self.assertEqual(pf_pattern(Decimal("25000"), Decimal("0"), Decimal("999")),
                         "unknown")

    def test_rounding_tolerance(self):
        # 12% of 25001 = 3000.12 -> payroll rounds to 3000
        self.assertEqual(pf_pattern(Decimal("25001"), Decimal("0"), Decimal("3000")),
                         "full")


class TestCheckPf(unittest.TestCase):
    def test_no_pf_line_no_finding(self):
        s = slip("Basic: 25000\n")
        self.assertIsNone(check_pf(s))

    def test_unknown_pattern_warns(self):
        s = slip("Basic: 25000\nPF: 999\n")
        f = check_pf(s)
        self.assertIsNotNone(f)
        self.assertEqual(f.severity, "warn")

    def test_known_pattern_ok(self):
        s = slip("Basic: 25000\nPF: 1800\n")
        f = check_pf(s)
        self.assertIsNotNone(f)
        self.assertEqual(f.severity, "ok")


class TestCombinedBasicDa(unittest.TestCase):
    def test_pf_check_runs_on_combined_line(self):
        s = slip("Basic + DA: 25000\nHRA: 10000\nPF: 3000\n")
        f = check_pf(s)
        self.assertIsNotNone(f)
        self.assertEqual(f.severity, "ok")


if __name__ == "__main__":
    unittest.main()
