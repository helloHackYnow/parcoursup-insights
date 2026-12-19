#!/usr/bin/env python3
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "parcoursup-2025-scientific.json"
HTML_PATH = ROOT / "index.html"


def main():
    dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    serialized = json.dumps(dataset, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    html = HTML_PATH.read_text(encoding="utf-8")
    pattern = re.compile(r"      const (?:demo|DEFAULT_DATA) =[\s\S]*?(?=      const isObject =)")
    replacement = f"      const DEFAULT_DATA = {serialized};\n\n"
    html, count = pattern.subn(lambda _: replacement, html, count=1)
    if count != 1:
        raise RuntimeError("Unable to locate the embedded dataset block")
    html = html.replace("DEMO_DATA", "DEFAULT_DATA")
    HTML_PATH.write_text(html, encoding="utf-8")
    print(f"Embedded {len(dataset['programs'])} programs into {HTML_PATH.name}")


if __name__ == "__main__":
    main()
