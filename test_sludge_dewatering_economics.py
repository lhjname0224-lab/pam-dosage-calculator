#!/usr/bin/env python3
"""Unit tests for sludge_dewatering_economics.py."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from sludge_dewatering_economics import (
    calculate_dewatering_economics,
    calculate_solids_capture_mass_balance,
    compare_powder_vs_emulsion,
)


class TestSludgeDewateringEconomics(unittest.TestCase):
    def test_supplied_product_cost_and_tank_sizing(self) -> None:
        res = calculate_dewatering_economics(
            sludge_flow_m3_day=200.0,
            feed_solids_pct=3.0,
            dose_kg_per_t_ds=6.0,
            dose_basis="supplied_product",
            sludge_sg=1.02,
            active_fraction_pct=90.0,
            unit_price_usd_per_t=2400.0,
            operating_hours_day=24.0,
            operating_days_month=30,
            operating_days_year=365,
            solution_conc_pct=0.2,
            batches_per_day=4.0,
            tank_fill_factor=0.8,
        )
        # 200 * 1.02 = 204 t/day wet -> 6.12 t DS/day
        self.assertAlmostEqual(res.wet_sludge_t_day, 204.0, places=6)
        self.assertAlmostEqual(res.dry_solids_t_day, 6.12, places=6)
        # 6.12 * 6.0 = 36.72 kg/day supplied; 90% active -> 33.048 kg/day active
        self.assertAlmostEqual(res.supplied_kg_day, 36.72, places=6)
        self.assertAlmostEqual(res.active_kg_day, 33.048, places=6)
        # 6 kg/t DS * $2.40/kg = $14.40/t DS
        self.assertAlmostEqual(res.cost_usd_per_t_ds, 14.40, places=6)
        # $2400 / 0.90 = $2666.67 / t active
        self.assertAlmostEqual(res.active_normalized_price_usd_per_t, 2666.666667, places=4)
        # 36.72 kg/day at 0.2% (2 kg/m3) = 18.36 m3/day; 4 batches -> 4.59 m3 working; /0.8 = 5.7375 m3 gross
        self.assertAlmostEqual(res.solution_m3_day, 18.36, places=6)
        self.assertAlmostEqual(res.batch_working_tank_m3, 4.59, places=6)
        self.assertAlmostEqual(res.gross_tank_volume_m3, 5.7375, places=6)

    def test_active_basis_without_fraction_withholds_procurement_mass(self) -> None:
        res = calculate_dewatering_economics(
            sludge_flow_m3_day=100.0,
            feed_solids_pct=2.5,
            dose_kg_per_t_ds=5.0,
            dose_basis="active_polymer",
            sludge_sg=1.0,
            unit_price_usd_per_t=2500.0,
            solution_conc_pct=0.25,
        )
        self.assertAlmostEqual(res.active_kg_day, 12.5, places=6)
        self.assertIsNone(res.supplied_kg_day)
        self.assertIsNone(res.supplied_kg_month)
        self.assertIsNone(res.cost_usd_per_t_ds)
        self.assertIsNone(res.solution_m3_day)

    def test_active_basis_with_confirmed_fraction(self) -> None:
        res = calculate_dewatering_economics(
            sludge_flow_m3_day=100.0,
            feed_solids_pct=2.0,
            dose_kg_per_t_ds=4.0,
            dose_basis="active_polymer",
            sludge_sg=1.0,
            active_fraction_pct=40.0,
            unit_price_usd_per_t=1500.0,
        )
        # 2 t DS/day * 4 kg active = 8 kg active/day; at 40% active -> 20 kg supplied/day (10 kg/t DS)
        self.assertAlmostEqual(res.active_kg_day, 8.0, places=6)
        self.assertAlmostEqual(res.supplied_kg_per_t_ds, 10.0, places=6)
        self.assertAlmostEqual(res.supplied_kg_day, 20.0, places=6)
        self.assertAlmostEqual(res.cost_usd_per_t_ds, 15.0, places=6)

    def test_three_solids_mass_balance_conservation(self) -> None:
        res = calculate_solids_capture_mass_balance(
            feed_flow_m3_day=100.0,
            feed_solids_pct=3.0,
            cake_solids_pct=20.0,
            centrate_solids_pct=0.15,
            sludge_sg=1.02,
            target_cake_solids_pct=23.0,
            hauling_cost_usd_per_wet_t=65.0,
            operating_days_year=365,
        )
        self.assertAlmostEqual(res.solids_capture_pct, 95.717884, places=4)
        self.assertLess(res.mass_balance_closure_error_t_day, 1e-12)
        self.assertGreater(res.daily_wet_cake_reduction_t_day, 0.0)
        self.assertGreater(res.annual_hauling_savings_usd, 0.0)

    def test_compare_powder_vs_emulsion(self) -> None:
        res = compare_powder_vs_emulsion(
            dry_solids_t_day=5.0,
            active_dose_kg_per_t_ds=6.0,
            powder_price_usd_per_t=2400.0,
            emulsion_price_usd_per_t=1550.0,
            powder_active_pct=90.0,
            emulsion_active_pct=40.0,
            operating_days_year=365,
        )
        self.assertEqual(res.lower_cost_form, "dry_powder")
        self.assertAlmostEqual(res.emulsion_to_powder_mass_ratio, 2.25, places=6)
        self.assertAlmostEqual(res.powder_active_usd_per_t, 2666.666667, places=4)
        self.assertAlmostEqual(res.emulsion_active_usd_per_t, 3875.0, places=4)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            calculate_solids_capture_mass_balance(100, 3.0, 2.5, 0.1)
        with self.assertRaises(ValueError):
            calculate_solids_capture_mass_balance(100, 3.0, 20.0, 3.5)
        with self.assertRaises(ValueError):
            calculate_dewatering_economics(100, 3.0, 5.0, "unknown")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            calculate_dewatering_economics(100, 3.0, 5.0, "supplied_product", operating_days_month=30.5)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            calculate_dewatering_economics(100, 3.0, 5.0, "supplied_product", operating_days_year=True)
        with self.assertRaises(ValueError):
            calculate_dewatering_economics(100, 3.0, 5.0, "supplied_product", solution_conc_pct=100.0)
        with self.assertRaises(ValueError):
            calculate_solids_capture_mass_balance(100, 3.0, 20.0, 0.15, operating_days_year=365.5)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            compare_powder_vs_emulsion(5.0, 6.0, 2400.0, 1550.0, operating_days_year=False)

    def test_cli_help_succeeds_all_subcommands(self) -> None:
        script = Path(__file__).with_name("sludge_dewatering_economics.py")
        for args in (["--help"], ["cost", "--help"], ["capture", "--help"], ["compare-forms", "--help"]):
            proc = subprocess.run(
                [sys.executable, str(script), *args],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("usage:", proc.stdout)

    def test_cli_json_smoke(self) -> None:
        script = Path(__file__).with_name("sludge_dewatering_economics.py")
        proc = subprocess.run(
            [
                sys.executable,
                str(script),
                "--json",
                "capture",
                "--flow",
                "100",
                "--feed-solids",
                "3.0",
                "--cake-solids",
                "20.0",
                "--centrate-solids",
                "0.15",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        payload = json.loads(proc.stdout)
        self.assertAlmostEqual(payload["solids_capture_pct"], 95.717884, places=4)


if __name__ == "__main__":
    unittest.main()
