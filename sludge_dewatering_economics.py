#!/usr/bin/env python3
"""
Sludge Dewatering Polymer Economics, Solids Capture Mass Balance & Make-Down Tank Sizing.

Pure Python 3 standard-library engineering module (zero external dependencies) for
wastewater process engineers and procurement teams screening cationic polyacrylamide
(CPAM) dewatering performance and comparing dry powder vs. inverse emulsion economics.

Two engineering safeguards enforced throughout:
  1. Dose basis is always explicit ('supplied_product' or 'active_polymer') — never guessed.
  2. Active polymer fraction is never silently defaulted; if an active-basis dose is
     supplied without a confirmed product active fraction, procurement quantities return None.

Interactive web calculators & technical references (ChinaPAM / Henan Jinghua):
  - Sludge Dewatering Polymer Cost Calculator:
    https://chinapolyacrylamide.com/tools/sludge-dewatering-polymer-cost-calculator
  - PAM Solution Preparation & Tank Capacity Calculator:
    https://chinapolyacrylamide.com/tools/pam-solution-preparation-tank-calculator
  - PAM Dosage & Monthly Consumption Calculator:
    https://chinapolyacrylamide.com/tools/pam-dosage-consumption-calculator
  - Centrifuge Solids Capture Mass Balance Guide:
    https://chinapolyacrylamide.com/blog/sludge-centrifuge-solids-capture-mass-balance
  - Cationic Polyacrylamide (CPAM) Product Hub:
    https://chinapolyacrylamide.com/products/cationic-polyacrylamide

License: MIT
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from typing import Literal, Optional

DoseBasis = Literal["supplied_product", "active_polymer"]

VALID_DOSE_BASES = ("supplied_product", "active_polymer")


@dataclass(frozen=True)
class DewateringEconomicsResult:
    """Computed sludge dry solids throughput, polymer consumption, cost, and tank sizing."""

    wet_sludge_t_day: float
    dry_solids_t_day: float
    dry_solids_kg_hour: float
    dose_basis: DoseBasis
    dose_kg_per_t_ds: float
    active_fraction_pct: Optional[float]
    supplied_kg_per_t_ds: Optional[float]
    active_kg_per_t_ds: Optional[float]
    supplied_kg_day: Optional[float]
    supplied_kg_month: Optional[float]
    supplied_t_year: Optional[float]
    active_kg_day: Optional[float]
    cost_usd_per_t_ds: Optional[float]
    cost_usd_per_day: Optional[float]
    cost_usd_per_month: Optional[float]
    active_normalized_price_usd_per_t: Optional[float]
    solution_m3_day: Optional[float]
    solution_feed_l_hour: Optional[float]
    batch_working_tank_m3: Optional[float]
    gross_tank_volume_m3: Optional[float]


@dataclass(frozen=True)
class SolidsCaptureResult:
    """Three-solids mass-balance output for centrifuges, belt presses, or screw presses."""

    feed_wet_t_day: float
    feed_dry_solids_t_day: float
    solids_capture_pct: float
    cake_dry_solids_t_day: float
    cake_wet_t_day: float
    centrate_wet_t_day: float
    centrate_dry_solids_t_day: float
    mass_balance_closure_error_t_day: float
    target_cake_solids_pct: Optional[float]
    target_cake_wet_t_day: Optional[float]
    daily_wet_cake_reduction_t_day: Optional[float]
    annual_wet_cake_reduction_t_year: Optional[float]
    annual_hauling_savings_usd: Optional[float]


@dataclass(frozen=True)
class FormComparisonResult:
    """Apples-to-apples active-polymer comparison between dry powder and inverse emulsion."""

    dry_solids_t_day: float
    active_dose_kg_per_t_ds: float
    operating_days_year: int
    powder_active_pct: float
    powder_price_usd_per_t: float
    powder_active_usd_per_t: float
    powder_supplied_t_year: float
    powder_annual_spend_usd: float
    emulsion_active_pct: float
    emulsion_price_usd_per_t: float
    emulsion_active_usd_per_t: float
    emulsion_supplied_t_year: float
    emulsion_annual_spend_usd: float
    lower_cost_form: str
    annual_chemical_delta_usd: float
    emulsion_to_powder_mass_ratio: float


def _require_positive(name: str, value: float) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite number greater than 0 (got {value}).")


def _require_non_negative(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0 (got {value}).")


def _require_int_range(name: str, value: int, low: int, high: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer between {low} and {high} (got {value!r}).")
    if value < low or value > high:
        raise ValueError(f"{name} must be between {low} and {high} (got {value}).")


def _require_percent(name: str, value: float, allow_zero: bool = False) -> None:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite percentage (got {value}).")
    if allow_zero:
        if value < 0 or value > 100:
            raise ValueError(f"{name} must be between 0 and 100% (got {value}).")
    else:
        if value <= 0 or value > 100:
            raise ValueError(f"{name} must be in (0, 100]% (got {value}).")


def calculate_dewatering_economics(
    sludge_flow_m3_day: float,
    feed_solids_pct: float,
    dose_kg_per_t_ds: float,
    dose_basis: DoseBasis,
    *,
    sludge_sg: float = 1.02,
    active_fraction_pct: Optional[float] = None,
    unit_price_usd_per_t: Optional[float] = None,
    operating_hours_day: float = 24.0,
    operating_days_month: int = 30,
    operating_days_year: int = 365,
    solution_conc_pct: Optional[float] = None,
    batches_per_day: float = 4.0,
    tank_fill_factor: float = 0.80,
) -> DewateringEconomicsResult:
    """
    Calculate dry solids throughput, polymer demand, chemical cost per dry tonne,
    and make-down tank capacity for mechanical sludge dewatering.

    Parameters
    ----------
    sludge_flow_m3_day : float
        Wet feed sludge volumetric flow rate (m3/day).
    feed_solids_pct : float
        Feed sludge total dry solids concentration (% w/w, e.g. 3.0 for 3% DS).
    dose_kg_per_t_ds : float
        Polymer dosage in kg per metric tonne of dry solids (kg/t DS).
    dose_basis : {'supplied_product', 'active_polymer'}
        Explicit basis of dose_kg_per_t_ds.
    sludge_sg : float, default 1.02
        Feed sludge specific gravity (t/m3).
    active_fraction_pct : float, optional
        Confirmed active polymer fraction (% w/w) from supplier TDS/COA.
        Required to derive procurement mass when dose_basis == 'active_polymer'.
    unit_price_usd_per_t : float, optional
        Delivered polymer unit price in USD per metric tonne of supplied product.
    operating_hours_day : float, default 24.0
        Dewatering line operating hours per day (0, 24].
    operating_days_month : int, default 30
        Operating days per month (1..31).
    operating_days_year : int, default 365
        Operating days per year (1..366).
    solution_conc_pct : float, optional
        Make-down working solution concentration (% w/w, typical 0.1-0.5%).
        Uses the 1 kg/L dilute-solution planning approximation.
    batches_per_day : float, default 4.0
        Make-down tank batches prepared per operating day.
    tank_fill_factor : float, default 0.80
        Working liquid fill ratio of the make-down tank (0, 1].
    """
    _require_positive("sludge_flow_m3_day", sludge_flow_m3_day)
    _require_percent("feed_solids_pct", feed_solids_pct)
    _require_non_negative("dose_kg_per_t_ds", dose_kg_per_t_ds)
    _require_positive("sludge_sg", sludge_sg)

    if dose_basis not in VALID_DOSE_BASES:
        raise ValueError(f"dose_basis must be one of {VALID_DOSE_BASES} (got {dose_basis!r}).")

    if active_fraction_pct is not None:
        _require_percent("active_fraction_pct", active_fraction_pct)
    if unit_price_usd_per_t is not None:
        _require_non_negative("unit_price_usd_per_t", unit_price_usd_per_t)
    if not math.isfinite(operating_hours_day) or operating_hours_day <= 0 or operating_hours_day > 24:
        raise ValueError("operating_hours_day must be in (0, 24].")
    _require_int_range("operating_days_month", operating_days_month, 1, 31)
    _require_int_range("operating_days_year", operating_days_year, 1, 366)

    if solution_conc_pct is not None:
        _require_percent("solution_conc_pct", solution_conc_pct)
        if solution_conc_pct > 5.0:
            raise ValueError(
                "solution_conc_pct must be <= 5.0% w/w for the 1 kg/L dilute-solution approximation "
                f"(typical working range: 0.1-0.5% w/w; got {solution_conc_pct})."
            )
        _require_positive("batches_per_day", batches_per_day)
        if not math.isfinite(tank_fill_factor) or tank_fill_factor <= 0 or tank_fill_factor > 1:
            raise ValueError("tank_fill_factor must be in (0, 1].")

    wet_sludge_t_day = sludge_flow_m3_day * sludge_sg
    dry_solids_t_day = wet_sludge_t_day * (feed_solids_pct / 100.0)
    dry_solids_kg_hour = (dry_solids_t_day * 1000.0) / operating_hours_day

    if dose_basis == "supplied_product":
        supplied_kg_per_t_ds: Optional[float] = dose_kg_per_t_ds
        active_kg_per_t_ds: Optional[float] = (
            dose_kg_per_t_ds * (active_fraction_pct / 100.0)
            if active_fraction_pct is not None
            else None
        )
    else:
        active_kg_per_t_ds = dose_kg_per_t_ds
        supplied_kg_per_t_ds = (
            dose_kg_per_t_ds / (active_fraction_pct / 100.0)
            if active_fraction_pct is not None
            else None
        )

    supplied_kg_day = (
        dry_solids_t_day * supplied_kg_per_t_ds if supplied_kg_per_t_ds is not None else None
    )
    supplied_kg_month = (
        supplied_kg_day * operating_days_month if supplied_kg_day is not None else None
    )
    supplied_t_year = (
        (supplied_kg_day * operating_days_year) / 1000.0 if supplied_kg_day is not None else None
    )
    active_kg_day = (
        dry_solids_t_day * active_kg_per_t_ds if active_kg_per_t_ds is not None else None
    )

    cost_usd_per_t_ds = (
        supplied_kg_per_t_ds * (unit_price_usd_per_t / 1000.0)
        if supplied_kg_per_t_ds is not None and unit_price_usd_per_t is not None
        else None
    )
    cost_usd_per_day = (
        cost_usd_per_t_ds * dry_solids_t_day if cost_usd_per_t_ds is not None else None
    )
    cost_usd_per_month = (
        cost_usd_per_day * operating_days_month if cost_usd_per_day is not None else None
    )
    active_normalized_price_usd_per_t = (
        unit_price_usd_per_t / (active_fraction_pct / 100.0)
        if unit_price_usd_per_t is not None and active_fraction_pct is not None
        else None
    )

    solution_m3_day: Optional[float] = None
    solution_feed_l_hour: Optional[float] = None
    batch_working_tank_m3: Optional[float] = None
    gross_tank_volume_m3: Optional[float] = None
    if solution_conc_pct is not None and supplied_kg_day is not None:
        # At dilute concentrations (0.1-0.5% w/w), 1% w/w ~= 10 kg polymer per m3 solution.
        solution_m3_day = supplied_kg_day / (solution_conc_pct * 10.0)
        solution_feed_l_hour = (solution_m3_day * 1000.0) / operating_hours_day
        batch_working_tank_m3 = solution_m3_day / batches_per_day
        gross_tank_volume_m3 = batch_working_tank_m3 / tank_fill_factor

    return DewateringEconomicsResult(
        wet_sludge_t_day=wet_sludge_t_day,
        dry_solids_t_day=dry_solids_t_day,
        dry_solids_kg_hour=dry_solids_kg_hour,
        dose_basis=dose_basis,
        dose_kg_per_t_ds=dose_kg_per_t_ds,
        active_fraction_pct=active_fraction_pct,
        supplied_kg_per_t_ds=supplied_kg_per_t_ds,
        active_kg_per_t_ds=active_kg_per_t_ds,
        supplied_kg_day=supplied_kg_day,
        supplied_kg_month=supplied_kg_month,
        supplied_t_year=supplied_t_year,
        active_kg_day=active_kg_day,
        cost_usd_per_t_ds=cost_usd_per_t_ds,
        cost_usd_per_day=cost_usd_per_day,
        cost_usd_per_month=cost_usd_per_month,
        active_normalized_price_usd_per_t=active_normalized_price_usd_per_t,
        solution_m3_day=solution_m3_day,
        solution_feed_l_hour=solution_feed_l_hour,
        batch_working_tank_m3=batch_working_tank_m3,
        gross_tank_volume_m3=gross_tank_volume_m3,
    )


def calculate_solids_capture_mass_balance(
    feed_flow_m3_day: float,
    feed_solids_pct: float,
    cake_solids_pct: float,
    centrate_solids_pct: float,
    *,
    sludge_sg: float = 1.02,
    target_cake_solids_pct: Optional[float] = None,
    hauling_cost_usd_per_wet_t: Optional[float] = None,
    operating_days_year: int = 365,
) -> SolidsCaptureResult:
    """
    Compute dewatering solids capture efficiency and full mass balance using the
    three-solids equation:

        R = [ Ck * (Cf - Cs) ] / [ Cf * (Ck - Cs) ]

    where Cf = feed solids, Ck = cake solids, Cs = centrate/filtrate solids.
    Optionally evaluates wet-cake disposal tonnage reduction when improving cake dryness.
    """
    _require_positive("feed_flow_m3_day", feed_flow_m3_day)
    _require_positive("sludge_sg", sludge_sg)
    _require_percent("feed_solids_pct", feed_solids_pct)
    _require_percent("cake_solids_pct", cake_solids_pct)
    _require_percent("centrate_solids_pct", centrate_solids_pct, allow_zero=True)

    if centrate_solids_pct >= feed_solids_pct:
        raise ValueError(
            "centrate_solids_pct must be strictly less than feed_solids_pct for positive dewatering."
        )
    if cake_solids_pct <= feed_solids_pct:
        raise ValueError(
            "cake_solids_pct must be strictly greater than feed_solids_pct for dewatering."
        )
    _require_int_range("operating_days_year", operating_days_year, 1, 366)
    if target_cake_solids_pct is not None:
        _require_percent("target_cake_solids_pct", target_cake_solids_pct)
        if target_cake_solids_pct <= feed_solids_pct:
            raise ValueError("target_cake_solids_pct must be greater than feed_solids_pct.")
    if hauling_cost_usd_per_wet_t is not None:
        _require_non_negative("hauling_cost_usd_per_wet_t", hauling_cost_usd_per_wet_t)

    cf = feed_solids_pct / 100.0
    ck = cake_solids_pct / 100.0
    cs = centrate_solids_pct / 100.0

    capture_fraction = (ck * (cf - cs)) / (cf * (ck - cs))
    feed_wet_t_day = feed_flow_m3_day * sludge_sg
    feed_dry_solids_t_day = feed_wet_t_day * cf

    cake_dry_solids_t_day = feed_dry_solids_t_day * capture_fraction
    cake_wet_t_day = cake_dry_solids_t_day / ck
    centrate_wet_t_day = feed_wet_t_day - cake_wet_t_day
    centrate_dry_solids_t_day = centrate_wet_t_day * cs

    closure_error = abs(feed_dry_solids_t_day - (cake_dry_solids_t_day + centrate_dry_solids_t_day))

    target_cake_wet_t_day: Optional[float] = None
    daily_reduction: Optional[float] = None
    annual_reduction: Optional[float] = None
    annual_hauling_savings: Optional[float] = None
    if target_cake_solids_pct is not None:
        # Hold captured dry solids constant to isolate cake-dryness impact on wet cake hauling.
        target_cake_wet_t_day = cake_dry_solids_t_day / (target_cake_solids_pct / 100.0)
        daily_reduction = cake_wet_t_day - target_cake_wet_t_day
        annual_reduction = daily_reduction * operating_days_year
        if hauling_cost_usd_per_wet_t is not None:
            annual_hauling_savings = annual_reduction * hauling_cost_usd_per_wet_t

    return SolidsCaptureResult(
        feed_wet_t_day=feed_wet_t_day,
        feed_dry_solids_t_day=feed_dry_solids_t_day,
        solids_capture_pct=capture_fraction * 100.0,
        cake_dry_solids_t_day=cake_dry_solids_t_day,
        cake_wet_t_day=cake_wet_t_day,
        centrate_wet_t_day=centrate_wet_t_day,
        centrate_dry_solids_t_day=centrate_dry_solids_t_day,
        mass_balance_closure_error_t_day=closure_error,
        target_cake_solids_pct=target_cake_solids_pct,
        target_cake_wet_t_day=target_cake_wet_t_day,
        daily_wet_cake_reduction_t_day=daily_reduction,
        annual_wet_cake_reduction_t_year=annual_reduction,
        annual_hauling_savings_usd=annual_hauling_savings,
    )


def compare_powder_vs_emulsion(
    dry_solids_t_day: float,
    active_dose_kg_per_t_ds: float,
    powder_price_usd_per_t: float,
    emulsion_price_usd_per_t: float,
    *,
    powder_active_pct: float = 90.0,
    emulsion_active_pct: float = 40.0,
    operating_days_year: int = 365,
) -> FormComparisonResult:
    """
    Normalize dry powder PAM (typically >=90% solid baseline) vs. inverse emulsion PAM
    (typically 25-50% active polymer) on an equal active-polymer-fed basis.
    """
    _require_positive("dry_solids_t_day", dry_solids_t_day)
    _require_positive("active_dose_kg_per_t_ds", active_dose_kg_per_t_ds)
    _require_positive("powder_price_usd_per_t", powder_price_usd_per_t)
    _require_positive("emulsion_price_usd_per_t", emulsion_price_usd_per_t)
    _require_percent("powder_active_pct", powder_active_pct)
    _require_percent("emulsion_active_pct", emulsion_active_pct)
    _require_int_range("operating_days_year", operating_days_year, 1, 366)

    annual_active_t = (dry_solids_t_day * active_dose_kg_per_t_ds * operating_days_year) / 1000.0
    powder_supplied_t_year = annual_active_t / (powder_active_pct / 100.0)
    emulsion_supplied_t_year = annual_active_t / (emulsion_active_pct / 100.0)

    powder_active_usd_per_t = powder_price_usd_per_t / (powder_active_pct / 100.0)
    emulsion_active_usd_per_t = emulsion_price_usd_per_t / (emulsion_active_pct / 100.0)

    powder_annual_spend_usd = powder_supplied_t_year * powder_price_usd_per_t
    emulsion_annual_spend_usd = emulsion_supplied_t_year * emulsion_price_usd_per_t

    delta = abs(emulsion_annual_spend_usd - powder_annual_spend_usd)
    if abs(emulsion_annual_spend_usd - powder_annual_spend_usd) < 1e-6:
        lower_cost_form = "equal"
    elif powder_annual_spend_usd < emulsion_annual_spend_usd:
        lower_cost_form = "dry_powder"
    else:
        lower_cost_form = "inverse_emulsion"

    return FormComparisonResult(
        dry_solids_t_day=dry_solids_t_day,
        active_dose_kg_per_t_ds=active_dose_kg_per_t_ds,
        operating_days_year=operating_days_year,
        powder_active_pct=powder_active_pct,
        powder_price_usd_per_t=powder_price_usd_per_t,
        powder_active_usd_per_t=powder_active_usd_per_t,
        powder_supplied_t_year=powder_supplied_t_year,
        powder_annual_spend_usd=powder_annual_spend_usd,
        emulsion_active_pct=emulsion_active_pct,
        emulsion_price_usd_per_t=emulsion_price_usd_per_t,
        emulsion_active_usd_per_t=emulsion_active_usd_per_t,
        emulsion_supplied_t_year=emulsion_supplied_t_year,
        emulsion_annual_spend_usd=emulsion_annual_spend_usd,
        lower_cost_form=lower_cost_form,
        annual_chemical_delta_usd=delta,
        emulsion_to_powder_mass_ratio=powder_active_pct / emulsion_active_pct,
    )


def _fmt(val: Optional[float], decimals: int = 2, suffix: str = "") -> str:
    if val is None:
        return "N/A (provide --active-pct to derive)"
    return f"{val:,.{decimals}f}{suffix}"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sludge_dewatering_economics.py",
        description=(
            "Sludge dewatering polymer cost, centrifuge solids-capture mass balance, "
            "and dry-powder vs. emulsion active-polymer normalization CLI."
        ),
    )
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_cost = sub.add_parser("cost", help="Calculate polymer demand, USD/t DS cost, and tank sizing.")
    p_cost.add_argument("--flow", type=float, required=True, help="Wet sludge flow (m3/day).")
    p_cost.add_argument("--feed-solids", type=float, required=True, help="Feed solids (%% w/w).")
    p_cost.add_argument("--dose", type=float, required=True, help="Polymer dose (kg/t DS).")
    p_cost.add_argument(
        "--dose-basis",
        choices=VALID_DOSE_BASES,
        required=True,
        help="Explicit dose basis: supplied_product or active_polymer.",
    )
    p_cost.add_argument("--sg", type=float, default=1.02, help="Sludge specific gravity (default: 1.02).")
    p_cost.add_argument("--active-pct", type=float, default=None, help="Confirmed active polymer (%% w/w).")
    p_cost.add_argument("--price", type=float, default=None, help="Delivered unit price (USD/t supplied).")
    p_cost.add_argument("--hours", type=float, default=24.0, help="Operating hours/day (default: 24).")
    p_cost.add_argument("--days-month", type=int, default=30, help="Operating days/month (default: 30).")
    p_cost.add_argument("--days-year", type=int, default=365, help="Operating days/year (default: 365).")
    p_cost.add_argument("--solution-conc", type=float, default=None, help="Make-down solution conc (%% w/w, <= 5.0).")
    p_cost.add_argument("--batches-day", type=float, default=4.0, help="Batches prepared per day (default: 4).")
    p_cost.add_argument("--fill-factor", type=float, default=0.80, help="Tank fill factor (default: 0.80).")

    p_cap = sub.add_parser("capture", help="Run three-solids capture mass balance and cake hauling delta.")
    p_cap.add_argument("--flow", type=float, required=True, help="Wet sludge flow (m3/day).")
    p_cap.add_argument("--feed-solids", type=float, required=True, help="Feed solids Cf (%% w/w).")
    p_cap.add_argument("--cake-solids", type=float, required=True, help="Cake solids Ck (%% w/w).")
    p_cap.add_argument("--centrate-solids", type=float, required=True, help="Centrate/filtrate solids Cs (%% w/w).")
    p_cap.add_argument("--sg", type=float, default=1.02, help="Sludge specific gravity (default: 1.02).")
    p_cap.add_argument("--target-cake", type=float, default=None, help="Target cake solids (%% w/w) for hauling delta.")
    p_cap.add_argument("--hauling-cost", type=float, default=None, help="Wet cake disposal cost (USD/wet t).")
    p_cap.add_argument("--days-year", type=int, default=365, help="Operating days/year (default: 365).")

    p_cmp = sub.add_parser("compare-forms", help="Compare dry powder vs. inverse emulsion on active polymer basis.")
    p_cmp.add_argument("--ds-t-day", type=float, required=True, help="Dry solids load (t DS/day).")
    p_cmp.add_argument("--active-dose", type=float, required=True, help="Active polymer dose (kg active/t DS).")
    p_cmp.add_argument("--powder-price", type=float, required=True, help="Dry powder price (USD/t delivered).")
    p_cmp.add_argument("--emulsion-price", type=float, required=True, help="Inverse emulsion price (USD/t delivered).")
    p_cmp.add_argument("--powder-active", type=float, default=90.0, help="Dry powder active %% (default: 90).")
    p_cmp.add_argument("--emulsion-active", type=float, default=40.0, help="Emulsion active %% (default: 40).")
    p_cmp.add_argument("--days-year", type=int, default=365, help="Operating days/year (default: 365).")

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "cost":
            res = calculate_dewatering_economics(
                sludge_flow_m3_day=args.flow,
                feed_solids_pct=args.feed_solids,
                dose_kg_per_t_ds=args.dose,
                dose_basis=args.dose_basis,
                sludge_sg=args.sg,
                active_fraction_pct=args.active_pct,
                unit_price_usd_per_t=args.price,
                operating_hours_day=args.hours,
                operating_days_month=args.days_month,
                operating_days_year=args.days_year,
                solution_conc_pct=args.solution_conc,
                batches_per_day=args.batches_day,
                tank_fill_factor=args.fill_factor,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
                return 0

            print("=== Sludge Dewatering Polymer Economics ===")
            print(f"Wet sludge load:               {res.wet_sludge_t_day:,.2f} t/day")
            print(f"Dry solids load:               {res.dry_solids_t_day:,.3f} t DS/day ({res.dry_solids_kg_hour:,.1f} kg DS/h)")
            print(f"Dose basis:                    {res.dose_basis} ({res.dose_kg_per_t_ds:,.2f} kg/t DS)")
            print(f"Supplied product demand:       {_fmt(res.supplied_kg_day, 2, ' kg/day')} | {_fmt(res.supplied_kg_month, 1, ' kg/month')} | {_fmt(res.supplied_t_year, 2, ' t/year')}")
            print(f"Active polymer fed:            {_fmt(res.active_kg_day, 2, ' kg/day')}")
            if args.price is not None:
                print(f"Polymer cost per dry tonne:    {_fmt(res.cost_usd_per_t_ds, 2, ' USD/t DS')} ({_fmt(res.cost_usd_per_month, 2, ' USD/month')})")
                print(f"Active-normalized unit price:  {_fmt(res.active_normalized_price_usd_per_t, 2, ' USD/t active')}")
            if args.solution_conc is not None:
                print(f"Working solution demand:       {_fmt(res.solution_m3_day, 2, ' m3/day')} ({_fmt(res.solution_feed_l_hour, 1, ' L/h')})")
                print(f"Make-down tank gross volume:   {_fmt(res.gross_tank_volume_m3, 2, ' m3')} (working {_fmt(res.batch_working_tank_m3, 2, ' m3/batch')})")
            print("\nWeb calculator: https://chinapolyacrylamide.com/tools/sludge-dewatering-polymer-cost-calculator")
            return 0

        if args.command == "capture":
            res = calculate_solids_capture_mass_balance(
                feed_flow_m3_day=args.flow,
                feed_solids_pct=args.feed_solids,
                cake_solids_pct=args.cake_solids,
                centrate_solids_pct=args.centrate_solids,
                sludge_sg=args.sg,
                target_cake_solids_pct=args.target_cake,
                hauling_cost_usd_per_wet_t=args.hauling_cost,
                operating_days_year=args.days_year,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
                return 0

            print("=== Centrifuge / Belt-Press Solids Capture Mass Balance ===")
            print(f"Feed dry solids:               {res.feed_dry_solids_t_day:,.3f} t DS/day")
            print(f"Solids capture efficiency (R): {res.solids_capture_pct:,.2f}%")
            print(f"Wet cake output:               {res.cake_wet_t_day:,.2f} t/day ({res.cake_dry_solids_t_day:,.3f} t DS/day)")
            print(f"Centrate/filtrate flow:        {res.centrate_wet_t_day:,.2f} t/day ({res.centrate_dry_solids_t_day:,.3f} t DS/day lost)")
            if res.target_cake_wet_t_day is not None:
                print(f"Wet cake at {res.target_cake_solids_pct:.1f}% target:     {res.target_cake_wet_t_day:,.2f} t/day (delta {res.daily_wet_cake_reduction_t_day:+,.2f} t/day, {res.annual_wet_cake_reduction_t_year:+,.1f} t/year)")
                if res.annual_hauling_savings_usd is not None:
                    print(f"Annual hauling delta:          ${res.annual_hauling_savings_usd:+,.2f}/year")
            print("\nMass-balance guide: https://chinapolyacrylamide.com/blog/sludge-centrifuge-solids-capture-mass-balance")
            return 0

        if args.command == "compare-forms":
            res = compare_powder_vs_emulsion(
                dry_solids_t_day=args.ds_t_day,
                active_dose_kg_per_t_ds=args.active_dose,
                powder_price_usd_per_t=args.powder_price,
                emulsion_price_usd_per_t=args.emulsion_price,
                powder_active_pct=args.powder_active,
                emulsion_active_pct=args.emulsion_active,
                operating_days_year=args.days_year,
            )
            if args.json:
                print(json.dumps(asdict(res), indent=2))
                return 0

            print("=== Dry Powder vs. Inverse Emulsion Active-Polymer Comparison ===")
            print(f"Dry powder ({res.powder_active_pct:.0f}% active):     ${res.powder_active_usd_per_t:,.2f}/t active | {res.powder_supplied_t_year:,.2f} t/yr | ${res.powder_annual_spend_usd:,.2f}/yr")
            print(f"Emulsion   ({res.emulsion_active_pct:.0f}% active):     ${res.emulsion_active_usd_per_t:,.2f}/t active | {res.emulsion_supplied_t_year:,.2f} t/yr | ${res.emulsion_annual_spend_usd:,.2f}/yr")
            print(f"Lower chemical spend form:     {res.lower_cost_form} (delta ${res.annual_chemical_delta_usd:,.2f}/yr)")
            print(f"Emulsion-to-powder mass ratio: {res.emulsion_to_powder_mass_ratio:.2f}x delivered tonnage")
            print("\nCPAM bulk guide: https://chinapolyacrylamide.com/blog/cationic-polyacrylamide-cpam-bulk-wholesale")
            return 0

    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
