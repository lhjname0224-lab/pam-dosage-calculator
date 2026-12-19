#!/usr/bin/env python3
"""Unit tests for pam_makedown_and_freight_planner.py."""

import unittest

from pam_makedown_and_freight_planner import (
    CA_TO_CACO3,
    CA_TO_NA2CO3,
    MG_TO_CACO3,
    calculate_freight_plan,
    calculate_makedown,
    evaluate_makeup_water,
)


class TestMakeDownAndFreightPlanner(unittest.TestCase):
    def test_makedown_matches_web_worked_example(self) -> None:
        # Mirrors ChinaPAM Tank Calculator worked example:
        # 20 kg/day, 0.2% w/w, 2 batches/day, 80% usable fill factor
        res = calculate_makedown(
            supplied_polymer_kg_day=20.0,
            solution_conc_pct=0.2,
            batches_per_day=2.0,
            fill_factor_pct=80.0,
            aging_minutes=60.0,
        )
        self.assertAlmostEqual(res.solution_kg_day, 10000.0, places=3)
        self.assertAlmostEqual(res.supplied_polymer_kg_batch, 10.0, places=4)
        self.assertAlmostEqual(res.solution_kg_batch, 5000.0, places=3)
        self.assertAlmostEqual(res.water_kg_batch, 4990.0, places=3)
        self.assertAlmostEqual(res.approx_solution_l_batch, 5000.0, places=3)
        self.assertAlmostEqual(res.nominal_batch_tank_l, 6250.0, places=2)
        # Continuous 60-min unit: 10000/24 L/h * 1 h / 0.80 = 520.83 L
        self.assertAlmostEqual(res.continuous_net_volume_l, 10000.0 / 24.0, places=2)
        self.assertAlmostEqual(res.continuous_nominal_tank_l, (10000.0 / 24.0) / 0.8, places=2)

    def test_makedown_from_flow_and_dose_with_post_dilution(self) -> None:
        # 10,000 m3/day * 2.0 mg/L = 20 kg/day; 9:1 post-dilution reduces conc by 10x (0.2% -> 0.02%)
        res = calculate_makedown(
            flow_m3_day=10000.0,
            dose_mg_l=2.0,
            solution_conc_pct=0.2,
            batches_per_day=4.0,
            fill_factor_pct=80.0,
            post_dilution_ratio=9.0,
            active_pct=90.0,
        )
        self.assertAlmostEqual(res.supplied_polymer_kg_day, 20.0, places=4)
        self.assertAlmostEqual(res.active_polymer_kg_day, 18.0, places=4)
        self.assertAlmostEqual(res.injected_conc_pct, 0.02, places=5)
        self.assertAlmostEqual(
            res.post_dilution_water_l_hour,
            res.approx_solution_l_hour * 9.0,
            places=2,
        )

    def test_makedown_emulsion_does_not_assume_active_pct(self) -> None:
        res = calculate_makedown(
            supplied_polymer_kg_day=50.0,
            solution_conc_pct=0.5,
            batches_per_day=2.0,
            fill_factor_pct=80.0,
            product_form="emulsion",
        )
        self.assertIsNone(res.active_pct)
        self.assertIsNone(res.active_polymer_kg_day)
        self.assertTrue(any("supplied-product" in n for n in res.engineering_notes))

    def test_brine_check_stoichiometry_and_phpa_softening(self) -> None:
        res = evaluate_makeup_water(
            ca_mg_l=500.0,
            mg_mg_l=120.0,
            tds_mg_l=4500.0,
            ph=7.4,
            ionic_type="phpa",
            target_ca_mg_l=100.0,
            soda_ash_purity_pct=100.0,
        )
        self.assertEqual(res.risk_level, "HIGH")
        self.assertAlmostEqual(res.ca_hardness_caco3_mg_l, 500.0 * CA_TO_CACO3, places=2)
        self.assertAlmostEqual(res.mg_hardness_caco3_mg_l, 120.0 * MG_TO_CACO3, places=2)
        self.assertAlmostEqual(
            res.total_hardness_caco3_mg_l,
            500.0 * CA_TO_CACO3 + 120.0 * MG_TO_CACO3,
            places=1,
        )
        expected_na2co3 = 400.0 * CA_TO_NA2CO3
        self.assertAlmostEqual(res.stoichiometric_na2co3_mg_l, expected_na2co3, places=2)
        self.assertAlmostEqual(res.stoichiometric_na2co3_kg_per_m3, expected_na2co3 / 1000.0, places=4)
        self.assertTrue(any("Mg(OH)2" in d for d in res.diagnostics))

    def test_brine_check_cpam_alkaline_hydrolysis_flag(self) -> None:
        res = evaluate_makeup_water(
            ca_mg_l=40.0,
            mg_mg_l=15.0,
            tds_mg_l=1200.0,
            ph=9.6,
            ionic_type="cationic",
        )
        self.assertEqual(res.risk_level, "HIGH")
        self.assertTrue(any("alkaline hydrolysis" in d.lower() for d in res.diagnostics))

    def test_freight_matches_web_worked_example_1(self) -> None:
        # Mirrors ChinaPAM Container Calculator Example 1:
        # 25,000 kg; 25 kg bags; 40 bags/pallet; 20 pallets/container; 24,000 kg payload
        res = calculate_freight_plan(
            order_weight_kg=25000.0,
            bag_weight_kg=25.0,
            bags_per_pallet=40,
            pallets_per_container=20,
            cargo_payload_kg=24000.0,
            container_type="20GP",
            incoterm="CIF",
            destination="Port Klang, Malaysia",
            ocean_freight_per_container_usd=1200.0,
        )
        self.assertEqual(res.bag_count, 1000)
        self.assertAlmostEqual(res.packaged_product_kg, 25000.0, places=3)
        self.assertAlmostEqual(res.excess_vs_requested_kg, 0.0, places=3)
        self.assertEqual(res.pallet_count, 25)
        self.assertEqual(res.weight_based_container_count, 2)
        self.assertEqual(res.pallet_based_container_count, 2)
        self.assertEqual(res.container_count, 2)
        self.assertAlmostEqual(res.planning_weight_headroom_kg, 23000.0, places=3)
        self.assertAlmostEqual(res.total_ocean_freight_usd, 2400.0, places=2)
        self.assertAlmostEqual(res.allocated_freight_usd_per_tonne, 96.0, places=2)

    def test_freight_matches_web_worked_example_2(self) -> None:
        # Mirrors ChinaPAM Container Calculator Example 2:
        # 25,010 kg; 25 kg bags; 40 bags/pallet; 30 pallets/container; 26,000 kg payload
        res = calculate_freight_plan(
            order_weight_kg=25010.0,
            bag_weight_kg=25.0,
            bags_per_pallet=40,
            pallets_per_container=30,
            cargo_payload_kg=26000.0,
            container_type="40HQ",
            incoterm="FOB",
            destination="Qingdao",
        )
        self.assertEqual(res.bag_count, 1001)
        self.assertAlmostEqual(res.packaged_product_kg, 25025.0, places=3)
        self.assertAlmostEqual(res.excess_vs_requested_kg, 15.0, places=3)
        self.assertEqual(res.pallet_count, 26)
        self.assertEqual(res.weight_based_container_count, 1)
        self.assertEqual(res.pallet_based_container_count, 1)
        self.assertEqual(res.container_count, 1)
        self.assertAlmostEqual(res.planning_weight_headroom_kg, 975.0, places=3)

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            calculate_makedown(solution_conc_pct=0.2)
        with self.assertRaises(ValueError):
            evaluate_makeup_water(ca_mg_l=-5.0, mg_mg_l=0.0, tds_mg_l=100.0, ph=7.0)
        with self.assertRaises(ValueError):
            calculate_freight_plan(
                order_weight_kg=1000.0,
                pallets_per_container=20,
                cargo_payload_kg=0.0,
            )

    def test_float_ceil_overshoot_bool_guard_and_emulsion_conc_note(self) -> None:
        # 0.14 / 0.02 evaluates to 7.000000000000001 in IEEE 754 float; must yield 7 bags
        res = calculate_freight_plan(
            order_weight_kg=0.14,
            bag_weight_kg=0.02,
            bags_per_pallet=40,
            pallets_per_container=20,
            cargo_payload_kg=24000.0,
        )
        self.assertEqual(res.bag_count, 7)

        res_tiny = calculate_freight_plan(
            order_weight_kg=1e-13,
            bag_weight_kg=25.0,
            bags_per_pallet=40,
            pallets_per_container=20,
            cargo_payload_kg=24000.0,
        )
        self.assertEqual(res_tiny.bag_count, 1)

        with self.assertRaises(ValueError):
            calculate_freight_plan(
                order_weight_kg=100.0,
                bags_per_pallet=True,
                pallets_per_container=20,
                cargo_payload_kg=24000.0,
            )
        with self.assertRaises(ValueError):
            calculate_freight_plan(
                order_weight_kg=100.0,
                bags_per_pallet=40,
                pallets_per_container=False,
                cargo_payload_kg=24000.0,
            )

        md = calculate_makedown(
            supplied_polymer_kg_day=50.0,
            solution_conc_pct=1.0,
            product_form="emulsion",
        )
        self.assertTrue(any("exceeds" in n for n in md.engineering_notes))
        self.assertTrue(any("supplied-product" in n for n in md.engineering_notes))


if __name__ == "__main__":
    unittest.main()
