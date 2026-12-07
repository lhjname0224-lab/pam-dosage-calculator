# Sludge Dewatering Polymer Economics & Solids Capture Module (`sludge_dewatering_economics.py`)

A zero-dependency Python 3 module and CLI for wastewater plant engineers, dewatering operators, and procurement teams evaluating cationic polyacrylamide (CPAM) performance on decanter centrifuges, belt filter presses, and screw presses.

## What This Module Solves

1. **Polymer Cost per Dry Tonne (`cost`)**: Converts wet sludge flow (`m3/day`), feed solids (`% w/w`), and sludge specific gravity into dry solids load (`t DS/day`), daily/monthly/annual polymer demand, `USD / t DS` chemical spend, and make-down tank sizing (`m3` gross volume at your target working concentration and fill factor).
2. **Three-Solids Capture Mass Balance (`capture`)**: Computes true solids capture efficiency (`R%`), wet cake output (`t/day`), centrate/filtrate solids loss (`t DS/day`), and the wet-cake hauling delta when improving cake dryness.
3. **Dry Powder vs. Inverse Emulsion Comparison (`compare-forms`)**: Normalizes delivered quotes on an equal active-polymer-fed basis (`USD / t active polymer`) so buyers never compare raw delivered tonnage between `>=90%` solid dry powder and `25–50%` active inverse emulsion.

> **Engineering Guardrail**: Dose basis (`supplied_product` vs. `active_polymer`) is always explicit. If you pass `--dose-basis active_polymer` without a confirmed `--active-pct` from your product TDS/COA, procurement tonnage and tank volume intentionally remain `None` rather than silently assuming a default.

---

## Quick CLI Examples

### 1. Polymer Demand, USD / t DS Cost & Make-Down Tank Size

```bash
python3 sludge_dewatering_economics.py cost \
  --flow 200 \
  --feed-solids 3.0 \
  --dose 6.0 \
  --dose-basis supplied_product \
  --active-pct 90 \
  --price 2400 \
  --solution-conc 0.2 \
  --batches-day 4 \
  --fill-factor 0.8
```

### 2. Decanter Centrifuge Solids Capture & Cake Hauling Delta

```bash
python3 sludge_dewatering_economics.py capture \
  --flow 150 \
  --feed-solids 3.2 \
  --cake-solids 20.0 \
  --centrate-solids 0.15 \
  --target-cake 23.0 \
  --hauling-cost 65
```

### 3. Dry Powder vs. Inverse Emulsion Active-Polymer Economics

```bash
python3 sludge_dewatering_economics.py compare-forms \
  --ds-t-day 6.0 \
  --active-dose 6.0 \
  --powder-price 2400 \
  --powder-active 90 \
  --emulsion-price 1550 \
  --emulsion-active 40
```

Add `--json` right after `sludge_dewatering_economics.py` to pipe structured JSON into plant spreadsheets or SCADA reports.

---

## Core Governing Equations

- **Dry Solids Load**: `DS (t/day) = Flow (m3/day) * SG (t/m3) * (Feed Solids % / 100)`
- **Three-Solids Capture Efficiency**: `R = [ Ck * (Cf - Cs) ] / [ Cf * (Ck - Cs) ] * 100%`
- **Active-Normalized Price**: `USD / t active = Delivered USD / t / (Active Polymer % / 100)`
- **Dilute Make-Down Volume** (`1 kg/L` planning approximation at `0.1–0.5% w/w`): `Solution (m3/day) = Supplied Polymer (kg/day) / (Solution Conc % * 10)`

---

## Interactive Web Calculators & Deep Technical References

Run the browser versions of these calculations or review grade-selection engineering guides maintained by **ChinaPAM (Henan Jinghua New Material Technology Co., Ltd.)** — producing polyacrylamide since 2009 (`100,000 tons/year`, ISO 9001 / ISO 14001 / ISO 45001):

- **Interactive Calculators**
  - [Sludge Dewatering Polymer Cost per Dry Ton Calculator](https://chinapolyacrylamide.com/tools/sludge-dewatering-polymer-cost-calculator)
  - [PAM Solution Preparation & Tank Capacity Calculator](https://chinapolyacrylamide.com/tools/pam-solution-preparation-tank-calculator)
  - [PAM Dosage & Monthly Consumption Calculator](https://chinapolyacrylamide.com/tools/pam-dosage-consumption-calculator)
- **Dewatering & Selection Guides**
  - [Sludge Centrifuge Solids Capture & Mass Balance Guide](https://chinapolyacrylamide.com/blog/sludge-centrifuge-solids-capture-mass-balance)
  - [Cationic Polyacrylamide (CPAM) for Sludge Dewatering](https://chinapolyacrylamide.com/blog/cationic-polyacrylamide-sludge-dewatering)
  - [Cationic Polyacrylamide (CPAM) Bulk Wholesale & Procurement Specs](https://chinapolyacrylamide.com/blog/cationic-polyacrylamide-cpam-bulk-wholesale)
  - [Municipal Wastewater Flocculant Selection Guide](https://chinapolyacrylamide.com/blog/municipal-wastewater-flocculant-selection-guide)
- **Product & Independent Jar-Test Equivalent References**
  - [Cationic Polyacrylamide (CPAM) Product Hub](https://chinapolyacrylamide.com/products/cationic-polyacrylamide)
  - [FLOPAM EM 640 HIB Functional Equivalent (Jar-Test Screening)](https://chinapolyacrylamide.com/products/brand-equivalents/flopam-em-640-hib-equivalent)
  - [Superfloc C-6260 Functional Equivalent (Jar-Test Screening)](https://chinapolyacrylamide.com/products/brand-equivalents/superfloc-c-6260-equivalent)

---

## Free Lab Jar-Test Samples & Technical Support

Need to verify polymer charge density (20–60% cationic) and molecular weight against your actual sludge feed before a full plant trial? Henan Jinghua ships free `500 g–1 kg` jar-test samples directly from the factory (trial order MOQ `500 kg` for powder grades; every lot ships with batch COA, TDS, and SDS).

- **Email**: `info@chinapolyacrylamide.com`
- **Technical Desk / WhatsApp (Off-Page)**: `+86 176-1315-3157`
