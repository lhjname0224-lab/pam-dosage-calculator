# PAM Unit Conversion, Active-Solids Parity & Factory TDS Screening Module (`pam_unit_converter_and_tds_screener.py`)

A zero-dependency Python 3 module and CLI built for wastewater engineers, sludge dewatering operators, drilling-fluid specialists, paper mill wet-end teams, and chemical procurement buyers who need fast metric-to-US polymer unit conversions, dry-versus-emulsion active-solids parity, and factory Technical Data Sheet (TDS) baseline screening.

## What This Module Solves

1. **Concentration Unit Conversion & Water/Pit Mass (`concentration`)**: Converts polyacrylamide (PAM) concentrations across `ppm` (`mg/L`, `g/m3`), `% w/w` make-down stock, `kg/1,000 m3`, `kg/m3` (`g/L`), US waterworks `lb/MG`, and oilfield `lb/bbl` on a freshwater dilute basis (`SG ~ 1.0 kg/L`). Calculates active polymer mass, supplied product weight (`kg` and `lb`), 25 kg bag count, and equivalent `>=90.0%` dry granular PAM mass.
2. **Dry-Solids Dosage Conversion & Active-Polymer Bid Normalization (`dosage`)**: Converts `kg/t DS` (`g/kg`), US `lb/short ton` (`lb/dt`), mining `g/t ore`, and `% on dry solids`. Normalizes `30%–50%` liquid dispersion (LDP) or inverse emulsion programs against `>=90.0%` dry granular PAM at identical active polymer loading, with optional daily/monthly tonnage and `USD/t DS` cost-in-use parity when user-supplied prices are entered.
3. **Factory TDS Baseline & Water-Chemistry Screening (`tds-screen`)**: Screens all 6 ChinaPAM factory Technical Data Sheets (`TDS-APAM-HM-01` through `TDS-PHPA-DF-06`) against site pH, make-up water temperature (`<10 C` cold-water hydration extension), and calcium hardness (`Ca2+` carboxylate coiling for anionic/PHPA grades vs. strict no-soda-ash alkaline hydrolysis protection for CPAM).

---

## Quick CLI Examples

### 1. Oilfield PHPA Mud-Pit Concentration & Dry vs. Emulsion Mass

```bash
python3 pam_unit_converter_and_tds_screener.py concentration \
  --value 2.0 \
  --unit kg_per_m3 \
  --volume-m3 100 \
  --active-pct 40
```

Output confirms `2.0 kg/m3 = 2,000 ppm = 0.20% w/w = 0.7010 lb/bbl`: a `100 m3` pit requires `200 kg` pure polymer = `500.0 kg` of `40%` liquid polymer versus `222.2 kg` (`9 x 25 kg` bags) of `>=90%` dry granular PHPA (`55.6%` mass reduction).

### 2. US Centrifuge Emulsion (`lb/dt`) to Dry CPAM Powder (`kg/t DS`) Parity

```bash
python3 pam_unit_converter_and_tds_screener.py dosage \
  --value 20 \
  --unit lb_short_t \
  --source-active-pct 40 \
  --dry-solids-t-day 25 \
  --source-price-usd-mt 2100 \
  --dry-powder-price-usd-mt 2700
```

Output confirms `20 lb/dt (40% emulsion) = 10.0 kg/t DS supplied = 4.0 kg/t DS active = 4.444 kg/t DS` of `>=90%` dry CPAM powder (`55.6%` shipped-weight reduction at identical active loading).

### 3. Factory TDS & Site Water-Chemistry Screening

```bash
python3 pam_unit_converter_and_tds_screener.py tds-screen \
  --duty phpa-drilling \
  --ph 7.8 \
  --water-temp-c 8 \
  --ca-mg-l 450
```

Add `--json` right after `pam_unit_converter_and_tds_screener.py` on any subcommand to emit structured JSON for ERP sheets, SCADA logs, or RFQ packages.

---

## Core Governing Equations

- **Freshwater Concentration Basis (`SG ~ 1.0 kg/L`)**: `1 ppm = 1 mg/L = 1 g/m3 = 0.0001% w/w = 1 kg / 1,000 m3`
- **US Waterworks & Oilfield Factors**: `lb/MG = ppm * 8.345404`; `1 lb/bbl (42 US gal) = 2,853.01 ppm = 2.85301 kg/m3`
- **Dry-Solids Dosage Ratio**: `1 lb / US short ton (2,000 lb) = 0.500 kg / metric ton (1,000 kg) = 500 g/t`
- **Active-Polymer Parity**: `dry_90_kg_per_t = (supplied_kg_per_t * source_active_pct / 100) / 0.90`

---

## Six Factory TDS Baselines Covered

| Duty Key | Doc Code | Ionic Class | MW & Charge Band | Operating pH | Typical Dosage |
| --- | --- | --- | --- | --- | --- |
| `mining-tailings` | `TDS-APAM-HM-01` | APAM | 18–25M Da / 20–35 mol% | pH 6.5–12.0 | 15–60 g/t dry ore |
| `clarification` | `TDS-APAM-MM-02` | APAM | 10–16M Da / 20–30 mol% | pH 6.0–11.5 | 0.5–3.0 mg/L (ppm) |
| `sludge-dewatering` | `TDS-CPAM-HC-03` | CPAM | 8–12M Da / 40–60 mol% | pH 4.0–9.0 | 4–12 kg/t DS |
| `paper-retention` | `TDS-CPAM-PR-04` | CPAM | 8–15M Da / 20–35 mol% | pH 5.0–8.5 | 0.20–0.80 kg/t paper |
| `acidic-brine` | `TDS-NPAM-AM-05` | NPAM | 8–15M Da / <5 mol% | pH 1.0–8.0 | 1–5 mg/L or 20–80 g/t |
| `phpa-drilling` | `TDS-PHPA-DF-06` | PHPA | 12–20M Da / 25–35 mol% | pH 8.5–10.5 | 1.0–3.0 kg/m3 (0.35–1.05 lb/bbl) |

Factory standard `25 C` test baseline (`>=90.0%` active solids, `<=0.05%` residual acrylamide monomer); full grade TDS, lot-matched COA, and 16-section GHS SDS ship with every quotation and order.

---

## Interactive Web Converters, Printable TDS Library & Brand-Equivalent References

Published by **ChinaPAM (Henan Jinghua New Material Technology Co., Ltd.)** — producing polyacrylamide since 2009 (`100,000 tons/year`, ISO 9001 / ISO 14001 / ISO 45001):

- **Interactive Unit Converters**
  - [PAM Concentration Unit Converter (ppm, mg/L, % w/w)](https://chinapolyacrylamide.com/tools/pam-concentration-unit-converter)
  - [Polymer Dosage Unit Converter (kg/t DS ↔ lb/dt)](https://chinapolyacrylamide.com/tools/polymer-dosage-unit-converter)
- **Printable Factory Technical Data Sheets (TDS)**
  - [Polyacrylamide Technical Data Sheets (TDS) Library](https://chinapolyacrylamide.com/datasheets)
  - [High-Molecular-Weight Anionic Polyacrylamide (APAM) Technical Data Sheet](https://chinapolyacrylamide.com/datasheets/apam-high-mw-mining-tailings-tds)
  - [Medium-Molecular-Weight Anionic Polyacrylamide (APAM) Technical Data Sheet](https://chinapolyacrylamide.com/datasheets/apam-medium-mw-clarification-tds)
  - [High-Charge Cationic Polyacrylamide (CPAM) Sludge Dewatering Technical Data Sheet](https://chinapolyacrylamide.com/datasheets/cpam-high-charge-sludge-dewatering-tds)
  - [Medium-Charge Cationic Polyacrylamide (CPAM) Papermaking Retention Aid TDS](https://chinapolyacrylamide.com/datasheets/cpam-medium-charge-paper-retention-tds)
  - [Nonionic Polyacrylamide (NPAM) Acidic & High-Salinity Flocculant TDS](https://chinapolyacrylamide.com/datasheets/npam-acidic-mineral-flocculant-tds)
  - [Oilfield PHPA Drilling Fluid & Shale Inhibitor Technical Data Sheet](https://chinapolyacrylamide.com/datasheets/phpa-drilling-fluid-shale-inhibitor-tds)
- **Engineering Selection Charts & LDP-to-Dry Brand Equivalents (Jar-Test Basis)**
  - [Flocculant Selection Chart by Wastewater Type](https://chinapolyacrylamide.com/blog/flocculant-selection-chart-by-wastewater-type)
  - [Polyacrylamide Specifications Table](https://chinapolyacrylamide.com/blog/polyacrylamide-specifications-table)
  - [Magnafloc 120L Equivalent — Medium-High Anionic Flocculant (LDP to Dry APAM)](https://chinapolyacrylamide.com/products/brand-equivalents/magnafloc-120l-equivalent)
  - [Superfloc A-120 Equivalent — Medium-Low Anionic High-MW Flocculant Powder](https://chinapolyacrylamide.com/products/brand-equivalents/superfloc-a-120-equivalent)
  - [Magnafloc, Alclar & Rheomax Equivalent Series — Complete Grade Index](https://chinapolyacrylamide.com/products/brand-equivalents/magnafloc-alclar-rheomax-series)

---

## Free Lab Jar-Test Samples & Technical Support

Send your incumbent product form (dry powder, LDP, or inverse emulsion), water pH/hardness, and target equipment—Henan Jinghua's lab screens 2–3 matched grades and ships free `500 g–1 kg` jar-test samples directly from the factory (trial order MOQ `500 kg` for powder grades; every shipment includes a lot-matched COA verifying residual monomer `<=0.05%`, TDS, and 16-section GHS SDS).

- **Email**: `info@chinapolyacrylamide.com`
- **Technical Desk / WhatsApp (Off-Page)**: `+86 176-1315-3157`
