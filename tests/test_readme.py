import pathlib
import re
import unittest

README = pathlib.Path(__file__).resolve().parent.parent / "README.md"

EXPECTED_LINES = [
    "# cortana_verification",
    "",
    "Disposable sandbox repo for Cortana live acceptance.",
    "",
    "policy acceptance auto3",
    "policy acceptance manual1",
    "policy acceptance manual2",
    "",
    "Extra line with trailing spaces",
    "Second extra line with trailing spaces",
]


class ReadmeTest(unittest.TestCase):
    def test_no_trailing_whitespace(self):
        lines = README.read_text(encoding="utf-8").splitlines()
        offenders = [
            (i, line)
            for i, line in enumerate(lines, start=1)
            if re.search(r"[ \t]+$", line)
        ]
        self.assertEqual(offenders, [], f"lines with trailing whitespace: {offenders}")

    def test_title_and_content_unchanged(self):
        lines = README.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "# cortana_verification")
        self.assertEqual(lines, EXPECTED_LINES)


if __name__ == "__main__":
    unittest.main()
