#!/usr/bin/env python3
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from build_dataset import is_post_cpge_engineering

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "parcoursup-2025-scientific.json"
HTML_PATH = ROOT / "index.html"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_program(program):
    require(program["id"], "Missing program ID")
    require(program["name"] and program["school"], f"Missing name in {program['id']}")
    require(program["track"] in {"cpge", "engineering"}, f"Invalid track in {program['id']}")
    require(program["entry"] == "post-bac", f"Non-post-bac program in {program['id']}")
    require(not (program["track"] == "engineering" and program["entry"] == "cpge"), f"Post-CPGE engineering program in {program['id']}")
    for key in ["applicants", "offers", "enrolled", "capacity"]:
        value = program[key]
        require(value is None or value >= 0, f"Invalid {key} in {program['id']}")
    applicants, offers, enrolled = program["applicants"], program["offers"], program["enrolled"]
    require(applicants is None or offers is None or offers <= applicants, f"Offers exceed applicants in {program['id']}")
    require(offers is None or enrolled is None or enrolled <= offers, f"Acceptances exceed offers in {program['id']}")
    bands = program["bacBands"]
    require(bands is None or len(bands) == 4, f"Invalid bac bands in {program['id']}")
    if bands is not None:
        require(all(isinstance(value, (int, float)) and value >= 0 for value in bands), f"Invalid mention count in {program['id']}")
        population = program["bacPopulation"]
        require(population is None or sum(bands) <= population, f"Mention cohort exceeds population in {program['id']}")
    for key in ["scholarship", "women"]:
        value = program[key]
        require(value is None or 0 <= value <= 100, f"Invalid {key} in {program['id']}")
    require(program["ranking"] is None, f"Unverified ranking in {program['id']}")
    require(program["tuition"] is None, f"Unverified tuition in {program['id']}")
    require(all(value is None for value in program["outcomes"].values()), f"Unverified outcome in {program['id']}")
    require(program["sources"] == ["parcoursup"], f"Unexpected sources in {program['id']}")
    parsed = urlparse(program["url"])
    require(parsed.scheme == "https" and parsed.hostname and parsed.hostname.endswith("parcoursup.fr"), f"Invalid official URL in {program['id']}")


def main():
    dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    html = HTML_PATH.read_text(encoding="utf-8")
    match = re.search(r"      const DEFAULT_DATA = (.*?);\n\n      const isObject =", html, re.S)
    require(match is not None, "Embedded dataset not found")
    embedded = json.loads(match.group(1))
    require(embedded == dataset, "Embedded dataset differs from JSON file")
    meta = dataset["meta"]
    programs = dataset["programs"]
    require(meta["year"] == 2025 and meta["official"] is True and meta["demo"] is False, "Invalid dataset metadata")
    require(meta["postCpgeEngineeringCount"] == 0, "Metadata contains post-CPGE engineering programs")
    require(meta["excludedPostCpgeEngineeringCount"] == 0, "Unexpected excluded-record count")
    require(is_post_cpge_engineering({"lib_for_voe_ins": "Formation d'ingénieur post-CPGE"}), "Post-CPGE exclusion fixture was not detected")
    require(not is_post_cpge_engineering({"lib_for_voe_ins": "Formation d'ingénieur post-bac"}), "Post-bac program was incorrectly excluded")
    require(len(programs) == meta["programCount"] == 1075, "Unexpected program count")
    require(len({program["id"] for program in programs}) == len(programs), "Duplicate program IDs")
    for program in programs:
        validate_program(program)
    cpge = sum(program["track"] == "cpge" for program in programs)
    engineering = sum(program["track"] == "engineering" for program in programs)
    post_cpge = sum(program["track"] == "engineering" and program["entry"] == "cpge" for program in programs)
    estimates = sum(program["bacBands"] is not None and sum(program["bacBands"]) > 0 for program in programs)
    require(cpge == meta["cpgeCount"] == 490, "Unexpected CPGE count")
    require(engineering == meta["engineeringCount"] == 585, "Unexpected engineering count")
    require(post_cpge == 0, "Post-CPGE engineering programs found")
    require(estimates == meta["quality"]["withBacEstimate"] == 978, "Unexpected bac estimate count")
    print(json.dumps({
        "status": "PASS",
        "programs": len(programs),
        "cpge": cpge,
        "engineeringPostBac": engineering,
        "engineeringPostCpge": post_cpge,
        "bacEstimates": estimates,
        "embeddedMatchesJson": True,
    }, indent=2))


if __name__ == "__main__":
    main()
