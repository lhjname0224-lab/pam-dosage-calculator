#!/usr/bin/env python3
"""
PAM Concentration & Dosage Unit Converter + Factory TDS Screener
=================================================================

Zero-dependency Python 3 module and CLI with exact equation parity against
ChinaPAM's interactive web converters and factory Technical Data Sheets (TDS):
  - https://chinapolyacrylamide.com/tools/pam-concentration-unit-converter
  - https://chinapolyacrylamide.com/tools/polymer-dosage-unit-converter
  - https://chinapolyacrylamide.com/datasheets

Subcommands:
  1. concentration : Convert ppm (mg/L, g/m3), % w/w, kg/m3 (g/L), lb/MG (US),
                     and oilfield lb/bbl; calculate active & supplied product
                     mass for any water or mud-pit volume (freshwater SG ~ 1.0).
  2. dosage        : Convert kg/t DS (g/kg), lb/short ton DS (lb/dt), g/t ore,
                     and % on dry solids; normalize active polymer across
                     >=90% dry granular PAM, 50% LDP, and 40% inverse emulsions.
  3. tds-screen    : Screen ChinaPAM's 6 factory TDS baseline grades
                     (TDS-APAM-HM-01 through TDS-PHPA-DF-06) with live pH,
                     cold-water aging, and divalent-ion (Ca2+) chemistry checks.

Maintained by ChinaPAM (Henan Jinghua New Material Technology Co., Ltd.,
producing polyacrylamide since 2009, 100,000 tons/year, ISO 9001/14001/45001).
Off-page technical desk: info@chinapolyacrylamide.com | +86 176-1315-3157
License: MIT
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Tuple


# Exact conversion constants synchronized with ChinaPAM web tools
LB_PER_MG_PER_PPM = 8.345404        # 1 ppm (mg/L) in freshwater (SG ~ 1.0) = 8.345404 lb / Million US Gal
PPM_PER_LB_PER_BBL = 2853.01        # 1 lb / 42-US-gal oilfield barrel = 2,853.01 mg/L (g/m3) = 2.85301 kg/m3
LB_PER_KG = 2.20462                 # 1 kg = 2.20462 lb
KG_PER_T_PER_LB_SHORT_T = 0.5       # 1 lb / 2,000 lb US short ton = 0.5 kg / 1,000 kg metric ton (exact)
STANDARD_BAG_KG = 25.0              # Standard export kraft / PE bag net weight
DRY_POWDER_BASELINE_PCT = 90.0      # ChinaPAM dry granular PAM active solids baseline (>=90.0% w/w)


@dataclass(frozen=True)
class ConcentrationResult:
    input_value: float
    input_unit: str
    volume_m3: float
    active_pct: float
    ppm_mg_per_l: float
    pct_w_w: float
    kg_per_1000m3: float
    kg_per_m3_or_g_per_l: float
    lb_per_mg_us: float
    lb_per_bbl_oilfield: float
    active_polymer_kg: float
    supplied_product_kg: float
    supplied_product_lb: float
    equivalent_dry_90_kg: float
    mass_reduction_vs_dry_90_pct: Optional[float]
    bags_25kg_at_input_active: int
    bags_25kg_at_dry_90: int
    advisories: List[str]
    density_basis_note: str


@dataclass(frozen=True)
class DosageResult:
    input_value: float
    input_unit: str
    source_active_pct: float
    kg_per_metric_ton_ds: float
    lb_per_short_ton_ds: float
    g_per_metric_ton: float
    pct_on_dry_solids: float
    active_polymer_kg_per_t_ds: float
    dry_powder_90_kg_per_t_ds: float
    emulsion_50_kg_per_t_ds: float
    emulsion_40_kg_per_t_ds: float
    dry_powder_90_lb_per_short_ton: float
    mass_reduction_switching_to_dry_90_pct: Optional[float]
    dry_solids_t_day: Optional[float]
    daily_supplied_source_kg: Optional[float]
    daily_supplied_dry_90_kg: Optional[float]
    monthly_30d_supplied_dry_90_kg: Optional[float]
    source_cost_usd_per_t_ds: Optional[float]
    dry_90_cost_usd_per_t_ds: Optional[float]
    cost_delta_usd_per_t_ds: Optional[float]
    advisories: List[str]


@dataclass(frozen=True)
class TdsGradeProfile:
    duty_key: str
    doc_code: str
    title: str
    ionic_class: str
    mw_band: str
    charge_band: str
    active_solids: str
    residual_monomer: str
    insolubles_limit: str
    dissolution_25c_min: str
    ph_min: float
    ph_max: float
    stock_makedown_range: str
    typical_dose_range: str
    tds_url: str
    product_hub_url: str
    reference_equivalents: Tuple[str, ...]


TDS_PROFILES: Dict[str, TdsGradeProfile] = {
    "mining-tailings": TdsGradeProfile(
        duty_key="mining-tailings",
        doc_code="TDS-APAM-HM-01",
        title="High-Molecular-Weight Anionic Polyacrylamide (APAM) Technical Data Sheet",
        ionic_class="APAM",
        mw_band="18-25 million Da",
        charge_band="20-35 mol% hydrolysis",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.2%",
        dissolution_25c_min="45-60 min",
        ph_min=6.5,
        ph_max=12.0,
        stock_makedown_range="0.10%-0.25% w/w (inline dilute to 0.02%-0.05% before feedwell)",
        typical_dose_range="15-60 g/t dry ore solids",
        tds_url="https://chinapolyacrylamide.com/datasheets/apam-high-mw-mining-tailings-tds",
        product_hub_url="https://chinapolyacrylamide.com/products/anionic-polyacrylamide",
        reference_equivalents=(
            "SNF FLOPAM AN 934 VHM (jar-test equivalent)",
            "BASF Magnafloc 155 / Magnafloc 120L LDP-to-dry (jar-test equivalent)",
            "Kemira Superfloc A-120 (jar-test equivalent)",
        ),
    ),
    "clarification": TdsGradeProfile(
        duty_key="clarification",
        doc_code="TDS-APAM-MM-02",
        title="Medium-Molecular-Weight Anionic Polyacrylamide (APAM) Technical Data Sheet",
        ionic_class="APAM",
        mw_band="10-16 million Da",
        charge_band="20-30 mol% hydrolysis",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.2%",
        dissolution_25c_min="30-50 min",
        ph_min=6.0,
        ph_max=11.5,
        stock_makedown_range="0.10%-0.30% w/w (1.0-3.0 g/L)",
        typical_dose_range="0.5-3.0 mg/L (ppm) behind PAC/FeCl3 coagulant",
        tds_url="https://chinapolyacrylamide.com/datasheets/apam-medium-mw-clarification-tds",
        product_hub_url="https://chinapolyacrylamide.com/products/anionic-polyacrylamide",
        reference_equivalents=(
            "SNF FLOPAM AN 926 (jar-test equivalent)",
            "Solenis Praestol 2530 (jar-test equivalent)",
            "Kemira Superfloc A-110 (jar-test equivalent)",
        ),
    ),
    "sludge-dewatering": TdsGradeProfile(
        duty_key="sludge-dewatering",
        doc_code="TDS-CPAM-HC-03",
        title="High-Charge Cationic Polyacrylamide (CPAM) Sludge Dewatering Technical Data Sheet",
        ionic_class="CPAM",
        mw_band="8-12 million Da",
        charge_band="40-60 mol% cationic charge (custom 60-80 mol% for high-G centrifuges)",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.2%",
        dissolution_25c_min="45-60 min",
        ph_min=4.0,
        ph_max=9.0,
        stock_makedown_range="0.15%-0.30% w/w (1.5-3.0 g/L)",
        typical_dose_range="4-8 kg/t DS (belt/screw press); 6-12 kg/t DS (high-G centrifuge)",
        tds_url="https://chinapolyacrylamide.com/datasheets/cpam-high-charge-sludge-dewatering-tds",
        product_hub_url="https://chinapolyacrylamide.com/products/cationic-polyacrylamide",
        reference_equivalents=(
            "BASF Zetag 8180 / 8185 (jar-test equivalent)",
            "SNF FLOPAM FO 4650 (jar-test equivalent)",
            "SNF FLOPAM EM 640 HIB emulsion-to-dry route (jar-test equivalent)",
        ),
    ),
    "paper-retention": TdsGradeProfile(
        duty_key="paper-retention",
        doc_code="TDS-CPAM-PR-04",
        title="Medium-Charge Cationic Polyacrylamide (CPAM) Papermaking Retention Aid TDS",
        ionic_class="CPAM",
        mw_band="8-15 million Da",
        charge_band="20-35 mol% cationic charge (10-20 mol% low-charge available)",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.15% (clean wire & press-felt protection)",
        dissolution_25c_min="45-60 min",
        ph_min=5.0,
        ph_max=8.5,
        stock_makedown_range="0.10%-0.20% w/w (inline dilute to 0.02%-0.05% + 60-100 mesh strainer)",
        typical_dose_range="0.20-0.80 kg/t paper (0.4-1.6 lb/short ton)",
        tds_url="https://chinapolyacrylamide.com/datasheets/cpam-medium-charge-paper-retention-tds",
        product_hub_url="https://chinapolyacrylamide.com/solutions/paper-making/retention-drainage",
        reference_equivalents=(
            "SNF FLOPAM FO 4290 (jar-test equivalent)",
            "SNF FLOPAM FO 4440 (jar-test equivalent)",
            "Kemira Superfloc C-492 (jar-test equivalent)",
        ),
    ),
    "acidic-brine": TdsGradeProfile(
        duty_key="acidic-brine",
        doc_code="TDS-NPAM-AM-05",
        title="Nonionic Polyacrylamide (NPAM) Acidic & High-Salinity Flocculant TDS",
        ionic_class="NPAM",
        mw_band="8-15 million Da",
        charge_band="< 5 mol% (electrically neutral)",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.2%",
        dissolution_25c_min="60-90 min",
        ph_min=1.0,
        ph_max=8.0,
        stock_makedown_range="0.10%-0.20% w/w (1.0-2.0 g/L)",
        typical_dose_range="1.0-5.0 mg/L (clarification) or 20-80 g/t (acid leach)",
        tds_url="https://chinapolyacrylamide.com/datasheets/npam-acidic-mineral-flocculant-tds",
        product_hub_url="https://chinapolyacrylamide.com/products/nonionic-polyacrylamide",
        reference_equivalents=(
            "Kemira Superfloc N-300 (jar-test equivalent)",
            "SNF FLOPAM FA 920 VHM (jar-test equivalent)",
            "BASF Magnafloc 333 (jar-test equivalent)",
        ),
    ),
    "phpa-drilling": TdsGradeProfile(
        duty_key="phpa-drilling",
        doc_code="TDS-PHPA-DF-06",
        title="Oilfield PHPA Drilling Fluid & Shale Inhibitor Technical Data Sheet",
        ionic_class="PHPA",
        mw_band="12-20 million Da (custom 8-22M Da bands)",
        charge_band="25-35 mol% hydrolysis",
        active_solids=">= 90.0% w/w",
        residual_monomer="<= 0.05%",
        insolubles_limit="<= 0.2%",
        dissolution_25c_min="Slow mud-hopper addition (10-15 min per 25 kg sack)",
        ph_min=8.5,
        ph_max=10.5,
        stock_makedown_range="Direct hopper shear or 0.10%-0.30% w/w premix (Ca2+ < 300 mg/L)",
        typical_dose_range="1.0-3.0 kg/m3 (0.35-1.05 lb/bbl) shale inhibition; 0.3-1.0 kg/m3 extender",
        tds_url="https://chinapolyacrylamide.com/datasheets/phpa-drilling-fluid-shale-inhibitor-tds",
        product_hub_url="https://chinapolyacrylamide.com/products/specialty",
        reference_equivalents=(
            "SNF FLODRILL PAM 1040 (jar-test equivalent)",
            "SNF FLOPAAM 3330S (EOR / high-salinity brine reference)",
        ),
    ),
}


@dataclass(frozen=True)
class TdsScreenResult:
    duty_key: str
    doc_code: str
    title: str
    ionic_class: str
    mw_band: str
    charge_band: str
    active_solids: str
    residual_monomer: str
    insolubles_limit: str
    recommended_aging_time: str
    operating_ph_window: str
    stock_makedown_range: str
    typical_dose_range: str
    tds_url: str
    product_hub_url: str
    reference_equivalents: List[str]
    input_ph: Optional[float]
    input_water_temp_c: float
    input_ca_mg_l: Optional[float]
    chemistry_checks: List[str]


def _validate_finite_non_negative(value: float, name: str) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0 (got {value}).")


def _validate_active_pct(active_pct: float, name: str = "active_pct") -> None:
    if not math.isfinite(active_pct) or active_pct < 10.0 or active_pct > 100.0:
        raise ValueError(f"{name} must be between 10 and 100 percent (got {active_pct}).")


def convert_concentration(
    value: float,
    unit: str,
    volume_m3: float = 1000.0,
    active_pct: float = DRY_POWDER_BASELINE_PCT,
) -> ConcentrationResult:
    """Convert PAM concentration across metric, US waterworks, and oilfield units."""
    _validate_finite_non_negative(value, "value")
    _validate_finite_non_negative(volume_m3, "volume_m3")
    _validate_active_pct(active_pct, "active_pct")

    unit_norm = unit.strip().lower()
    if unit_norm == "ppm":
        ppm = value
    elif unit_norm == "pct":
        ppm = value * 10000.0
    elif unit_norm == "kg_per_m3":
        ppm = value * 1000.0
    elif unit_norm == "lb_per_mg":
        ppm = value / LB_PER_MG_PER_PPM
    elif unit_norm == "lb_per_bbl":
        ppm = value * PPM_PER_LB_PER_BBL
    else:
        raise ValueError(
            f"Unsupported concentration unit '{unit}'. "
            "Use one of: ppm, pct, kg_per_m3, lb_per_mg, lb_per_bbl."
        )

    pct_w_w = ppm / 10000.0
    kg_per_m3 = ppm / 1000.0
    lb_per_mg = ppm * LB_PER_MG_PER_PPM
    lb_per_bbl = ppm / PPM_PER_LB_PER_BBL

    active_polymer_kg = (ppm * volume_m3) / 1000.0
    supplied_product_kg = active_polymer_kg / (active_pct / 100.0)
    supplied_product_lb = supplied_product_kg * LB_PER_KG
    equivalent_dry_90_kg = active_polymer_kg / (DRY_POWDER_BASELINE_PCT / 100.0)

    mass_reduction_pct: Optional[float] = None
    if active_pct < DRY_POWDER_BASELINE_PCT and supplied_product_kg > 0:
        mass_reduction_pct = (1.0 - (equivalent_dry_90_kg / supplied_product_kg)) * 100.0

    bags_input = math.ceil(supplied_product_kg / STANDARD_BAG_KG) if supplied_product_kg > 0 else 0
    bags_dry_90 = math.ceil(equivalent_dry_90_kg / STANDARD_BAG_KG) if equivalent_dry_90_kg > 0 else 0

    advisories: List[str] = []
    if pct_w_w > 0.30:
        advisories.append(
            "Concentration exceeds 0.30% w/w (3,000 ppm): dry PAM stock solutions above 0.25%-0.30% w/w "
            "build high transfer viscosity and disperse unevenly unless inline-diluted to 0.02%-0.05% w/w."
        )
    if active_pct < 60.0 and supplied_product_kg > 0:
        ratio = DRY_POWDER_BASELINE_PCT / active_pct
        advisories.append(
            f"Active-solids comparison: switching from {active_pct:.1f}% liquid/emulsion to >=90% dry PAM "
            f"cuts shipped product weight by {mass_reduction_pct:.1f}% ({ratio:.2f}x active concentration ratio)."
        )
    if not advisories:
        advisories.append(
            "Standard freshwater concentration range confirmed. Verify exact polymer grade and dosing point "
            "with site jar testing in your plant process water."
        )

    return ConcentrationResult(
        input_value=value,
        input_unit=unit_norm,
        volume_m3=volume_m3,
        active_pct=active_pct,
        ppm_mg_per_l=ppm,
        pct_w_w=pct_w_w,
        kg_per_1000m3=ppm,
        kg_per_m3_or_g_per_l=kg_per_m3,
        lb_per_mg_us=lb_per_mg,
        lb_per_bbl_oilfield=lb_per_bbl,
        active_polymer_kg=active_polymer_kg,
        supplied_product_kg=supplied_product_kg,
        supplied_product_lb=supplied_product_lb,
        equivalent_dry_90_kg=equivalent_dry_90_kg,
        mass_reduction_vs_dry_90_pct=mass_reduction_pct,
        bags_25kg_at_input_active=bags_input,
        bags_25kg_at_dry_90=bags_dry_90,
        advisories=advisories,
        density_basis_note="Freshwater/dilute aqueous basis (SG ~ 1.0 kg/L where 1 ppm = 1 mg/L = 1 g/m3).",
    )


def convert_dosage(
    value: float,
    unit: str,
    source_active_pct: float = DRY_POWDER_BASELINE_PCT,
    dry_solids_t_day: Optional[float] = None,
    source_price_usd_mt: Optional[float] = None,
    dry_powder_price_usd_mt: Optional[float] = None,
) -> DosageResult:
    """Convert dry-solids polymer dosage units and normalize active polymer parity."""
    _validate_finite_non_negative(value, "value")
    _validate_active_pct(source_active_pct, "source_active_pct")

    if dry_solids_t_day is not None:
        _validate_finite_non_negative(dry_solids_t_day, "dry_solids_t_day")
    if source_price_usd_mt is not None:
        _validate_finite_non_negative(source_price_usd_mt, "source_price_usd_mt")
    if dry_powder_price_usd_mt is not None:
        _validate_finite_non_negative(dry_powder_price_usd_mt, "dry_powder_price_usd_mt")

    unit_norm = unit.strip().lower()
    if unit_norm == "kg_t":
        kg_per_t = value
    elif unit_norm == "lb_short_t":
        kg_per_t = value * KG_PER_T_PER_LB_SHORT_T
    elif unit_norm == "g_t":
        kg_per_t = value / 1000.0
    elif unit_norm == "pct_ds":
        kg_per_t = value * 10.0
    else:
        raise ValueError(
            f"Unsupported dosage unit '{unit}'. "
            "Use one of: kg_t, lb_short_t, g_t, pct_ds."
        )

    lb_per_short_t = kg_per_t * 2.0
    g_per_t = kg_per_t * 1000.0
    pct_ds = kg_per_t / 10.0

    active_kg_per_t = kg_per_t * (source_active_pct / 100.0)
    dry_90_kg_per_t = active_kg_per_t / 0.90
    emulsion_50_kg_per_t = active_kg_per_t / 0.50
    emulsion_40_kg_per_t = active_kg_per_t / 0.40
    dry_90_lb_per_short_t = dry_90_kg_per_t * 2.0

    mass_reduction_pct: Optional[float] = None
    if source_active_pct < DRY_POWDER_BASELINE_PCT and kg_per_t > 0:
        mass_reduction_pct = (1.0 - (dry_90_kg_per_t / kg_per_t)) * 100.0

    daily_source_kg = dry_solids_t_day * kg_per_t if dry_solids_t_day is not None else None
    daily_dry_90_kg = dry_solids_t_day * dry_90_kg_per_t if dry_solids_t_day is not None else None
    monthly_dry_90_kg = daily_dry_90_kg * 30.0 if daily_dry_90_kg is not None else None

    source_cost_per_t_ds: Optional[float] = None
    dry_90_cost_per_t_ds: Optional[float] = None
    cost_delta: Optional[float] = None
    if source_price_usd_mt is not None:
        source_cost_per_t_ds = (kg_per_t / 1000.0) * source_price_usd_mt
    if dry_powder_price_usd_mt is not None:
        dry_90_cost_per_t_ds = (dry_90_kg_per_t / 1000.0) * dry_powder_price_usd_mt
    if source_cost_per_t_ds is not None and dry_90_cost_per_t_ds is not None:
        cost_delta = dry_90_cost_per_t_ds - source_cost_per_t_ds

    advisories: List[str] = []
    if source_active_pct < DRY_POWDER_BASELINE_PCT and mass_reduction_pct is not None:
        advisories.append(
            f"Converting from {source_active_pct:.1f}% active liquid/emulsion ({kg_per_t:.3f} kg/t DS) to "
            f">=90% dry PAM ({dry_90_kg_per_t:.3f} kg/t DS) reduces delivered product mass by {mass_reduction_pct:.1f}% "
            "at identical active polymer loading."
        )
    if kg_per_t > 15.0:
        advisories.append(
            "Dosage exceeds 15 kg/t DS (>30 lb/short ton): verify whether the plant is experiencing "
            "charge reversal, under-aged polymer hydration, or cationic charge mismatch on fresh sludge."
        )
    if (source_price_usd_mt is None) != (dry_powder_price_usd_mt is None):
        advisories.append(
            "Provide both --source-price-usd-mt and --dry-powder-price-usd-mt to compute net USD/t DS cost delta."
        )
    if not advisories:
        advisories.append(
            "Benchmark equivalent active polymer loading on fresh sludge or slurry in side-by-side jar tests "
            "before committing to full-scale pump calibration."
        )

    return DosageResult(
        input_value=value,
        input_unit=unit_norm,
        source_active_pct=source_active_pct,
        kg_per_metric_ton_ds=kg_per_t,
        lb_per_short_ton_ds=lb_per_short_t,
        g_per_metric_ton=g_per_t,
        pct_on_dry_solids=pct_ds,
        active_polymer_kg_per_t_ds=active_kg_per_t,
        dry_powder_90_kg_per_t_ds=dry_90_kg_per_t,
        emulsion_50_kg_per_t_ds=emulsion_50_kg_per_t,
        emulsion_40_kg_per_t_ds=emulsion_40_kg_per_t,
        dry_powder_90_lb_per_short_ton=dry_90_lb_per_short_t,
        mass_reduction_switching_to_dry_90_pct=mass_reduction_pct,
        dry_solids_t_day=dry_solids_t_day,
        daily_supplied_source_kg=daily_source_kg,
        daily_supplied_dry_90_kg=daily_dry_90_kg,
        monthly_30d_supplied_dry_90_kg=monthly_dry_90_kg,
        source_cost_usd_per_t_ds=source_cost_per_t_ds,
        dry_90_cost_usd_per_t_ds=dry_90_cost_per_t_ds,
        cost_delta_usd_per_t_ds=cost_delta,
        advisories=advisories,
    )


def screen_tds_grade(
    duty: str,
    ph: Optional[float] = None,
    water_temp_c: float = 25.0,
    ca_mg_l: Optional[float] = None,
) -> TdsScreenResult:
    """Screen ChinaPAM's 6 factory TDS baselines against site pH, temperature, and Ca2+."""
    duty_norm = duty.strip().lower()
    if duty_norm not in TDS_PROFILES:
        raise ValueError(
            f"Unsupported duty '{duty}'. Choose from: {', '.join(sorted(TDS_PROFILES.keys()))}."
        )
    if ph is not None and (not math.isfinite(ph) or ph < 0.0 or ph > 14.0):
        raise ValueError(f"pH must be between 0.0 and 14.0 (got {ph}).")
    if not math.isfinite(water_temp_c) or water_temp_c < 0.0 or water_temp_c > 100.0:
        raise ValueError(f"water_temp_c must be between 0 and 100 C (got {water_temp_c}).")
    if ca_mg_l is not None:
        _validate_finite_non_negative(ca_mg_l, "ca_mg_l")

    prof = TDS_PROFILES[duty_norm]
    checks: List[str] = []

    # Aging time adjustment for cold make-up water (<10 C)
    if water_temp_c < 10.0:
        if prof.ionic_class == "NPAM":
            aging_time = "90-120 min (cold-water adjustment below 10 C; baseline 60-90 min at 25 C)"
        elif prof.ionic_class == "PHPA":
            aging_time = "Extended hopper circulation / 60-90 min premix below 10 C"
        else:
            aging_time = f"60-90 min (cold-water adjustment below 10 C; baseline {prof.dissolution_25c_min} at 25 C)"
        checks.append(
            f"Cold make-up water ({water_temp_c:.1f} C): extend hydration residence time so polymer chains "
            "uncoil completely before dosing."
        )
    else:
        aging_time = f"{prof.dissolution_25c_min} at 15-30 C"

    # pH compatibility checks
    if ph is not None:
        if prof.ionic_class == "APAM" and ph < 5.5:
            checks.append(
                f"Low-pH warning (pH {ph:.1f} < 5.5): APAM carboxylate groups protonate and coil below pH 5.5; "
                "screen Nonionic PAM (TDS-NPAM-AM-05, pH 1.0-8.0) instead."
            )
        elif prof.ionic_class == "CPAM" and ph > 9.0:
            checks.append(
                f"Alkaline hydrolysis warning (pH {ph:.1f} > 9.0): CPAM ester linkages hydrolyze rapidly above "
                "pH 9.0, causing charge loss and dose spikes; keep make-up water below pH 8.5."
            )
        elif prof.ionic_class == "PHPA" and ph < 8.5:
            checks.append(
                f"Drilling make-up pH ({ph:.1f}) is below target 8.5-9.5: adjust alkalinity before shearing "
                "PHPA through the mud hopper."
            )
        elif ph < prof.ph_min or ph > prof.ph_max:
            checks.append(
                f"Site pH {ph:.1f} sits outside the standard {prof.doc_code} window ({prof.ph_min:.1f}-{prof.ph_max:.1f}); "
                "confirm polymer stability via site jar test."
            )
        else:
            checks.append(
                f"Site pH {ph:.1f} sits cleanly inside the {prof.doc_code} operating window "
                f"({prof.ph_min:.1f}-{prof.ph_max:.1f})."
            )

    # Calcium divalent-ion checks (strictly chemistry-gated by ionic class)
    if ca_mg_l is not None:
        if prof.ionic_class == "PHPA":
            if ca_mg_l >= 300.0:
                checks.append(
                    f"High Ca2+ ({ca_mg_l:.0f} mg/L >= 300 mg/L): divalent Ca2+ coils anionic PHPA carboxylate "
                    "chains (distinct from mechanical fisheye lumps). Pre-treat make-up water with soda ash "
                    "(Na2CO3) before hopper addition; use pam_makedown_and_freight_planner.py brine-check for dose."
                )
            else:
                checks.append(
                    f"Make-up water Ca2+ ({ca_mg_l:.0f} mg/L < 300 mg/L) meets standard PHPA drilling-fluid practice."
                )
        elif prof.ionic_class == "APAM":
            if ca_mg_l >= 500.0:
                checks.append(
                    f"Elevated Ca2+ ({ca_mg_l:.0f} mg/L): high divalent hardness can compress high-hydrolysis "
                    "APAM chains; benchmark lower-hydrolysis APAM (10-20 mol%) or NPAM in process water."
                )
            else:
                checks.append(
                    f"Make-up water Ca2+ ({ca_mg_l:.0f} mg/L) is compatible with standard APAM make-down."
                )
        elif prof.ionic_class == "NPAM":
            checks.append(
                f"Neutral NPAM amide backbone tolerates elevated Ca2+ ({ca_mg_l:.0f} mg/L) and multivalent brines "
                "without carboxylate precipitation."
            )
        elif prof.ionic_class == "CPAM":
            checks.append(
                f"Ca2+ ({ca_mg_l:.0f} mg/L) does not crosslink cationic CPAM chains; never add soda ash (Na2CO3) "
                "to CPAM make-up water because high pH accelerates ester hydrolysis."
            )

    if duty_norm == "paper-retention":
        checks.append(
            "Wet-end felt protection: TDS-CPAM-PR-04 holds insolubles <= 0.15%; pass aged stock through a "
            "60-100 mesh inline basket strainer before approach flow."
        )
    elif duty_norm == "phpa-drilling":
        checks.append(
            "Thermal stability: up to 120 C continuous (135 C short-term with O2 scavenger) in fresh/KCl mud. "
            "Pair with PAC-LV/HV or starch for API filtration control."
        )

    if not checks:
        checks.append(
            f"Standard factory baseline for {prof.doc_code} confirmed. Run side-by-side jar tests in site water "
            "with free 500 g-1 kg Henan Jinghua lab samples."
        )

    return TdsScreenResult(
        duty_key=prof.duty_key,
        doc_code=prof.doc_code,
        title=prof.title,
        ionic_class=prof.ionic_class,
        mw_band=prof.mw_band,
        charge_band=prof.charge_band,
        active_solids=prof.active_solids,
        residual_monomer=prof.residual_monomer,
        insolubles_limit=prof.insolubles_limit,
        recommended_aging_time=aging_time,
        operating_ph_window=f"pH {prof.ph_min:.1f}-{prof.ph_max:.1f}",
        stock_makedown_range=prof.stock_makedown_range,
        typical_dose_range=prof.typical_dose_range,
        tds_url=prof.tds_url,
        product_hub_url=prof.product_hub_url,
        reference_equivalents=list(prof.reference_equivalents),
        input_ph=ph,
        input_water_temp_c=water_temp_c,
        input_ca_mg_l=ca_mg_l,
        chemistry_checks=checks,
    )


def _print_concentration(res: ConcentrationResult) -> None:
    print("=== PAM Concentration Unit Conversion ===")
    print(f"Input                 : {res.input_value:g} {res.input_unit}")
    print(f"ppm / mg/L / g/m3     : {res.ppm_mg_per_l:,.4f}")
    print(f"% w/w (stock basis)   : {res.pct_w_w:.6f}%")
    print(f"kg per 1,000 m3       : {res.kg_per_1000m3:,.4f} kg")
    print(f"kg/m3 (g/L)           : {res.kg_per_m3_or_g_per_l:,.4f}")
    print(f"lb / Million US Gal   : {res.lb_per_mg_us:,.4f} lb/MG")
    print(f"Oilfield lb / bbl     : {res.lb_per_bbl_oilfield:,.4f} lb/bbl")
    print("")
    print(f"--- Mass for {res.volume_m3:,.2f} m3 Water ({res.active_pct:.1f}% Active Product) ---")
    print(f"Active polymer mass   : {res.active_polymer_kg:,.3f} kg")
    print(f"Supplied product      : {res.supplied_product_kg:,.3f} kg ({res.supplied_product_lb:,.2f} lb)")
    pack_label = "25 kg bags (input %)" if res.active_pct >= 80.0 else "25 kg pails (input %)"
    print(f"{pack_label:<22}: {res.bags_25kg_at_input_active}")
    print(f"Equiv. >=90% dry PAM  : {res.equivalent_dry_90_kg:,.3f} kg ({res.bags_25kg_at_dry_90} x 25 kg bags)")
    if res.mass_reduction_vs_dry_90_pct is not None:
        print(f"Weight cut vs dry PAM : {res.mass_reduction_vs_dry_90_pct:.2f}%")
    print(f"Density basis         : {res.density_basis_note}")
    print("")
    print("Engineering Notes:")
    for note in res.advisories:
        print(f"  - {note}")
    print("Web Tool : https://chinapolyacrylamide.com/tools/pam-concentration-unit-converter")


def _print_dosage(res: DosageResult) -> None:
    print("=== Polymer Dosage Unit Conversion & Active-Solids Parity ===")
    print(f"Input                 : {res.input_value:g} {res.input_unit} ({res.source_active_pct:.1f}% active)")
    print(f"kg / metric ton DS    : {res.kg_per_metric_ton_ds:,.4f} kg/t DS (g/kg)")
    print(f"lb / US short ton DS  : {res.lb_per_short_ton_ds:,.4f} lb/dt")
    print(f"g / metric ton solids : {res.g_per_metric_ton:,.2f} g/t")
    print(f"% on dry solids       : {res.pct_on_dry_solids:.5f}%")
    print("")
    print(f"--- Active-Basis Equivalents (Active Polymer = {res.active_polymer_kg_per_t_ds:,.4f} kg/t DS) ---")
    print(f"Dry PAM powder (>=90%): {res.dry_powder_90_kg_per_t_ds:,.4f} kg/t DS ({res.dry_powder_90_lb_per_short_ton:,.4f} lb/dt)")
    print(f"50% LDP / emulsion    : {res.emulsion_50_kg_per_t_ds:,.4f} kg/t DS")
    print(f"40% inverse emulsion  : {res.emulsion_40_kg_per_t_ds:,.4f} kg/t DS")
    if res.mass_reduction_switching_to_dry_90_pct is not None:
        print(f"Mass cut to >=90% dry : {res.mass_reduction_switching_to_dry_90_pct:.2f}%")
    if res.dry_solids_t_day is not None:
        print("")
        print(f"--- Plant Throughput ({res.dry_solids_t_day:,.2f} metric tons DS/day) ---")
        print(f"Daily source product  : {res.daily_supplied_source_kg:,.2f} kg/day")
        print(f"Daily >=90% dry PAM   : {res.daily_supplied_dry_90_kg:,.2f} kg/day")
        print(f"Monthly (30d) dry PAM : {res.monthly_30d_supplied_dry_90_kg:,.2f} kg/month")
    if res.source_cost_usd_per_t_ds is not None or res.dry_90_cost_usd_per_t_ds is not None:
        print("")
        print("--- Active-Basis Cost per Dry Metric Ton ---")
        if res.source_cost_usd_per_t_ds is not None:
            print(f"Source product cost   : ${res.source_cost_usd_per_t_ds:,.2f} / t DS")
        if res.dry_90_cost_usd_per_t_ds is not None:
            print(f">=90% dry PAM cost    : ${res.dry_90_cost_usd_per_t_ds:,.2f} / t DS")
        if res.cost_delta_usd_per_t_ds is not None:
            print(f"Net delta (dry - src) : ${res.cost_delta_usd_per_t_ds:+,.2f} / t DS")
    print("")
    print("Engineering Notes:")
    for note in res.advisories:
        print(f"  - {note}")
    print("Web Tool : https://chinapolyacrylamide.com/tools/polymer-dosage-unit-converter")


def _print_tds(res: TdsScreenResult) -> None:
    print(f"=== ChinaPAM Factory TDS Screening: {res.doc_code} ===")
    print(f"Title                 : {res.title}")
    print(f"Ionic Class           : {res.ionic_class}")
    print(f"Molecular Weight Band : {res.mw_band}")
    print(f"Charge / Hydrolysis   : {res.charge_band}")
    print(f"Active Solids         : {res.active_solids}")
    print(f"Residual Monomer      : {res.residual_monomer} (HPLC lot COA)")
    print(f"Insoluble Matter      : {res.insolubles_limit}")
    print(f"Operating pH Window   : {res.operating_ph_window}")
    print(f"Recommended Aging     : {res.recommended_aging_time}")
    print(f"Stock Make-Down       : {res.stock_makedown_range}")
    print(f"Typical Field Dosage  : {res.typical_dose_range}")
    print(f"Printable Factory TDS : {res.tds_url}")
    print(f"Product / Solution Hub: {res.product_hub_url}")
    print("Reference Benchmarks  :")
    for eq in res.reference_equivalents:
        print(f"  - {eq}")
    print("Chemistry & Field Checks:")
    for chk in res.chemistry_checks:
        print(f"  - {chk}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ChinaPAM PAM Concentration & Dosage Unit Converter + Factory TDS Screener."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output for spreadsheets, SCADA, or procurement briefs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_conc = sub.add_parser("concentration", help="Convert ppm, % w/w, kg/m3, lb/MG, and lb/bbl.")
    p_conc.add_argument("--value", type=float, required=True, help="Concentration value (>= 0).")
    p_conc.add_argument(
        "--unit",
        required=True,
        choices=["ppm", "pct", "kg_per_m3", "lb_per_mg", "lb_per_bbl"],
        help="Input concentration unit.",
    )
    p_conc.add_argument("--volume-m3", type=float, default=1000.0, help="Water or mud-pit volume in m3 (default: 1000).")
    p_conc.add_argument(
        "--active-pct",
        type=float,
        default=90.0,
        help="Supplied product active solids %% (10-100; dry PAM = 90, emulsion = 30-50).",
    )

    p_dose = sub.add_parser("dosage", help="Convert kg/t DS, lb/short ton (lb/dt), g/t, and % on dry solids.")
    p_dose.add_argument("--value", type=float, required=True, help="As-supplied dosage value (>= 0).")
    p_dose.add_argument(
        "--unit",
        required=True,
        choices=["kg_t", "lb_short_t", "g_t", "pct_ds"],
        help="Input dosage unit.",
    )
    p_dose.add_argument(
        "--source-active-pct",
        type=float,
        default=90.0,
        help="Active solids %% of current supplied product (10-100; default: 90).",
    )
    p_dose.add_argument(
        "--dry-solids-t-day",
        type=float,
        default=None,
        help="Optional dry solids throughput in metric tons/day for daily and 30-day mass estimates.",
    )
    p_dose.add_argument(
        "--source-price-usd-mt",
        type=float,
        default=None,
        help="Optional delivered price of current product in USD/metric ton.",
    )
    p_dose.add_argument(
        "--dry-powder-price-usd-mt",
        type=float,
        default=None,
        help="Optional delivered price of >=90%% dry PAM powder in USD/metric ton.",
    )

    p_tds = sub.add_parser("tds-screen", help="Screen ChinaPAM's 6 factory TDS baselines against site chemistry.")
    p_tds.add_argument(
        "--duty",
        required=True,
        choices=sorted(TDS_PROFILES.keys()),
        help="Industrial duty profile.",
    )
    p_tds.add_argument("--ph", type=float, default=None, help="Optional water/slurry pH (0-14).")
    p_tds.add_argument("--water-temp-c", type=float, default=25.0, help="Make-up water temperature in C (default: 25).")
    p_tds.add_argument("--ca-mg-l", type=float, default=None, help="Optional make-up water calcium (Ca2+) in mg/L.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "concentration":
            res = convert_concentration(
                value=args.value,
                unit=args.unit,
                volume_m3=args.volume_m3,
                active_pct=args.active_pct,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
            else:
                _print_concentration(res)
            return 0

        if args.command == "dosage":
            res = convert_dosage(
                value=args.value,
                unit=args.unit,
                source_active_pct=args.source_active_pct,
                dry_solids_t_day=args.dry_solids_t_day,
                source_price_usd_mt=args.source_price_usd_mt,
                dry_powder_price_usd_mt=args.dry_powder_price_usd_mt,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
            else:
                _print_dosage(res)
            return 0

        if args.command == "tds-screen":
            res = screen_tds_grade(
                duty=args.duty,
                ph=args.ph,
                water_temp_c=args.water_temp_c,
                ca_mg_l=args.ca_mg_l,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
            else:
                _print_tds(res)
            return 0

    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
