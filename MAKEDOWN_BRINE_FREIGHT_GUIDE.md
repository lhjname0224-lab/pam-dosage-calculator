# PAM Make-Down Tank, Make-Up Water Hardness & Export Container Load Module (`pam_makedown_and_freight_planner.py`)

A zero-dependency Python 3 module and CLI for water-treatment engineers, drilling and piling fluid technicians, and industrial chemical buyers planning polyacrylamide (PAM) and linear sodium polyacrylate (PAAS) make-down units, make-up water pre-softening, and containerized export shipments.

## What This Module Solves

1. **Batch & Continuous Make-Down Tank Sizing (`makedown`)**: Calculates daily solution demand (`kg/day` and `L/h` on a `1 kg/L` planning density), water per batch, minimum nominal batch tank capacity (`L` and `m3`), continuous 3-chamber hydration unit volume for your target aging residence time (`45–60 min` standard for dry powder), and inline post-dilution water flow.
2. **Make-Up Water Hardness & Stoichiometric Soda Ash Pre-Softening (`brine-check`)**: Converts `Ca2+` and `Mg2+` (`mg/L`) into hardness as `CaCO3`, computes stoichiometric soda ash (`Na2CO3`) needed to precipitate excess `Ca2+` before polymer hydration, separates chemical divalent-ion coil collapse from mechanical fisheye dispersion, and flags alkaline ester hydrolysis risk for cationic PAM at `pH >= 9.0`.
3. **Whole-Bag, Pallet & Export Container Load Planning (`freight`)**: Rounds net orders to whole bags and whole pallets, evaluates weight versus pallet floor-space limits against your forwarder-verified cargo payload, allocates ocean freight (`USD / metric tonne`), and preserves the SOLAS Verified Gross Mass (VGM) boundary.

> **Engineering Guardrail**: Container cargo payload (`--cargo-payload-kg`) and pallets per container (`--pallets-per-container`) have no universal hardcoded defaults—always supply forwarder-confirmed figures for your route. Likewise, emulsion active polymer (`--active-pct`) is computed only when confirmed from your product TDS/COA.

---

## Quick CLI Examples

### 1. Make-Down Tank Sizing & Inline Post-Dilution

```bash
python3 pam_makedown_and_freight_planner.py makedown \
  --polymer-kg-day 20 \
  --solution-conc 0.2 \
  --batches-day 2 \
  --fill-factor 80 \
  --aging-min 60 \
  --post-dilution-ratio 9 \
  --form powder \
  --active-pct 90
```

You can also calculate daily demand directly from plant flow (`--flow-m3-day`) and dose (`--dose-mg-l`) instead of passing `--polymer-kg-day`.

### 2. Drilling / Bentonite Make-Up Water Hardness & Soda Ash Check

```bash
python3 pam_makedown_and_freight_planner.py brine-check \
  --ca 500 \
  --mg 120 \
  --tds 4500 \
  --ph 7.4 \
  --ionic-type phpa \
  --target-ca 100 \
  --soda-ash-purity 99.2
```

### 3. Export Container Load & Ocean Freight Allocation

```bash
python3 pam_makedown_and_freight_planner.py freight \
  --order-kg 25000 \
  --bag-kg 25 \
  --bags-per-pallet 40 \
  --pallets-per-container 20 \
  --cargo-payload-kg 24000 \
  --container-type 20GP \
  --incoterm CIF \
  --destination "Port Klang, Malaysia" \
  --ocean-freight-usd 1200
```

Add `--json` right after `pam_makedown_and_freight_planner.py` to output structured JSON for ERP, RFQ briefs, or SCADA spreadsheets.

---

## Core Governing Equations

- **Batch Make-Down**: `solution_kg_day = polymer_kg_day / (conc_pct / 100)`, `water_kg_batch = solution_kg_batch - polymer_kg_batch`, `nominal_tank_L = (solution_kg_batch / 1.0) / (fill_factor_pct / 100)`
- **Continuous Aging Volume**: `continuous_nominal_L = (solution_L_hour * (aging_min / 60)) / (fill_factor_pct / 100)`
- **Water Hardness (IUPAC Molar Weights)**: `Hardness_as_CaCO3 (mg/L) = 2.4973 * Ca2+ + 4.1180 * Mg2+`
- **Calcium Pre-Softening Stoichiometry**: `Ca2+ + CO3^2- -> CaCO3(s)` requires `2.6446 mg/L` pure `Na2CO3` per `1 mg/L Ca2+` precipitated (`Mg2+` requires elevated pH via caustic soda or lime to precipitate as `Mg(OH)2`)
- **Container Constraints**: `Bags = ceil(order_kg / bag_kg)`, `Pallets = ceil(Bags / bags_per_pallet)`, `Containers = max(ceil(packaged_kg / payload_kg), ceil(Pallets / pallets_per_container))`

---

## Interactive Web Calculators & Deep Technical References

Use the browser-based calculators or review application-specific polymer selection guides published by **ChinaPAM (Henan Jinghua New Material Technology Co., Ltd.)** — producing polyacrylamide since 2009 (`100,000 tons/year`, ISO 9001 / ISO 14001 / ISO 45001):

- **Interactive Engineering Calculators**
  - [PAM Solution Preparation and Tank Capacity Calculator](https://chinapolyacrylamide.com/tools/pam-solution-preparation-tank-calculator)
  - [PAM Container Load and Freight Inquiry Calculator](https://chinapolyacrylamide.com/tools/pam-container-load-freight-inquiry-calculator)
  - [PAM Selector](https://chinapolyacrylamide.com/tools/pam-selector)
- **Polymer Chemistry & Field Selection Guides**
  - [Anionic vs Cationic Polyacrylamide: Engineering Selection Guide (APAM vs CPAM)](https://chinapolyacrylamide.com/blog/anionic-vs-cationic-polyacrylamide)
  - [Drilling Fluid Additives & PHPA Polymer Selection Guide](https://chinapolyacrylamide.com/blog/drilling-fluid-additives-phpa-polymer-guide)
  - [Sodium Polyacrylate for Bentonite & Slurry Rheology Guide](https://chinapolyacrylamide.com/blog/sodium-polyacrylate-for-bentonite-slurry-guide)
- **Factory-Direct Product & Brand-Equivalent References (Jar-Test Basis)**
  - [Anionic Polyacrylamide Manufacturer China for Water Treatment and Mining](https://chinapolyacrylamide.com/products/anionic-polyacrylamide)
  - [Industrial Sodium Polyacrylate (PAAS) Powder](https://chinapolyacrylamide.com/products/specialty/sodium-polyacrylate)
  - [FLODRILL PAM 1040 Equivalent — High-Anionic PHPA Drilling Fluid Polymer](https://chinapolyacrylamide.com/products/brand-equivalents/flodrill-pam-1040-equivalent)
  - [FLOSET CE 111 GD Equivalent — Granular Civil Piling & Borehole PHPA Polymer](https://chinapolyacrylamide.com/products/brand-equivalents/floset-ce-111-gd-equivalent)
  - [NALCO, Optimer, Core Shell & Nalclear Equivalent Series — Industrial PAM Guide](https://chinapolyacrylamide.com/products/brand-equivalents/nalco-optimer-coreshell-series)
  - [Hyperfloc, Clarifloc, Drewfloc, Flonex & Mining PAM Equivalent Series](https://chinapolyacrylamide.com/products/brand-equivalents/hyperfloc-clarifloc-drewfloc-series)

---

## Free Lab Jar-Test Samples & Technical Support

Share your make-up water hardness, TDS, pH, and target equipment—Henan Jinghua's lab screens 2–3 matched grades and ships free `500 g–1 kg` jar-test samples directly from the factory (trial order MOQ `500 kg` for powder grades; every shipment includes a lot-matched COA verifying residual monomer `<=0.05%`, TDS, and SDS).

- **Email**: `info@chinapolyacrylamide.com`
- **Technical Desk / WhatsApp (Off-Page)**: `+86 176-1315-3157`
