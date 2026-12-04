import csv
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import reproduce_calculations as calc


class FacilityObservationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        with (ROOT / "data/facility_observations.example.csv").open(newline="") as f:
            self.example = list(csv.DictReader(f))

    def record(self, **changes):
        row = dict(self.example[0], **changes)
        path = self.folder / "input.csv"
        with path.open("w", newline="") as f:
            out = csv.DictWriter(f, fieldnames=row)
            out.writeheader()
            out.writerow(row)
        return path

    def test_incompatible_units_and_values_are_rejected(self):
        for metric, wrong_unit in (
            ("measured_consumption_gal", "USD"), ("measured_consumption_gal", "US gal/day"),
            ("peak_day_water_delivery_gal", "US gallons"), ("annual_electricity_mwh", "MW"),
            ("measured_peak_electric_demand_mw", "mW"), ("firm_or_dependable_capacity", "L"),
            ("security_posted_usd", "US gal"), ("facility_name", "USD")
        ):
            with self.subTest(metric=metric, unit=wrong_unit), self.assertRaisesRegex(ValueError, metric):
                calc.verify_observations(ROOT, self.record(metric=metric, unit=wrong_unit))
        for bad_value in ("-0.01", "Infinity", "-Infinity", "NaN", "no reading", ""):
            with self.subTest(amount=bad_value), self.assertRaisesRegex(ValueError, "O1"):
                calc.verify_observations(ROOT, self.record(value=bad_value))

    def test_legitimate_quantities_preserve_the_source_units_and_values(self):
        for metric, value, unit in (
            ("measured_consumption_gal", "0", "L"), ("return_flow_gal", "0.75", "m³"),
            ("annual_water_delivery_gal", "25", "gallons"), ("peak_day_water_delivery_gal", "100", "L/s"),
            ("existing_committed_capacity", "12", "MW"), ("firm_or_dependable_capacity", "42", "m3/day"),
            ("annual_electricity_mwh", "7.5", "GWh"), ("project_driven_upgrade_cost_usd", "0.10", "USD")
        ):
            with self.subTest(metric=metric):
                path = self.record(metric=metric, value=value, unit=unit)
                before = path.read_bytes()
                self.assertEqual(calc.verify_observations(ROOT, path), 1)
                self.assertEqual(path.read_bytes(), before)

    def test_unknown_measurement_and_contract_are_distinct(self):
        empty = dict(value="", status="unknown", source_locator="", source_date="", source_id="")
        path = self.record(metric="firm_or_dependable_capacity", unit="US gal/day", **empty)
        self.assertEqual(calc.verify_observations(ROOT, path), 1)
        with self.assertRaisesRegex(ValueError, "carries a value"):
            calc.verify_observations(ROOT, self.record(status="unknown", value="0"))
        with self.assertRaisesRegex(ValueError, "water volume"):
            calc.verify_observations(ROOT, self.record(unit="USD", **empty))
        with self.assertRaisesRegex(ValueError, "missing measurement source"):
            calc.verify_observations(ROOT, self.record(value="0", source_locator=""))
        with self.assertRaisesRegex(ValueError, "does not establish a measured"):
            calc.verify_observations(ROOT, self.record(status="contract limit"))
        path = self.record(metric="peak_day_water_delivery_gal", unit="US gal/day", status="contract limit")
        self.assertEqual(calc.verify_observations(ROOT, path), 1)

    def test_cli_reports_each_result_when_either_or_both_fail(self):
        copytree(ROOT / "data", self.folder / "data")
        copytree(ROOT / "analysis", self.folder / "analysis")
        program = self.folder / "analysis/reproduce_calculations.py"
        def run(path):
            return subprocess.run([sys.executable, "-O", str(program), "--observations", str(path)],
                                  text=True, capture_output=True, check=False)
        national = self.folder / "data/derived_metrics.csv"
        for national_ok in (True, False):
            if not national_ok:
                national.write_text(national.read_text().replace("227.59","999.99"))
            for facility_ok in (True, False):
                with self.subTest(national=national_ok, facility=facility_ok):
                    result = run(self.record(unit="US gal" if facility_ok else "USD"))
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode, 0 if national_ok and facility_ok else 1)
                    self.assertIn("National reconstruction and illustrations: " + ("PASS" if national_ok else "FAILED"), output)
                    self.assertIn("Facility observation validation: " + ("PASS" if facility_ok else "FAILED"), output)
                    self.assertNotIn("Traceback", output)

    def test_release_links_locally_answerable_question_and_instructions(self):
        self.assertIn('href="evidence/sources.html#local-observations"', (ROOT / "index.html").read_text())
        text = (ROOT / "evidence/sources.html").read_text()
        for fragment in ('id="local-observations"', "--observations", "seasonal firm-capacity",
                         'href="../data/facility_observations.example.csv"'):
            self.assertIn(fragment, text)


if __name__ == "__main__":
    unittest.main()
