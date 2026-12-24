import pathlib
import re
import unittest

TOOLS_README = pathlib.Path(__file__).resolve().parent.parent / "tools" / "README.md"


class ToolsReadmeTest(unittest.TestCase):
    def test_file_exists_and_non_empty(self):
        self.assertTrue(TOOLS_README.is_file(), f"missing {TOOLS_README}")
        self.assertTrue(TOOLS_README.read_text(encoding="utf-8").strip())

    def test_mentions_both_tools(self):
        text = TOOLS_README.read_text(encoding="utf-8")
        self.assertIn("check_all.py", text)
        self.assertIn("pr_merge.py", text)

    def test_mentions_key_flags(self):
        text = TOOLS_README.read_text(encoding="utf-8")
        for flag in ("--changed", "--interval", "--timeout"):
            self.assertIn(flag, text)

    def test_no_trailing_whitespace(self):
        lines = TOOLS_README.read_text(encoding="utf-8").splitlines()
        offenders = [
            (i, line)
            for i, line in enumerate(lines, start=1)
            if re.search(r"[ \t]+$", line)
        ]
        self.assertEqual(offenders, [], f"lines with trailing whitespace: {offenders}")


if __name__ == "__main__":
    unittest.main()
