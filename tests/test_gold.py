"""Data-quality checks on the gold layer.  Run:  python -m unittest discover tests

Builds gold into a temp folder first, so it works on a fresh clone where the large
gold CSVs are not committed.
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import build as B  # noqa: E402

NA = B.NA
EMAIL = re.compile(r"^[^@\s;]+@[^@\s;]+\.[A-Za-z]{2,}$")


def filled(s: pd.Series) -> pd.Series:
    return ~B.missing(s)


class GoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        B.build(out, out / "mcp.csv.gz")
        cls.d = B.read(out / "centralized_institutions_india_usa.csv")
        cls.removed = B.read(out / "usa_removed_institutions_with_reason.csv")
        cls.in_ = cls.d[cls.d.Country == "India"]
        cls.us = cls.d[cls.d.Country == "USA"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_row_counts(self):
        self.assertEqual(len(self.in_), 72_876)
        self.assertEqual(len(self.us), 3_742)
        self.assertEqual(len(self.us) + len(self.removed), 5_828)

    def test_schema(self):
        self.assertEqual(list(self.d.columns), B.COLUMNS)
        self.assertEqual(set(self.d.Country), {"India", "USA"})
        self.assertEqual(set(self.d.Level), {"University", "College", "Standalone"})

    def test_core_fields_always_present(self):
        for c in ["State", "Institution", "Level", "Type"]:
            self.assertTrue(filled(self.d[c]).all(), c)

    def test_missing_values_are_labelled_not_guessed(self):
        # India uses "" only for Courses on a few rows; everything else missing is labelled.
        for c in ["Phone", "Email", "Website", "Head", "Enrollment"]:
            blank = self.in_[c].eq("")
            self.assertEqual(int(blank.sum()), 0, c)

    def test_emails_are_well_formed(self):
        for cell in self.d.Email[filled(self.d.Email)]:
            for e in cell.split("; "):
                self.assertRegex(e.strip(), EMAIL)

    def test_excluded_personal_emails_gone(self):
        excluded = set(B.read(ROOT / "pipeline/config/usa_excluded_emails.csv").email.str.lower())
        everywhere = set("; ".join(self.d.Email).lower().split("; "))
        self.assertFalse(excluded & everywhere)

    def test_usa_inclusion_rule(self):
        students = pd.to_numeric(self.us.Enrollment.str.replace(",", ""), errors="coerce")
        ok = filled(self.us.Email) | (students >= 1000)
        self.assertTrue(ok.all(), "a kept US school has no email and <1,000 students")
        self.assertTrue(filled(self.us.Enrollment).all())
        self.assertTrue(filled(self.us.Courses).all())

    def test_every_removed_school_has_a_reason(self):
        self.assertTrue(self.removed["Reason removed"].str.len().gt(0).all())

    def test_no_double_spaces_in_us_names(self):
        self.assertFalse(self.us.Institution.str.contains("  ").any())

    def test_enrollment_is_numeric_when_present(self):
        e = self.d.Enrollment[filled(self.d.Enrollment)].str.replace(",", "")
        self.assertTrue(e.str.fullmatch(r"\d+").all())


if __name__ == "__main__":
    unittest.main()
