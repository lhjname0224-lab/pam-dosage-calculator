"""Unit tests for pam_unit_converter_and_tds_screener.py."""

import io
import json
import unittest
from contextlib import redirect_stdout

import pam_unit_converter_and_tds_screener as mod


class TestPamUnitConverterAndTdsScreener(unittest.TestCase):
    def test_concentration_preset_clarifier_2ppm_10000m3(self) -> None:
        res = mod.convert_concentration(value=2.0, unit="ppm", volume_m3=10000.0, active_pct=90.0)
        self.assertAlmostEqual(res.ppm_mg_per_l, 2.0, places=6)
        self.assertAlmostEqual(res.pct_w_w, 0.0002, places=8)
        self.assertAlmostEqual(res.kg_per_m3_or_g_per_l, 0.002, places=6)
        self.assertAlmostEqual(res.lb_per_mg_us, 16.690808, places=5)
        self.assertAlmostEqual(res.active_polymer_kg, 20.0, places=6)
        self.assertAlmostEqual(res.supplied_product_kg, 22.222222, places=4)
        self.assertEqual(res.bags_25kg_at_dry_90, 1)

    def test_concentration_preset_oilfield_phpa_pit(self) -> None:
        # 2.0 kg/m3 in 100 m3 mud pit -> 2000 ppm -> 0.701014 lb/bbl -> 200 kg pure -> 222.22 kg @ 90% vs 500 kg @ 40%
        res_dry = mod.convert_concentration(value=2.0, unit="kg_per_m3", volume_m3=100.0, active_pct=90.0)
        self.assertAlmostEqual(res_dry.ppm_mg_per_l, 2000.0, places=6)
        self.assertAlmostEqual(res_dry.pct_w_w, 0.2, places=6)
        self.assertAlmostEqual(res_dry.lb_per_bbl_oilfield, 2000.0 / 2853.01, places=6)
        self.assertAlmostEqual(res_dry.active_polymer_kg, 200.0, places=6)
        self.assertAlmostEqual(res_dry.supplied_product_kg, 222.222222, places=4)
        self.assertEqual(res_dry.bags_25kg_at_dry_90, 9)

        res_ldp = mod.convert_concentration(value=2.0, unit="kg_per_m3", volume_m3=100.0, active_pct=40.0)
        self.assertAlmostEqual(res_ldp.supplied_product_kg, 500.0, places=6)
        self.assertAlmostEqual(res_ldp.equivalent_dry_90_kg, 222.222222, places=4)
        self.assertAlmostEqual(res_ldp.mass_reduction_vs_dry_90_pct, 55.555556, places=4)

    def test_concentration_roundtrip_lb_per_mg_and_lb_per_bbl(self) -> None:
        res_mg = mod.convert_concentration(value=8.345404, unit="lb_per_mg", volume_m3=1000.0)
        self.assertAlmostEqual(res_mg.ppm_mg_per_l, 1.0, places=6)
        res_bbl = mod.convert_concentration(value=1.0, unit="lb_per_bbl", volume_m3=100.0)
        self.assertAlmostEqual(res_bbl.ppm_mg_per_l, 2853.01, places=4)
        self.assertAlmostEqual(res_bbl.kg_per_m3_or_g_per_l, 2.85301, places=5)

    def test_dosage_preset_us_centrifuge_emulsion_to_dry(self) -> None:
        # 20 lb/dt (40% emulsion) -> 10 kg/t DS supplied -> 4.0 kg/t active -> 4.4444 kg/t >=90% dry (55.56% mass cut)
        res = mod.convert_dosage(
            value=20.0,
            unit="lb_short_t",
            source_active_pct=40.0,
            dry_solids_t_day=25.0,
            source_price_usd_mt=2100.0,
            dry_powder_price_usd_mt=2700.0,
        )
        self.assertAlmostEqual(res.kg_per_metric_ton_ds, 10.0, places=6)
        self.assertAlmostEqual(res.lb_per_short_ton_ds, 20.0, places=6)
        self.assertAlmostEqual(res.g_per_metric_ton, 10000.0, places=4)
        self.assertAlmostEqual(res.pct_on_dry_solids, 1.0, places=6)
        self.assertAlmostEqual(res.active_polymer_kg_per_t_ds, 4.0, places=6)
        self.assertAlmostEqual(res.dry_powder_90_kg_per_t_ds, 4.0 / 0.9, places=6)
        self.assertAlmostEqual(res.emulsion_50_kg_per_t_ds, 8.0, places=6)
        self.assertAlmostEqual(res.emulsion_40_kg_per_t_ds, 10.0, places=6)
        self.assertAlmostEqual(res.mass_reduction_switching_to_dry_90_pct, 55.555556, places=4)
        self.assertAlmostEqual(res.daily_supplied_source_kg, 250.0, places=6)
        self.assertAlmostEqual(res.daily_supplied_dry_90_kg, 25.0 * (4.0 / 0.9), places=4)
        self.assertAlmostEqual(res.source_cost_usd_per_t_ds, 21.0, places=4)
        self.assertAlmostEqual(res.dry_90_cost_usd_per_t_ds, 12.0, places=4)
        self.assertAlmostEqual(res.cost_delta_usd_per_t_ds, -9.0, places=4)

    def test_dosage_mining_g_t_and_pct_ds(self) -> None:
        res_gt = mod.convert_dosage(value=35.0, unit="g_t", source_active_pct=90.0)
        self.assertAlmostEqual(res_gt.kg_per_metric_ton_ds, 0.035, places=6)
        self.assertAlmostEqual(res_gt.lb_per_short_ton_ds, 0.07, places=6)
        res_pct = mod.convert_dosage(value=0.6, unit="pct_ds", source_active_pct=90.0)
        self.assertAlmostEqual(res_pct.kg_per_metric_ton_ds, 6.0, places=6)
        self.assertAlmostEqual(res_pct.lb_per_short_ton_ds, 12.0, places=6)

    def test_tds_screen_apam_low_ph_and_cold_water_flags(self) -> None:
        res = mod.screen_tds_grade(duty="mining-tailings", ph=4.2, water_temp_c=6.0, ca_mg_l=600.0)
        self.assertEqual(res.doc_code, "TDS-APAM-HM-01")
        joined = " ".join(res.chemistry_checks)
        self.assertIn("TDS-NPAM-AM-05", joined)
        self.assertIn("Cold make-up water", joined)
        self.assertIn("600 mg/L", joined)
        self.assertIn("60-90 min", res.recommended_aging_time)

    def test_tds_screen_cpam_alkaline_and_no_soda_ash_warning(self) -> None:
        res = mod.screen_tds_grade(duty="sludge-dewatering", ph=9.6, water_temp_c=20.0, ca_mg_l=450.0)
        self.assertEqual(res.doc_code, "TDS-CPAM-HC-03")
        joined = " ".join(res.chemistry_checks)
        self.assertIn("Alkaline hydrolysis warning", joined)
        self.assertIn("never add soda ash", joined)

    def test_tds_screen_phpa_high_calcium_and_paper_insolubles(self) -> None:
        phpa = mod.screen_tds_grade(duty="phpa-drilling", ph=7.8, water_temp_c=25.0, ca_mg_l=450.0)
        self.assertEqual(phpa.doc_code, "TDS-PHPA-DF-06")
        phpa_notes = " ".join(phpa.chemistry_checks)
        self.assertIn("soda ash", phpa_notes)
        self.assertIn("8.5-9.5", phpa_notes)

        paper = mod.screen_tds_grade(duty="paper-retention", ph=7.2, water_temp_c=22.0)
        self.assertEqual(paper.doc_code, "TDS-CPAM-PR-04")
        self.assertIn("0.15%", paper.insolubles_limit)
        self.assertIn("60-100 mesh", " ".join(paper.chemistry_checks))

    def test_tds_screen_all_six_profiles_valid(self) -> None:
        self.assertEqual(len(mod.TDS_PROFILES), 6)
        for duty in mod.TDS_PROFILES:
            res = mod.screen_tds_grade(duty=duty)
            self.assertTrue(res.tds_url.startswith("https://chinapolyacrylamide.com/datasheets/"))
            self.assertEqual(res.active_solids, ">= 90.0% w/w")

    def test_cli_json_smoke_all_subcommands(self) -> None:
        for argv in (
            ["--json", "concentration", "--value", "0.2", "--unit", "pct", "--volume-m3", "5"],
            ["--json", "dosage", "--value", "20", "--unit", "lb_short_t", "--source-active-pct", "40"],
            ["--json", "tds-screen", "--duty", "acidic-brine", "--ph", "3.0", "--ca-mg-l", "800"],
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(argv)
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertIsInstance(payload, dict)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            mod.convert_concentration(value=-1.0, unit="ppm")
        with self.assertRaises(ValueError):
            mod.convert_concentration(value=2.0, unit="ppm", active_pct=5.0)
        with self.assertRaises(ValueError):
            mod.convert_dosage(value=5.0, unit="bad_unit")
        with self.assertRaises(ValueError):
            mod.screen_tds_grade(duty="clarification", ph=15.0)
        with self.assertRaises(ValueError):
            mod.screen_tds_grade(duty="unknown-duty")


if __name__ == "__main__":
    unittest.main()
