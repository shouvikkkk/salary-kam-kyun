import unittest
from decimal import Decimal

from salary_kam_kyun.parse import parse_payslip
from salary_kam_kyun.explain import compare

SEP = """September 2026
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

OCT = """October 2026
Earnings
Basic Pay: 25,000
HRA: 10,000
Special Allowance: 8,000
Total Earnings: 43,000
Deductions
PF: 3,000
PF Arrears: 560
Professional Tax: 200
TDS: 1,500
Total Deductions: 5,260
Net Pay: 37,740
"""


class TestEpfCeilingStory(unittest.TestCase):
    def setUp(self):
        self.report = compare(parse_payslip(SEP), parse_payslip(OCT))

    def test_net_diff(self):
        self.assertEqual(self.report.net_diff, Decimal("-1760"))

    def test_pf_cause_explains_ceiling(self):
        pf = [c for c in self.report.causes if c.component == "PF"]
        self.assertEqual(len(pf), 1)
        self.assertIn("ceiling", pf[0].explanation.lower())

    def test_arrears_marked_one_time(self):
        arr = [c for c in self.report.causes if "Arrears" in c.component]
        self.assertEqual(len(arr), 1)
        self.assertTrue(arr[0].one_time)

    def test_fully_explained(self):
        self.assertEqual(self.report.unexplained, Decimal("0"))


class TestLopDetection(unittest.TestCase):
    OLD = "Basic: 30000\nHRA: 12000\nSpecial Allowance: 8000\nPF: 3000\nNet Pay: 47000\n"
    # 3 LOP days on a 30-day basis: everything at 90%
    NEW = "Basic: 27000\nHRA: 10800\nSpecial Allowance: 7200\nPF: 3000\nNet Pay: 42000\n"

    def test_lop_estimated(self):
        report = compare(parse_payslip(self.OLD), parse_payslip(self.NEW))
        self.assertIsNotNone(report.lop)
        self.assertAlmostEqual(report.lop.days_30, 3.0, places=1)


class TestOtherCauses(unittest.TestCase):
    def test_new_pf_coverage(self):
        old = parse_payslip("Basic: 20000\nNet Pay: 20000\n")
        new = parse_payslip("Basic: 20000\nPF: 2400\nNet Pay: 17600\n")
        report = compare(old, new)
        pf = [c for c in report.causes if c.component == "PF"]
        self.assertEqual(len(pf), 1)
        self.assertIn("new", pf[0].explanation.lower())

    def test_tds_jump_flagged(self):
        old = parse_payslip("Basic: 50000\nTDS: 2000\nNet Pay: 48000\n")
        new = parse_payslip("Basic: 50000\nTDS: 6000\nNet Pay: 44000\n")
        report = compare(old, new)
        tds = [c for c in report.causes if c.component == "TDS"]
        self.assertEqual(len(tds), 1)
        self.assertIn("tax", tds[0].explanation.lower())

    def test_bonus_drop(self):
        old = parse_payslip("Basic: 30000\nBonus: 10000\nNet Pay: 40000\n")
        new = parse_payslip("Basic: 30000\nNet Pay: 30000\n")
        report = compare(old, new)
        bonus = [c for c in report.causes if c.component == "Bonus"]
        self.assertEqual(len(bonus), 1)
        self.assertTrue(bonus[0].one_time)

    def test_no_change(self):
        s = "Basic: 30000\nPF: 3000\nNet Pay: 27000\n"
        report = compare(parse_payslip(s), parse_payslip(s))
        self.assertEqual(report.net_diff, Decimal("0"))
        self.assertEqual(report.causes, [])

    def test_causes_sorted_by_impact(self):
        old = parse_payslip("Basic: 30000\nHRA: 10000\nTDS: 1000\nNet Pay: 39000\n")
        new = parse_payslip("Basic: 30000\nHRA: 9000\nTDS: 4000\nNet Pay: 35000\n")
        report = compare(old, new)
        impacts = [abs(c.delta) for c in report.causes]
        self.assertEqual(impacts, sorted(impacts, reverse=True))



class TestEsiExplanation(unittest.TestCase):
    def _esi_cause(self, old_text, new_text):
        report = compare(parse_payslip(old_text), parse_payslip(new_text))
        causes = [c for c in report.causes if c.component == "ESI"]
        self.assertEqual(len(causes), 1)
        return causes[0]

    def test_esi_new(self):
        c = self._esi_cause(
            "Basic: 18000\nNet Pay: 18000\n",
            "Basic: 18000\nESI: 135\nNet Pay: 17865\n")
        self.assertIn("new this month", c.explanation)
        self.assertIn("0.75%", c.explanation)

    def test_esi_stopped(self):
        c = self._esi_cause(
            "Basic: 20000\nESI: 150\nNet Pay: 19850\n",
            "Basic: 23000\nNet Pay: 23000\n")
        self.assertIn("stopped", c.explanation)
        self.assertIn("21,000", c.explanation)

    def test_esi_changed_above_ceiling(self):
        c = self._esi_cause(
            "Basic: 20000\nESI: 150\nNet Pay: 19850\n",
            "Basic: 24000\nESI: 180\nNet Pay: 23820\n")
        self.assertIn("contribution period", c.explanation)


if __name__ == "__main__":
    unittest.main()
