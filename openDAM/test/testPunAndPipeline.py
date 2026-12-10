import math
import shutil
import tempfile
import unittest
from pathlib import Path

from openDAM.__main__ import run as run_pipeline
from openDAM.dataio import dam_db_loader
from openDAM.dataio.create_dam_db_from_csv import create_db_from_csv
from openDAM.model.pun_dam_model import PUN_DAM

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATABASE = "tests.sqlite3"


class PunAndPipelineTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._tmp_dir = tempfile.TemporaryDirectory()
        for csv_file in DATA_DIR.glob("*.csv"):
            shutil.copy2(csv_file, Path(cls._tmp_dir.name) / csv_file.name)
        create_db_from_csv(cls._tmp_dir.name, DATABASE)

    @classmethod
    def tearDownClass(cls):
        cls._tmp_dir.cleanup()

    def setUp(self):
        self.loader = dam_db_loader.Loader(self._tmp_dir.name, DATABASE)

    def tearDown(self):
        self.loader.close()

    def _assert_valid_pun_solution(self, dam, expected_periods):
        self.assertIsInstance(dam, PUN_DAM)
        self.assertTrue(math.isfinite(dam.welfare))
        pun_prices = dam.prices(0)
        self.assertEqual(sorted(pun_prices.keys()), sorted(expected_periods))
        for p in expected_periods:
            self.assertTrue(math.isfinite(pun_prices[p]))
        for zone_id in dam.zones:
            zonal_prices = dam.prices(zone_id)
            self.assertEqual(sorted(zonal_prices.keys()), sorted(expected_periods))
            supply_vol = dam.volumes("SUPPLY", zone_id)
            demand_vol = dam.volumes("DEMAND", zone_id)
            for p in expected_periods:
                self.assertTrue(math.isfinite(zonal_prices[p]))
                self.assertGreaterEqual(supply_vol[p], -1e-6)
                self.assertLessEqual(demand_vol[p], 1e-6)

    def test_day_3_pun_simple_and_advanced(self):
        dam_simple = self.loader.read_day(3)
        dam_simple.create_model()
        dam_simple.solve(VERBOSE=False, strategy="Simple")
        self._assert_valid_pun_solution(dam_simple, [1])

        dam_adv = self.loader.read_day(3)
        dam_adv.create_model()
        dam_adv.solve(VERBOSE=False, strategy="Advanced")
        self._assert_valid_pun_solution(dam_adv, [1])
        self.assertAlmostEqual(dam_simple.welfare, dam_adv.welfare, places=3)

    def test_day_4_pun_simple_and_advanced(self):
        dam_simple = self.loader.read_day(4)
        dam_simple.create_model()
        dam_simple.solve(VERBOSE=False, strategy="Simple")
        self._assert_valid_pun_solution(dam_simple, [1])

        dam_adv = self.loader.read_day(4)
        dam_adv.create_model()
        dam_adv.solve(VERBOSE=False, strategy="Advanced")
        self._assert_valid_pun_solution(dam_adv, [1])
        self.assertAlmostEqual(dam_simple.welfare, dam_adv.welfare, places=3)

    def test_day_5_block_and_pun_simple_and_advanced(self):
        periods = list(range(1, 25))
        dam_simple = self.loader.read_day(5)
        dam_simple.create_model()
        dam_simple.solve(VERBOSE=False, strategy="Simple")
        self._assert_valid_pun_solution(dam_simple, periods)
        self.assertGreaterEqual(dam_simple.block_orders[0].acceptance, 0.0)
        self.assertLessEqual(dam_simple.block_orders[0].acceptance, 1.0 + 1e-6)

        dam_adv = self.loader.read_day(5)
        dam_adv.create_model()
        dam_adv.solve(VERBOSE=False, strategy="Advanced")
        self._assert_valid_pun_solution(dam_adv, periods)
        self.assertAlmostEqual(dam_simple.welfare, dam_adv.welfare, places=3)

    def test_end_to_end_pipeline_all_days(self):
        with tempfile.TemporaryDirectory() as run_dir:
            for csv_file in DATA_DIR.glob("*.csv"):
                shutil.copy2(csv_file, Path(run_dir) / csv_file.name)
            create_db_from_csv(run_dir, DATABASE)

            run_pipeline(run_dir, DATABASE, [], "INFO", "Advanced", solver="gurobi")

            result_dirs = list(Path(run_dir).glob("results*"))
            self.assertEqual(len(result_dirs), 1)
            res_dir = result_dirs[0]

            expected_files = [
                "welfare_PD.csv",
                "prices_PD.csv",
                "line_results_PD.csv",
                "complex_results_PD.csv",
                "block_results_PD.csv",
                "pun_results_PD.csv",
            ]
            for fname in expected_files:
                fpath = res_dir / fname
                self.assertTrue(fpath.exists(), f"Missing output file: {fname}")

            welfare_lines = (res_dir / "welfare_PD.csv").read_text().strip().splitlines()
            # Header + 5 days
            self.assertEqual(len(welfare_lines), 6)
            solved_days = {int(line.split(",")[0]) for line in welfare_lines[1:]}
            self.assertEqual(solved_days, {1, 2, 3, 4, 5})


if __name__ == "__main__":
    unittest.main()
