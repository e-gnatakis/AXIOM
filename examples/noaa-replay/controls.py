"""Integration controls against trusted local source trees. Writes temporary copies only."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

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
