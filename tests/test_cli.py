import json
import os
import tempfile
import unittest

from salary_kam_kyun.cli import main

SEP = "Basic: 25000\nHRA: 10000\nPF: 1800\nNet Pay: 33200\n"
OCT = "Basic: 25000\nHRA: 10000\nPF: 3000\nNet Pay: 32000\n"


class TestCli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = os.path.join(self.dir, "sep.txt")
        self.new = os.path.join(self.dir, "oct.txt")
        with open(self.old, "w") as f:
            f.write(SEP)
        with open(self.new, "w") as f:
            f.write(OCT)

    def test_compare_exit_zero_when_explained(self):
        self.assertEqual(main(["compare", self.old, self.new]), 0)

    def test_compare_json(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["compare", self.old, self.new, "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["net_diff"], "-1200")
        self.assertTrue(data["causes"])

    def test_check_single(self):
        self.assertEqual(main(["check", self.old]), 0)

    def test_missing_file_exit_2(self):
        self.assertEqual(main(["compare", self.old, "/nonexistent/x.txt"]), 2)

    def test_empty_file_exit_2(self):
        empty = os.path.join(self.dir, "empty.txt")
        with open(empty, "w") as f:
            f.write("")
        self.assertEqual(main(["check", empty]), 2)


class TestCompareExitCodes(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = os.path.join(self.dir, "old.txt")
        self.new = os.path.join(self.dir, "new.txt")
        with open(self.old, "w") as f:
            f.write("Basic: 25000\nPF: 1800\nNet Pay: 23200\n")
        with open(self.new, "w") as f:
            f.write("Basic: 25000\nPF: 999\nNet Pay: 24001\n")

    def test_compare_exit_one_when_pf_warns(self):
        # Difference is fully explained by the PF change, but PF 999
        # matches no known pattern, so the check warns -> exit 1.
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            code = main(["compare", self.old, self.new])
        self.assertEqual(code, 1)

    def test_compare_json_includes_findings(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["compare", self.old, self.new, "--format", "json"])
        self.assertEqual(code, 1)
        data = json.loads(buf.getvalue())
        self.assertTrue(
            any(f["severity"] == "warn" for f in data["findings"]))


if __name__ == "__main__":
    unittest.main()
