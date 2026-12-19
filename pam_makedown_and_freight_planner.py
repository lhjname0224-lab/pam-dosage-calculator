#!/usr/bin/env python3
"""
PAM Solution Make-Down, Make-Up Water Hardness & Export Container Load Planner.

Zero-dependency Python 3 engineering module and CLI maintained by ChinaPAM
(Henan Jinghua New Material Technology Co., Ltd.) for water-treatment engineers,
drilling/piling fluid technicians, and chemical procurement teams.

Subcommands:
  1. makedown    - Batch & continuous 3-chamber solution tank sizing, dilution
                   water demand, inline post-dilution concentration, and
                   low-shear pump guardrails.
  2. brine-check - Make-up water Ca2+/Mg2+ hardness (as CaCO3), stoichiometric
                   soda ash (Na2CO3) Ca2+ pre-softening estimate, and ionic
                   polymer water-chemistry screening (APAM/PHPA/PAAS/CPAM/NPAM).
  3. freight     - Whole-bag, pallet, and forwarder-verified container load
                   planning with optional freight-per-tonne allocation and
                   explicit SOLAS VGM boundary.

License: MIT
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from typing import List, Optional

# IUPAC standard molar masses (g/mol)
MW_CA = 40.078
MW_MG = 24.305
MW_CACO3 = 100.0869
MW_NA2CO3 = 105.9888

CA_TO_CACO3 = MW_CACO3 / MW_CA        # 2.4973027596...
MG_TO_CACO3 = MW_CACO3 / MW_MG        # 4.1179551533...
CA_TO_NA2CO3 = MW_NA2CO3 / MW_CA      # 2.6445631019...

VALID_FORMS = ("powder", "emulsion")
VALID_IONIC_TYPES = ("anionic", "phpa", "paas", "cationic", "nonionic")
VALID_CONTAINERS = ("20GP", "40HQ")
VALID_INCOTERMS = (
    "EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP",
    "FAS", "FOB", "CFR", "CIF", "Other",
)


def _require_finite(name: str, value: float) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    return float(value)


def _require_positive(name: str, value: float) -> float:
    val = _require_finite(name, value)
    if val <= 0:
        raise ValueError(f"{name} must be greater than 0.")
    return val


def _require_non_negative(name: str, value: float) -> float:
    val = _require_finite(name, value)
    if val < 0:
        raise ValueError(f"{name} must be >= 0.")
    return val


@dataclass(frozen=True)
class MakeDownResult:
    supplied_polymer_kg_day: float
    product_form: str
    active_pct: Optional[float]
    active_polymer_kg_day: Optional[float]
    solution_conc_pct: float
    batches_per_day: float
    fill_factor_pct: float
    aging_minutes: float
    post_dilution_ratio: float
    solution_kg_day: float
    water_kg_day: float
    approx_solution_l_day: float
    approx_solution_l_hour: float
    supplied_polymer_kg_batch: float
    solution_kg_batch: float
    water_kg_batch: float
    approx_solution_l_batch: float
    nominal_batch_tank_l: float
    continuous_net_volume_l: float
    continuous_nominal_tank_l: float
    post_dilution_water_l_hour: float
    injected_solution_l_hour: float
    injected_conc_pct: float
    engineering_notes: List[str]


def calculate_makedown(
    *,
    supplied_polymer_kg_day: Optional[float] = None,
    flow_m3_day: Optional[float] = None,
    dose_mg_l: Optional[float] = None,
    solution_conc_pct: float = 0.2,
    batches_per_day: float = 2.0,
    fill_factor_pct: float = 80.0,
    aging_minutes: float = 60.0,
    post_dilution_ratio: float = 0.0,
    product_form: str = "powder",
    active_pct: Optional[float] = None,
) -> MakeDownResult:
    """Size PAM batch and continuous make-down tanks on a 1 kg/L planning basis.

    Matches the exact equations of the ChinaPAM PAM Solution Preparation and
    Tank Capacity Calculator:
      c = concentration_pct / 100
      solution_kg_day = supplied_polymer_kg_day / c
      supplied_polymer_kg_batch = supplied_polymer_kg_day / batches_per_day
      solution_kg_batch = solution_kg_day / batches_per_day
      water_kg_batch = solution_kg_batch - supplied_polymer_kg_batch
      approx_solution_l_batch = solution_kg_batch / 1.0
      nominal_batch_tank_l = approx_solution_l_batch / (fill_factor_pct / 100)
    """
    form = product_form.strip().lower()
    if form not in VALID_FORMS:
        raise ValueError(f"product_form must be one of {VALID_FORMS}.")

    if supplied_polymer_kg_day is not None:
        polymer_day = _require_non_negative("supplied_polymer_kg_day", supplied_polymer_kg_day)
    elif flow_m3_day is not None and dose_mg_l is not None:
        flow = _require_non_negative("flow_m3_day", flow_m3_day)
        dose = _require_non_negative("dose_mg_l", dose_mg_l)
        # 1 mg/L = 1 g/m3 -> kg/day = flow_m3_day * dose_mg_l / 1000
        polymer_day = (flow * dose) / 1000.0
    else:
        raise ValueError(
            "Provide either supplied_polymer_kg_day OR both flow_m3_day and dose_mg_l."
        )

    conc = _require_positive("solution_conc_pct", solution_conc_pct)
    if conc > 100.0:
        raise ValueError("solution_conc_pct must be <= 100.")

    batches = _require_positive("batches_per_day", batches_per_day)
    fill_pct = _require_positive("fill_factor_pct", fill_factor_pct)
    if fill_pct > 100.0:
        raise ValueError("fill_factor_pct must be <= 100.")

    aging = _require_positive("aging_minutes", aging_minutes)
    post_ratio = _require_non_negative("post_dilution_ratio", post_dilution_ratio)

    active_val: Optional[float] = None
    active_kg_day: Optional[float] = None
    if active_pct is not None:
        active_val = _require_positive("active_pct", active_pct)
        if active_val > 100.0:
            raise ValueError("active_pct must be <= 100.")
        active_kg_day = polymer_day * (active_val / 100.0)
    elif form == "powder":
        # Dry PAM powder is >=90% solid; leave active_kg_day explicit only if supplied
        active_val = None
        active_kg_day = None

    c_frac = conc / 100.0
    fill_frac = fill_pct / 100.0

    solution_kg_day = polymer_day / c_frac
    water_kg_day = solution_kg_day - polymer_day
    approx_solution_l_day = solution_kg_day / 1.0
    approx_solution_l_hour = approx_solution_l_day / 24.0

    polymer_batch = polymer_day / batches
    solution_kg_batch = solution_kg_day / batches
    water_kg_batch = solution_kg_batch - polymer_batch
    approx_solution_l_batch = solution_kg_batch / 1.0
    nominal_batch_tank_l = approx_solution_l_batch / fill_frac

    continuous_net_l = approx_solution_l_hour * (aging / 60.0)
    continuous_nominal_tank_l = continuous_net_l / fill_frac

    post_water_l_h = approx_solution_l_hour * post_ratio
    injected_l_h = approx_solution_l_hour + post_water_l_h
    injected_conc_pct = conc / (1.0 + post_ratio)

    notes: List[str] = []
    if conc > 0.5:
        if form == "powder":
            notes.append(
                f"Target dry-powder concentration ({conc:.2f}% w/w) exceeds the typical "
                "0.1%-0.5% w/w industrial make-down band; high-MW grades (>12M Da) may "
                "gel or form fisheyes without an eductor wetting cone."
            )
        else:
            notes.append(
                f"Target emulsion solution concentration ({conc:.2f}% w/w supplied) exceeds "
                "the typical 0.1%-0.5% w/w dilute working band; confirm pump viscosity "
                "limits and inversion water mixing."
            )
    elif form == "powder" and conc < 0.05:
        notes.append(
            f"Target concentration ({conc:.3f}% w/w) is very dilute; verify tank "
            "footprint and keep batch holding time under 24 hours to prevent viscosity decay."
        )
    if form == "emulsion" and active_val is None:
        notes.append(
            "Emulsion concentration is calculated on a supplied-product (% w/w) basis. "
            "Pass --active-pct from your lot TDS/COA (typically 25%-50%) to compute active polymer kg/day."
        )

    if form == "powder" and aging < 45.0:
        notes.append(
            f"Aging residence time ({aging:.0f} min) is below the standard 45-60 min "
            "hydration window for dry PAM powder (extend to 60-90 min in water <10 C)."
        )

    notes.append(
        "Use low-shear positive-displacement transfer/dosing pumps (progressive cavity, "
        "diaphragm, or low-RPM lobe) and keep agitation gentle (typically 60-150 RPM); "
        "high-speed centrifugal pumps shear 12-20M Da polymer chains."
    )
    notes.append(
        "Never share un-flushed make-down tanks or dosing lines between APAM and CPAM; "
        "oppositely charged chains co-precipitate into insoluble gel."
    )

    return MakeDownResult(
        supplied_polymer_kg_day=round(polymer_day, 4),
        product_form=form,
        active_pct=active_val,
        active_polymer_kg_day=round(active_kg_day, 4) if active_kg_day is not None else None,
        solution_conc_pct=conc,
        batches_per_day=batches,
        fill_factor_pct=fill_pct,
        aging_minutes=aging,
        post_dilution_ratio=post_ratio,
        solution_kg_day=round(solution_kg_day, 3),
        water_kg_day=round(water_kg_day, 3),
        approx_solution_l_day=round(approx_solution_l_day, 3),
        approx_solution_l_hour=round(approx_solution_l_hour, 3),
        supplied_polymer_kg_batch=round(polymer_batch, 4),
        solution_kg_batch=round(solution_kg_batch, 3),
        water_kg_batch=round(water_kg_batch, 3),
        approx_solution_l_batch=round(approx_solution_l_batch, 3),
        nominal_batch_tank_l=round(nominal_batch_tank_l, 2),
        continuous_net_volume_l=round(continuous_net_l, 2),
        continuous_nominal_tank_l=round(continuous_nominal_tank_l, 2),
        post_dilution_water_l_hour=round(post_water_l_h, 3),
        injected_solution_l_hour=round(injected_l_h, 3),
        injected_conc_pct=round(injected_conc_pct, 5),
        engineering_notes=notes,
    )


@dataclass(frozen=True)
class BrineCheckResult:
    ionic_type: str
    ca_mg_l: float
    mg_mg_l: float
    tds_mg_l: float
    ph: float
    ca_hardness_caco3_mg_l: float
    mg_hardness_caco3_mg_l: float
    total_hardness_caco3_mg_l: float
    target_ca_mg_l: float
    ca_to_remove_mg_l: float
    soda_ash_purity_pct: float
    stoichiometric_na2co3_mg_l: float
    stoichiometric_na2co3_kg_per_m3: float
    risk_level: str
    diagnostics: List[str]


def evaluate_makeup_water(
    *,
    ca_mg_l: float,
    mg_mg_l: float,
    tds_mg_l: float,
    ph: float,
    ionic_type: str = "phpa",
    target_ca_mg_l: float = 100.0,
    soda_ash_purity_pct: float = 99.2,
) -> BrineCheckResult:
    """Evaluate make-up water hardness, stoichiometric soda ash Ca2+ softening,
    and polymer-chemistry risk flags.

    Stoichiometry:
      Ca2+ + CO3^2- -> CaCO3(s)
      1 mg/L Ca2+ = 2.4973 mg/L as CaCO3; requires 2.6446 mg/L pure Na2CO3.
      1 mg/L Mg2+ = 4.1180 mg/L as CaCO3 (Note: Mg2+ precipitates as Mg(OH)2
      at elevated pH via caustic/lime, NOT via soda ash alone).
    """
    itype = ionic_type.strip().lower()
    if itype not in VALID_IONIC_TYPES:
        raise ValueError(f"ionic_type must be one of {VALID_IONIC_TYPES}.")

    ca = _require_non_negative("ca_mg_l", ca_mg_l)
    mg = _require_non_negative("mg_mg_l", mg_mg_l)
    tds = _require_non_negative("tds_mg_l", tds_mg_l)
    ph_val = _require_finite("ph", ph)
    if ph_val < 0.0 or ph_val > 14.0:
        raise ValueError("ph must be between 0 and 14.")
    target_ca = _require_non_negative("target_ca_mg_l", target_ca_mg_l)
    purity = _require_positive("soda_ash_purity_pct", soda_ash_purity_pct)
    if purity > 100.0:
        raise ValueError("soda_ash_purity_pct must be <= 100.")

    ca_caco3 = ca * CA_TO_CACO3
    mg_caco3 = mg * MG_TO_CACO3
    total_caco3 = ca_caco3 + mg_caco3

    if itype in ("anionic", "phpa", "paas"):
        ca_remove = max(0.0, ca - target_ca)
        na2co3_mg_l = (ca_remove * CA_TO_NA2CO3) / (purity / 100.0)
        na2co3_kg_m3 = na2co3_mg_l / 1000.0
    else:
        ca_remove = 0.0
        na2co3_mg_l = 0.0
        na2co3_kg_m3 = 0.0

    diagnostics: List[str] = []
    risk = "LOW"

    def elevate(level: str) -> None:
        nonlocal risk
        order = {"LOW": 0, "MODERATE": 1, "HIGH": 2}
        if order[level] > order[risk]:
            risk = level

    if itype in ("anionic", "phpa", "paas"):
        if ca > 400.0 or total_caco3 > 1000.0:
            elevate("HIGH")
            diagnostics.append(
                f"High divalent-ion load (Ca2+={ca:.0f} mg/L, total hardness={total_caco3:.0f} mg/L as CaCO3): "
                "Ca2+/Mg2+ bridges carboxylate (-COO-) groups on anionic chains, causing polymer coil collapse "
                "and sharp viscosity loss (a chemical salinity effect distinct from mechanical fisheye clumping)."
            )
            if ca_remove > 0:
                diagnostics.append(
                    f"Pre-treat make-up water with ~{na2co3_kg_m3:.3f} kg/m3 soda ash (Na2CO3 at {purity:.1f}% purity) "
                    f"to bring Ca2+ toward {target_ca:.0f} mg/L BEFORE adding polymer, or switch to a lower-hydrolysis / "
                    "AMPS-modified salt-tolerant grade."
                )
        elif ca > 150.0 or total_caco3 > 350.0:
            elevate("MODERATE")
            diagnostics.append(
                f"Moderate divalent hardness (Ca2+={ca:.0f} mg/L, total={total_caco3:.0f} mg/L as CaCO3): "
                "expect measurable Brookfield viscosity reduction versus deionized water; screen candidate "
                "hydrolysis bands in actual site make-up water before finalizing dose."
            )
            if itype in ("phpa", "paas") and ca_remove > 0:
                diagnostics.append(
                    f"For bentonite/PHPA/PAAS mud systems, pre-softening Ca2+ down to <= {target_ca:.0f} mg/L "
                    f"requires ~{na2co3_kg_m3:.3f} kg/m3 Na2CO3 ({purity:.1f}% purity) prior to clay and polymer addition."
                )
        else:
            diagnostics.append(
                f"Low divalent hardness (total={total_caco3:.0f} mg/L as CaCO3): favorable for full anionic "
                "chain extension during hydration."
            )

        if mg > 100.0:
            elevate("MODERATE")
            diagnostics.append(
                f"Elevated Mg2+ ({mg:.0f} mg/L): soda ash precipitates Ca2+ as CaCO3 but does NOT remove Mg2+; "
                "Mg2+ requires elevated pH (caustic soda or lime) to precipitate as Mg(OH)2, or an AMPS-copolymer grade."
            )

        if tds > 10000.0:
            elevate("HIGH")
            diagnostics.append(
                f"High salinity (TDS={tds:.0f} mg/L): monovalent/divalent charge screening compresses hydrodynamic "
                "radius; screen high-salinity friction reducers or AMPS/ATBS-modified copolymers in site brine."
            )

        if ph_val < 5.5:
            elevate("MODERATE")
            diagnostics.append(
                f"Acidic pH ({ph_val:.1f}): protonation of carboxylate (-COO- -> -COOH) reduces effective anionic "
                "charge; consider nonionic PAM (NPAM) or pH adjustment to 6.5-8.5."
            )

    elif itype == "cationic":
        if ph_val >= 9.0:
            elevate("HIGH")
            diagnostics.append(
                f"High alkaline pH ({ph_val:.1f}): cationic ester-linked CPAM undergoes rapid alkaline hydrolysis, "
                "losing positive charge and dewatering efficiency. Buffer make-up water to pH 6.0-7.5 or pre-neutralize "
                "alkaline dye/lime streams before CPAM dosing."
            )
        elif ph_val > 8.0:
            elevate("MODERATE")
            diagnostics.append(
                f"Moderately alkaline pH ({ph_val:.1f}): limit CPAM stock solution holding time (<12-24 h) to avoid "
                "gradual ester hydrolysis and viscosity drift."
            )
        else:
            diagnostics.append(
                f"Water pH ({ph_val:.1f}) sits inside the stable window for CPAM hydration and cationic charge retention."
            )

        if tds > 15000.0:
            elevate("MODERATE")
            diagnostics.append(
                f"Elevated salinity (TDS={tds:.0f} mg/L): ionic screening narrows effective CPAM bridging radius; "
                "jar-test higher charge density (40%-60%) and verify inline post-dilution."
            )

    elif itype == "nonionic":
        diagnostics.append(
            f"Nonionic PAM (NPAM, <5% hydrolysis) tolerates elevated hardness ({total_caco3:.0f} mg/L as CaCO3) "
            f"and acidic streams (pH {ph_val:.1f}) far better than high-charge APAM because it lacks dense carboxylate "
            "bridging sites."
        )
        if ph_val > 10.5:
            elevate("MODERATE")
            diagnostics.append(
                f"Strongly alkaline pH ({ph_val:.1f}) slowly hydrolyzes amide groups in NPAM toward partial anionic character."
            )

    return BrineCheckResult(
        ionic_type=itype,
        ca_mg_l=round(ca, 2),
        mg_mg_l=round(mg, 2),
        tds_mg_l=round(tds, 2),
        ph=round(ph_val, 2),
        ca_hardness_caco3_mg_l=round(ca_caco3, 2),
        mg_hardness_caco3_mg_l=round(mg_caco3, 2),
        total_hardness_caco3_mg_l=round(total_caco3, 2),
        target_ca_mg_l=round(target_ca, 2),
        ca_to_remove_mg_l=round(ca_remove, 2),
        soda_ash_purity_pct=round(purity, 2),
        stoichiometric_na2co3_mg_l=round(na2co3_mg_l, 2),
        stoichiometric_na2co3_kg_per_m3=round(na2co3_kg_m3, 4),
        risk_level=risk,
        diagnostics=diagnostics,
    )


@dataclass(frozen=True)
class FreightPlanResult:
    requested_weight_kg: float
    bag_weight_kg: float
    bags_per_pallet: int
    pallets_per_container: int
    cargo_payload_kg: float
    container_type: str
    incoterm: str
    destination: str
    bag_count: int
    packaged_product_kg: float
    excess_vs_requested_kg: float
    pallet_count: int
    weight_based_container_count: int
    pallet_based_container_count: int
    container_count: int
    governing_constraint: str
    planning_weight_headroom_kg: float
    payload_utilization_pct: float
    ocean_freight_per_container_usd: Optional[float]
    total_ocean_freight_usd: Optional[float]
    allocated_freight_usd_per_tonne: Optional[float]
    vgm_notice: str


def calculate_freight_plan(
    *,
    order_weight_kg: float,
    bag_weight_kg: float = 25.0,
    bags_per_pallet: int = 40,
    pallets_per_container: int = 20,
    cargo_payload_kg: float,
    container_type: str = "20GP",
    incoterm: str = "FOB",
    destination: str = "",
    ocean_freight_per_container_usd: Optional[float] = None,
) -> FreightPlanResult:
    """Compute whole-bag, pallet, and container counts from forwarder-verified limits.

    Matches the exact equations of the ChinaPAM PAM Container Load and Freight
    Inquiry Calculator (cargo_payload_kg is required with no universal default).
    """
    order = _require_non_negative("order_weight_kg", order_weight_kg)
    bag_wt = _require_positive("bag_weight_kg", bag_weight_kg)
    if isinstance(bags_per_pallet, bool) or not isinstance(bags_per_pallet, int) or bags_per_pallet <= 0:
        raise ValueError("bags_per_pallet must be a positive integer.")
    if (
        isinstance(pallets_per_container, bool)
        or not isinstance(pallets_per_container, int)
        or pallets_per_container <= 0
    ):
        raise ValueError("pallets_per_container must be a positive integer.")
    payload = _require_positive("cargo_payload_kg", cargo_payload_kg)

    ctype = container_type.strip().upper()
    if ctype not in VALID_CONTAINERS:
        raise ValueError(f"container_type must be one of {VALID_CONTAINERS}.")

    term = incoterm.strip()
    if term not in VALID_INCOTERMS:
        raise ValueError(f"incoterm must be one of {VALID_INCOTERMS}.")

    if order > 0:
        bag_ratio = order / bag_wt
        bag_count = max(1, math.ceil(bag_ratio - 1e-12 * max(1.0, bag_ratio)))
    else:
        bag_count = 0
    packaged_kg = bag_count * bag_wt
    excess_kg = packaged_kg - order
    pallet_count = (bag_count + bags_per_pallet - 1) // bags_per_pallet if bag_count > 0 else 0

    if packaged_kg > 0:
        wt_ratio = packaged_kg / payload
        weight_containers = max(1, math.ceil(wt_ratio - 1e-12 * max(1.0, wt_ratio)))
    else:
        weight_containers = 0
    pallet_containers = (
        (pallet_count + pallets_per_container - 1) // pallets_per_container if pallet_count > 0 else 0
    )
    container_count = max(weight_containers, pallet_containers)

    if container_count == 0:
        governing = "none"
        headroom = 0.0
        utilization = 0.0
    else:
        if weight_containers > pallet_containers:
            governing = "weight"
        elif pallet_containers > weight_containers:
            governing = "pallet_floor_space"
        else:
            governing = "balanced_weight_and_pallets"
        headroom = container_count * payload - packaged_kg
        utilization = (packaged_kg / (container_count * payload)) * 100.0

    freight_unit: Optional[float] = None
    total_freight: Optional[float] = None
    freight_per_tonne: Optional[float] = None
    if ocean_freight_per_container_usd is not None:
        freight_unit = _require_non_negative(
            "ocean_freight_per_container_usd", ocean_freight_per_container_usd
        )
        total_freight = freight_unit * container_count
        if packaged_kg > 0:
            freight_per_tonne = total_freight / (packaged_kg / 1000.0)

    return FreightPlanResult(
        requested_weight_kg=round(order, 3),
        bag_weight_kg=round(bag_wt, 3),
        bags_per_pallet=bags_per_pallet,
        pallets_per_container=pallets_per_container,
        cargo_payload_kg=round(payload, 3),
        container_type=ctype,
        incoterm=term,
        destination=destination.strip(),
        bag_count=bag_count,
        packaged_product_kg=round(packaged_kg, 3),
        excess_vs_requested_kg=round(excess_kg, 3),
        pallet_count=pallet_count,
        weight_based_container_count=weight_containers,
        pallet_based_container_count=pallet_containers,
        container_count=container_count,
        governing_constraint=governing,
        planning_weight_headroom_kg=round(headroom, 3),
        payload_utilization_pct=round(utilization, 2),
        ocean_freight_per_container_usd=round(freight_unit, 2) if freight_unit is not None else None,
        total_ocean_freight_usd=round(total_freight, 2) if total_freight is not None else None,
        allocated_freight_usd_per_tonne=round(freight_per_tonne, 2) if freight_per_tonne is not None else None,
        vgm_notice=(
            "Net packaged product weight only. SOLAS Verified Gross Mass (VGM) must "
            "separately add pallets, dunnage/securing material, and container tare "
            "and be confirmed with your forwarder before vessel cut-off."
        ),
    )


def _print_makedown(res: MakeDownResult) -> None:
    print("=== PAM Solution Make-Down & Tank Sizing ===")
    print(f"Product form                 : {res.product_form}")
    print(f"Supplied polymer demand      : {res.supplied_polymer_kg_day:,.2f} kg/day")
    if res.active_polymer_kg_day is not None:
        print(f"Active polymer demand        : {res.active_polymer_kg_day:,.2f} kg/day ({res.active_pct:.1f}% active)")
    print(f"Working solution conc.       : {res.solution_conc_pct:.3f}% w/w")
    print(f"Total solution demand        : {res.solution_kg_day:,.1f} kg/day (~{res.approx_solution_l_day:,.1f} L/day, {res.approx_solution_l_hour:,.1f} L/h at 1 kg/L)")
    print(f"Make-up dilution water       : {res.water_kg_day:,.1f} kg/day")
    print("")
    print(f"Batch System ({res.batches_per_day:g} batches/day, {res.fill_factor_pct:g}% fill factor):")
    print(f"  Supplied polymer / batch   : {res.supplied_polymer_kg_batch:,.2f} kg")
    print(f"  Water / batch              : {res.water_kg_batch:,.1f} kg")
    print(f"  Solution / batch           : ~{res.approx_solution_l_batch:,.1f} L")
    print(f"  Minimum nominal batch tank : {res.nominal_batch_tank_l:,.1f} L ({res.nominal_batch_tank_l / 1000.0:.2f} m3)")
    print("")
    print(f"Continuous 3-Chamber Unit ({res.aging_minutes:g} min aging, {res.fill_factor_pct:g}% fill factor):")
    print(f"  Net hydration volume       : {res.continuous_net_volume_l:,.1f} L")
    print(f"  Minimum nominal unit vol.  : {res.continuous_nominal_tank_l:,.1f} L ({res.continuous_nominal_tank_l / 1000.0:.2f} m3)")
    if res.post_dilution_ratio > 0:
        print("")
        print(f"Inline Post-Dilution ({res.post_dilution_ratio:g}:1 water-to-stock):")
        print(f"  Post-dilution water flow   : {res.post_dilution_water_l_hour:,.1f} L/h")
        print(f"  Injected total flow        : {res.injected_solution_l_hour:,.1f} L/h")
        print(f"  Final injected conc.       : {res.injected_conc_pct:.4f}% w/w")
    print("")
    print("Engineering Notes:")
    for note in res.engineering_notes:
        print(f"  - {note}")


def _print_brine(res: BrineCheckResult) -> None:
    print("=== Make-Up Water Hardness & Polymer Chemistry Screening ===")
    print(f"Polymer ionic class          : {res.ionic_type.upper()}")
    print(f"Water chemistry              : Ca2+={res.ca_mg_l:g} mg/L | Mg2+={res.mg_mg_l:g} mg/L | TDS={res.tds_mg_l:g} mg/L | pH={res.ph:g}")
    print(f"Calcium hardness (as CaCO3)  : {res.ca_hardness_caco3_mg_l:,.1f} mg/L")
    print(f"Magnesium hardness (as CaCO3): {res.mg_hardness_caco3_mg_l:,.1f} mg/L")
    print(f"Total hardness (as CaCO3)    : {res.total_hardness_caco3_mg_l:,.1f} mg/L")
    print(f"Water-chemistry risk level   : {res.risk_level}")
    if res.ionic_type not in ("anionic", "phpa", "paas"):
        print("Stoichiometric Na2CO3 dose   : Not applicable for CPAM/NPAM (avoid alkaline soda ash dosing with cationic PAM)")
    elif res.ca_to_remove_mg_l > 0:
        print(
            f"Stoichiometric Na2CO3 dose   : {res.stoichiometric_na2co3_mg_l:,.1f} mg/L "
            f"({res.stoichiometric_na2co3_kg_per_m3:.4f} kg/m3 at {res.soda_ash_purity_pct:g}% purity) "
            f"to precipitate {res.ca_to_remove_mg_l:g} mg/L Ca2+ down to {res.target_ca_mg_l:g} mg/L"
        )
    else:
        print(f"Stoichiometric Na2CO3 dose   : 0 mg/L (Ca2+ already <= target {res.target_ca_mg_l:g} mg/L)")
    print("")
    print("Diagnostics:")
    for item in res.diagnostics:
        print(f"  - {item}")


def _print_freight(res: FreightPlanResult) -> None:
    print("=== PAM Export Container Load & Freight Plan ===")
    if res.destination:
        print(f"Route / Incoterm             : {res.incoterm} {res.destination}")
    else:
        print(f"Incoterm                     : {res.incoterm}")
    print(f"Requested product weight     : {res.requested_weight_kg:,.1f} kg")
    print(f"Whole bags required          : {res.bag_count:,} x {res.bag_weight_kg:g} kg")
    print(f"Packaged product weight      : {res.packaged_product_kg:,.1f} kg (+{res.excess_vs_requested_kg:,.1f} kg whole-bag rounding)")
    print(f"Pallets required             : {res.pallet_count:,} ({res.bags_per_pallet} bags/pallet)")
    print(f"Containers (weight limit)    : {res.weight_based_container_count} (at {res.cargo_payload_kg:,.0f} kg/container)")
    print(f"Containers (pallet limit)    : {res.pallet_based_container_count} (at {res.pallets_per_container} pallets/container)")
    print(f"Containers required          : {res.container_count} x {res.container_type} (governed by: {res.governing_constraint})")
    print(f"Planning weight headroom     : {res.planning_weight_headroom_kg:,.1f} kg ({res.payload_utilization_pct:.1f}% payload utilization)")
    if res.allocated_freight_usd_per_tonne is not None:
        print(
            f"Ocean freight allocation     : USD {res.total_ocean_freight_usd:,.2f} total "
            f"(USD {res.allocated_freight_usd_per_tonne:,.2f} / metric tonne packaged)"
        )
    print(f"VGM Boundary                 : {res.vgm_notice}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pam_makedown_and_freight_planner.py",
        description="PAM make-down tank sizing, make-up water hardness screening, and export container load planning.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_md = sub.add_parser("makedown", help="Size batch/continuous PAM make-down tanks and dilution flows.")
    p_md.add_argument("--polymer-kg-day", type=float, default=None, help="Daily supplied polymer demand (kg/day).")
    p_md.add_argument("--flow-m3-day", type=float, default=None, help="Water flow rate (m3/day), used with --dose-mg-l.")
    p_md.add_argument("--dose-mg-l", type=float, default=None, help="Supplied polymer dose (mg/L = g/m3), used with --flow-m3-day.")
    p_md.add_argument("--solution-conc", type=float, default=0.2, help="Working solution concentration (%% w/w, default 0.2).")
    p_md.add_argument("--batches-day", type=float, default=2.0, help="Make-down batches per day (default 2).")
    p_md.add_argument("--fill-factor", type=float, default=80.0, help="Usable tank fill factor (%%, default 80).")
    p_md.add_argument("--aging-min", type=float, default=60.0, help="Continuous hydration/aging residence time (min, default 60).")
    p_md.add_argument("--post-dilution-ratio", type=float, default=0.0, help="Optional inline post-dilution water-to-stock ratio (e.g. 10 for 10:1).")
    p_md.add_argument("--form", choices=VALID_FORMS, default="powder", help="Supplied product form (powder or emulsion).")
    p_md.add_argument("--active-pct", type=float, default=None, help="Confirmed active polymer %% from TDS/COA (optional).")

    p_br = sub.add_parser("brine-check", help="Evaluate make-up water Ca2+/Mg2+ hardness and soda ash pre-softening.")
    p_br.add_argument("--ca", type=float, required=True, help="Calcium ion Ca2+ concentration (mg/L).")
    p_br.add_argument("--mg", type=float, default=0.0, help="Magnesium ion Mg2+ concentration (mg/L).")
    p_br.add_argument("--tds", type=float, default=500.0, help="Total dissolved solids TDS (mg/L).")
    p_br.add_argument("--ph", type=float, default=7.2, help="Make-up water pH (0-14).")
    p_br.add_argument("--ionic-type", choices=VALID_IONIC_TYPES, default="phpa", help="Polymer class (anionic, phpa, paas, cationic, nonionic).")
    p_br.add_argument("--target-ca", type=float, default=100.0, help="Target residual Ca2+ after soda ash softening (mg/L, default 100).")
    p_br.add_argument("--soda-ash-purity", type=float, default=99.2, help="Commercial Na2CO3 purity (%%, default 99.2).")

    p_fr = sub.add_parser("freight", help="Plan bags, pallets, containers, and freight/tonne using forwarder-verified limits.")
    p_fr.add_argument("--order-kg", type=float, required=True, help="Requested net product weight (kg).")
    p_fr.add_argument("--bag-kg", type=float, default=25.0, help="Net product weight per bag (kg, default 25).")
    p_fr.add_argument("--bags-per-pallet", type=int, default=40, help="Whole bags per pallet (default 40).")
    p_fr.add_argument("--pallets-per-container", type=int, required=True, help="Forwarder-verified whole pallets per container.")
    p_fr.add_argument("--cargo-payload-kg", type=float, required=True, help="Forwarder-verified net cargo payload per container (kg; no universal default).")
    p_fr.add_argument("--container-type", choices=VALID_CONTAINERS, default="20GP", help="Container label (20GP or 40HQ).")
    p_fr.add_argument("--incoterm", choices=VALID_INCOTERMS, default="FOB", help="Incoterms 2020 code (default FOB).")
    p_fr.add_argument("--destination", type=str, default="", help="Destination port / named place.")
    p_fr.add_argument("--ocean-freight-usd", type=float, default=None, help="Optional ocean freight per container (USD) for USD/tonne allocation.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "makedown":
            result = calculate_makedown(
                supplied_polymer_kg_day=args.polymer_kg_day,
                flow_m3_day=args.flow_m3_day,
                dose_mg_l=args.dose_mg_l,
                solution_conc_pct=args.solution_conc,
                batches_per_day=args.batches_day,
                fill_factor_pct=args.fill_factor,
                aging_minutes=args.aging_min,
                post_dilution_ratio=args.post_dilution_ratio,
                product_form=args.form,
                active_pct=args.active_pct,
            )
            if args.json:
                print(json.dumps(asdict(result), indent=2))
            else:
                _print_makedown(result)
        elif args.command == "brine-check":
            result = evaluate_makeup_water(
                ca_mg_l=args.ca,
                mg_mg_l=args.mg,
                tds_mg_l=args.tds,
                ph=args.ph,
                ionic_type=args.ionic_type,
                target_ca_mg_l=args.target_ca,
                soda_ash_purity_pct=args.soda_ash_purity,
            )
            if args.json:
                print(json.dumps(asdict(result), indent=2))
            else:
                _print_brine(result)
        elif args.command == "freight":
            result = calculate_freight_plan(
                order_weight_kg=args.order_kg,
                bag_weight_kg=args.bag_kg,
                bags_per_pallet=args.bags_per_pallet,
                pallets_per_container=args.pallets_per_container,
                cargo_payload_kg=args.cargo_payload_kg,
                container_type=args.container_type,
                incoterm=args.incoterm,
                destination=args.destination,
                ocean_freight_per_container_usd=args.ocean_freight_usd,
            )
            if args.json:
                print(json.dumps(asdict(result), indent=2))
            else:
                _print_freight(result)
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
