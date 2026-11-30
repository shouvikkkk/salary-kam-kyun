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


if __name__ == "__main__":
    unittest.main()
