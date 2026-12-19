#!/usr/bin/env python3
import argparse
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

DATASET = "fr-esr-parcoursup"
API_URL = f"https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/{DATASET}/records"
SOURCE_URL = f"https://data.education.gouv.fr/explore/dataset/{DATASET}/information/"
WHERE = 'form_lib_voe_acc = "Classe préparatoire scientifique" OR fili = "Ecole d\'Ingénieur"'
FIELDS = [
    "session",
    "cod_aff_form",
    "cod_uai",
    "g_ea_lib_vx",
    "detail_forma2",
    "lib_for_voe_ins",
    "fili",
    "form_lib_voe_acc",
    "fil_lib_voe_acc",
    "contrat_etab",
    "region_etab_aff",
    "dep_lib",
    "ville_etab",
    "capa_fin",
    "voe_tot",
    "prop_tot",
    "acc_tot",
    "acc_neobac",
    "acc_sansmention",
    "acc_ab",
    "acc_b",
    "acc_tb",
    "acc_tbf",
    "pct_f",
    "pct_bours",
    "lien_form_psup",
]


def fetch_page(offset):
    query = urlencode({
        "select": ",".join(FIELDS),
        "where": WHERE,
        "order_by": "cod_aff_form ASC",
        "limit": 100,
        "offset": offset,
    })
    request = Request(
        f"{API_URL}?{query}",
        headers={"Accept": "application/json", "User-Agent": "CapSupDataBuilder/1.0"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Unreachable API state")


def fetch_records():
    first = fetch_page(0)
    total = first.get("total_count", 0)
    records = list(first.get("results", []))
    while len(records) < total:
        page = fetch_page(len(records))
        batch = page.get("results", [])
        if not batch:
            raise RuntimeError(f"API returned no records at offset {len(records)}")
        records.extend(batch)
    if len(records) != total:
        raise RuntimeError(f"Expected {total} records, received {len(records)}")
    return records


def text(value):
    return str(value).strip() if value is not None else ""


def number(value):
    if value is None or value == "":
        return None
    parsed = float(value)
    return int(parsed) if parsed.is_integer() else parsed


def slugify(value):
    normalized = unicodedata.normalize("NFKD", text(value)).encode("ascii", "ignore").decode()
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", normalized.lower()))[:100]


def safe_url(value):
    candidate = text(value)
    return candidate if urlparse(candidate).scheme in {"http", "https"} else ""


def public_status(value):
    normalized = text(value).lower()
    if normalized.startswith("public"):
        return True
    if normalized.startswith("privé") or normalized.startswith("prive"):
        return False
    return None


def bac_bands(record):
    keys = ["acc_sansmention", "acc_ab", "acc_b", "acc_tb", "acc_tbf"]
    values = [number(record.get(key)) for key in keys]
    if any(value is None for value in values):
        return None
    if any(value < 0 for value in values):
        raise ValueError(f"Negative bac mention count in {record.get('cod_aff_form')}")
    return [values[0], values[1], values[2], values[3] + values[4]]


def validate_counts(program):
    for key in ["applicants", "offers", "enrolled", "capacity"]:
        value = program[key]
        if value is not None and value < 0:
            raise ValueError(f"Negative {key} in {program['id']}")
    applicants, offers, enrolled = program["applicants"], program["offers"], program["enrolled"]
    if applicants is not None and offers is not None and offers > applicants:
        raise ValueError(f"Offers exceed applicants in {program['id']}")
    if offers is not None and enrolled is not None and enrolled > offers:
        raise ValueError(f"Acceptances exceed offers in {program['id']}")
    if applicants is not None and enrolled is not None and enrolled > applicants:
        raise ValueError(f"Acceptances exceed applicants in {program['id']}")


def is_post_cpge_engineering(record):
    label = " ".join(text(record.get(key)) for key in ["lib_for_voe_ins", "fili", "form_lib_voe_acc", "fil_lib_voe_acc"]).lower()
    engineering = "ingénieur" in label or "ingenieur" in label or "ecole d'ingénieur" in label
    return engineering and re.search(r"post[- ]?(cpge|prépa|prepa)", label) is not None


def normalize(record, index):
    is_cpge = record.get("form_lib_voe_acc") == "Classe préparatoire scientifique"
    name = text(record.get("lib_for_voe_ins"))
    if not name:
        raise ValueError(f"Missing program name at index {index}")
    program = {
        "id": slugify(record.get("cod_aff_form") or f"{record.get('cod_uai')}-{index}"),
        "name": name,
        "school": text(record.get("g_ea_lib_vx") or record.get("detail_forma2")) or name,
        "track": "cpge" if is_cpge else "engineering",
        "entry": "post-bac",
        "city": text(record.get("ville_etab")) or "—",
        "region": text(record.get("region_etab_aff")) or "—",
        "applicants": number(record.get("voe_tot")),
        "offers": number(record.get("prop_tot")),
        "enrolled": number(record.get("acc_tot")),
        "capacity": number(record.get("capa_fin")),
        "bacBands": bac_bands(record),
        "bacPopulation": number(record.get("acc_neobac")),
        "tuition": None,
        "duration": None,
        "public": public_status(record.get("contrat_etab")),
        "boarding": None,
        "apprenticeship": None,
        "specialties": [],
        "ranking": None,
        "scholarship": number(record.get("pct_bours")),
        "women": number(record.get("pct_f")),
        "outcomes": {
            "integration": None,
            "employment": None,
            "salary": None,
            "international": None,
        },
        "sources": ["parcoursup"],
        "url": safe_url(record.get("lien_form_psup")),
    }
    validate_counts(program)
    return program


def unique_ids(programs):
    seen = set()
    for program in programs:
        base = program["id"] or "program"
        candidate = base
        suffix = 2
        while candidate in seen:
            candidate = f"{base}-{suffix}"
            suffix += 1
        program["id"] = candidate
        seen.add(candidate)


def build(retrieved_at=None):
    records = fetch_records()
    programs = []
    excluded_post_cpge = 0
    for index, record in enumerate(records):
        if is_post_cpge_engineering(record):
            excluded_post_cpge += 1
            continue
        programs.append(normalize(record, index))
    unique_ids(programs)
    years = {text(record.get("session")) for record in records if text(record.get("session"))}
    if len(years) != 1:
        raise RuntimeError(f"Expected one campaign year, found {sorted(years)}")
    year = int(years.pop())
    cpge_count = sum(program["track"] == "cpge" for program in programs)
    engineering_count = sum(program["track"] == "engineering" for program in programs)
    post_cpge_count = sum(program["track"] == "engineering" and program["entry"] == "cpge" for program in programs)
    if post_cpge_count:
        raise RuntimeError(f"Post-CPGE engineering programs must be excluded: {post_cpge_count}")
    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "meta": {
            "year": year,
            "demo": False,
            "official": True,
            "name": f"Parcoursup {year} · CPGE scientifiques & ingénieur",
            "sourceUrl": SOURCE_URL,
            "retrievedAt": timestamp,
            "license": "Licence Ouverte 2.0",
            "licenseUrl": "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
            "selection": WHERE,
            "programCount": len(programs),
            "cpgeCount": cpge_count,
            "engineeringCount": engineering_count,
            "postCpgeEngineeringCount": post_cpge_count,
            "excludedPostCpgeEngineeringCount": excluded_post_cpge,
            "quality": {
                "withBacEstimate": sum(program["bacBands"] is not None and sum(program["bacBands"]) > 0 for program in programs),
                "withApplicants": sum(program["applicants"] is not None for program in programs),
                "withOffers": sum(program["offers"] is not None for program in programs),
                "withEnrolled": sum(program["enrolled"] is not None for program in programs),
                "withScholarship": sum(program["scholarship"] is not None for program in programs),
                "withWomen": sum(program["women"] is not None for program in programs),
            },
            "notes": {
                "fr": "Données SIES 2025 pour les formations post-bac sélectives scientifiques et ingénieur. Les classements, frais, durées et débouchés non fournis sont null. Les moyennes au bac sont des estimations par mentions, pas des moyennes officielles.",
                "en": "2025 SIES data for post-bac scientific and engineering programs. Unsupplied rankings, fees, durations and outcomes are null. Bac averages are mention-based estimates, not official means.",
            },
        },
        "programs": programs,
    }


def main():
    default_output = Path(__file__).resolve().parents[1] / "data" / "parcoursup-2025-scientific.json"
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=default_output)
    parser.add_argument("--retrieved-at")
    args = parser.parse_args()
    dataset = build(args.retrieved_at)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(dataset, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({
        "output": str(args.output),
        "programs": len(dataset["programs"]),
        "cpge": dataset["meta"]["cpgeCount"],
        "engineering": dataset["meta"]["engineeringCount"],
        "excludedPostCpgeEngineering": dataset["meta"]["excludedPostCpgeEngineeringCount"],
        "quality": dataset["meta"]["quality"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
