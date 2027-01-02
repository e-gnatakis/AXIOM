"""Integration controls against trusted local source trees. Writes temporary copies only."""
import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from unittest.mock import patch
import koinon_commons
from increments import compare, margin
from replay import replay


class Controls(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        for file in ("data/noaa-co2/result.json", "data/noaa-co2/co2_annmean_gl.csv",
                     "data/noaa-co2/co2_mm_gl.csv", "scripts/analyze_noaa_co2_decades.py"):
            destination = self.root / file
            destination.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(self.library / file, destination)

    def test_exact_and_one_unit_off(self):
        result = replay(self.root)
        self.assertEqual(result["annual_checks"], [
            {"proposed_millippm": 53878, "status": "ACCEPTED"},
            {"proposed_millippm": 53879, "status": "REJECTED"}])
        self.assertEqual(result["annual_difference_rational_ppm"], {"num": 26939, "den": 500})

    def test_mixed_imports_refused(self):
        with patch.object(koinon_commons, "__file__", str(self.root / "other.py")):
            with self.assertRaisesRegex(ValueError, "sibling"):
                replay(self.root)

    def test_paired_increments(self):
        raw = (self.root / "data/noaa-co2/co2_annmean_gl.csv").read_bytes()
        result = compare(raw)
        rows = result["pairs"]
        self.assertFalse(result["all_later_increments_larger"])
        self.assertEqual([r["years"][1] for r in rows], list(range(1981, 1990)))
        self.assertEqual([r["difference_ppm"] for r in rows],
                         ["0.67", "1.29", "1.07", "0.40", "0.84", "1.99", "0.44", "-0.09", "0.84"])
        self.assertEqual([r["years"][1] for r in rows if r["positive_at_least_two_u_diagonal"]
                          and not r["positive_at_least_two_u_all_covariances"]], [1984, 1987])
        self.assertEqual(result["counts"]["positive_after_rounding_envelope"], 8)
        self.assertEqual(result["counts"]["positive_at_least_two_u_all_covariances"], 6)
        self.assertEqual(rows[7]["late_increment_ppm"], "2.39")
        self.assertEqual(rows[7]["early_increment_ppm"], "2.48")
        with self.assertRaisesRegex(ValueError, "Annual CSV"):
            compare(raw.replace(b"1980,338.91,0.07", b"1980,338.91,0.08"))

    def test_overlapping_pairs_are_dependent(self):
        raw = (self.root / "data/noaa-co2/co2_annmean_gl.csv").read_bytes()
        result = compare(raw)["average_increment"]
        self.assertEqual(Fraction(result["mean_difference_ppm"]), Fraction(745, 900))
        self.assertEqual(Fraction(result["annual_errors_uncorrelated_variance_ppm2"]), Fraction(185, 900**2))
        self.assertEqual(Fraction(result["incorrect_independent_pairs_variance_ppm2"]), Fraction(1653, 900**2))
        self.assertEqual(result["variance_inflation_ratio"], "1653/185")
        self.assertEqual(result["axiom_adjacent_with_covariance"]["status"], "ACCEPTED")
        self.assertEqual(result["axiom_adjacent_omitting_covariance"]["status"], "REJECTED")

    def test_equal_month_weight_cross_check(self):
        annual = compare((self.root / "data/noaa-co2/co2_annmean_gl.csv").read_bytes())
        raw = (self.root / "data/noaa-co2/co2_mm_gl.csv").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "d6621deed45dd49827e479b3b243ec7f13fb3f8ae2caec8d428a65cb5fdf150b")
        rows = csv.DictReader(line for line in raw.decode().splitlines() if not line.startswith("#"))
        years = set(range(1980, 1990)) | set(range(2010, 2020))
        values = {}
        for row in rows:
            key = int(row["year"]), int(row["month"])
            if key[0] in years:
                self.assertNotIn(key, values)
                values[key] = Fraction(row["average"])
        self.assertEqual(set(values), {(y, m) for y in years for m in range(1, 13)})
        means = {y: sum(values[y, m] for m in range(1, 13)) / 12 for y in years}
        contrasts = [(means[y+30] - means[y+29]) - (means[y] - means[y-1])
                     for y in range(1981, 1990)]
        self.assertEqual(contrasts[7], Fraction(-101, 1200))
        for monthly, pair in zip(contrasts, annual["pairs"], strict=True):
            self.assertGreater(monthly * Fraction(pair["difference_ppm"]), 0)

    def test_signed_margin_boundary(self):
        for delta, expected in ((8, True), (7, False), (-8, False), (0, False)):
            with self.subTest(delta=delta):
                check = margin(1981, delta, [1, 1, 1, 1])
                self.assertIs(check["positive_at_least_two_u_all_covariances"], expected)
        self.assertEqual(margin(1981, -8, [1]*4)["axiom_squared_margin"], "ACCEPTED")

    def test_changed_annual_source(self):
        path = self.root / "data/noaa-co2/co2_annmean_gl.csv"
        raw = path.read_bytes()
        self.assertIn(b"1980,338.91", raw)
        path.write_bytes(raw.replace(b"1980,338.91", b"1980,338.92"))
        with self.assertRaisesRegex(ValueError, "Annual CSV"):
            replay(self.root)

    def test_missing_monthly_observation(self):
        path = self.root / "data/noaa-co2/co2_mm_gl.csv"
        raw = path.read_bytes().splitlines(keepends=True)
        changed = [line for line in raw if not line.startswith(b"1980,")]
        self.assertEqual(len(raw) - len(changed), 12)
        path.write_bytes(b"".join(changed))
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            replay(self.root)
        self.assertIn(b"source SHA-256 mismatch", failure.exception.stderr)

    def test_changed_archive(self):
        path = self.root / "data/noaa-co2/result.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "result archive"):
            replay(self.root)

    def test_changed_analysis_script(self):
        path = self.root / "scripts/analyze_noaa_co2_decades.py"
        path.write_bytes(path.read_bytes() + b"# changed")
        with self.assertRaisesRegex(ValueError, "analysis script"):
            replay(self.root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    Controls.library = parser.parse_args().library.resolve(strict=True)
    unittest.main(argv=["controls.py"], verbosity=2)
