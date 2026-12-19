# Parcoursup Insights

CapSup is a bilingual French/English dashboard for exploring scientific CPGE and engineering pathways. Open `index.html` in a modern browser; the application, styles, translations, charts, and default dataset are self-contained.

## Included dataset

The default dataset and `data/parcoursup-2025-scientific.json` contain the same **1,075 official Parcoursup 2025 records**:

| Pathway | Records |
| --- | ---: |
| Scientific CPGE, post-bac | 490 |
| Engineering, post-bac | 585 |
| Engineering, post-CPGE | **0 — excluded** |
| Programs with a non-empty bac-mention cohort | 978 |
| Programs without a bac estimate | 97 |

Source: [Parcoursup 2025 open data, SIES](https://data.education.gouv.fr/explore/dataset/fr-esr-parcoursup/information/), retrieved **2026-12-19T12:21:38Z** under [Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

The API selection is:

```text
form_lib_voe_acc = "Classe préparatoire scientifique" OR fili = "Ecole d'Ingénieur"
```

The current official statistics endpoint serves the 2025 campaign. Newer cartography data is not silently mixed into these admissions statistics.

## Field and methodology notes

- `applicants` maps to `voe_tot`, `offers` to `prop_tot`, and `enrolled` to `acc_tot`.
- `bacBands` contains `[acc_sansmention, acc_ab, acc_b, acc_tb + acc_tbf]`.
- `bacPopulation` maps to `acc_neobac`, so estimate coverage uses the relevant neo-baccalaureate cohort rather than all accepted candidates.
- Estimated bac averages use the simplified mention weights **11, 13, 15, and 18**. They are approximations, not official averages or individual admission chances.
- Missing values remain `null` and appear as **N/A**, never as zero.
- Rankings, tuition, durations, boarding, apprenticeships, specialties, and outcomes are not supplied by this statistics extract and remain `null` or empty. No ranking or school outcome has been invented.
- Every program links to its official Parcoursup record.

## Files

- `index.html` — self-contained bilingual application with the official dataset embedded.
- `data/parcoursup-2025-scientific.json` — normalized dataset suitable for **Import → JSON file**.
- `scripts/build_dataset.py` — downloads and normalizes the official API records using only the Python standard library.
- `scripts/embed_dataset.py` — embeds the exact JSON dataset into `index.html`.
- `scripts/validate_dataset.py` — validates every record, metadata counts, official links, post-CPGE exclusion, and JSON/HTML parity.

## Regenerate and validate

```bash
python3 scripts/build_dataset.py
python3 scripts/embed_dataset.py
python3 scripts/validate_dataset.py
```

Only the first command requires network access. The validator should report:

```text
programs: 1075
cpge: 490
engineeringPostBac: 585
engineeringPostCpge: 0
bacEstimates: 978
embeddedMatchesJson: true
```
