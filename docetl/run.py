"""Run a local DocETL map, ground quotes and resolve numbered steps within a chapter."""
import argparse
from collections import defaultdict
import json
import html
import os
from pathlib import Path
import re
import tempfile
import unicodedata

import yaml
from glossary import explicit_definitions

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
from docetl.runner import DSLRunner

STEP = re.compile(r"\bstep\s+(\d+[A-Z]?)\b", re.I)
HEADING = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?step\s+(\d+[a-z]?)\s*(?:[—–:-]|\(ALT\))", re.I)


def normalized(text):
    text = unicodedata.normalize("NFKC", html.unescape(text)).casefold()
    return " ".join(text.replace("–", "-").replace("—", "-").split())


def chapter_headings(pages):
    index = defaultdict(list)
    for page in pages:
        for line in page["text"].splitlines():
            match = HEADING.match(line)
            if match:
                index[page["chapter"]].append({
                    "step": match[1].upper(), "page": page["page"], "heading": line.strip("# ")
                })
    return index


def check_route(route, page, headings):
    issues = []
    source = normalized(page["text"])
    for field in ("condition_quote", "destination_quote"):
        if not route[field].strip() or normalized(route[field]) not in source:
            issues.append(f"{field} missing from Docling text")
    target = None
    reference = STEP.search(route["destination"])
    if reference:
        number = reference[1].upper()
        if number not in [s.upper() for s in STEP.findall(route["destination_quote"])]:
            issues.append("Destination step number missing from its source quote")
        matches = [h for h in headings if h["step"] == number]
        if len(matches) == 1:
            target = matches[0]
        else:
            issues.append(f"Step {number} has {len(matches)} matching headings in chapter")
    return {**route, "target_heading": target, "review_notes": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages_json", type=Path)
    parser.add_argument("--pages", type=int, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pages = json.loads(args.pages_json.read_text())
    index = chapter_headings(pages)
    selected = [p for p in pages if p["page"] in args.pages]
    if {p["page"] for p in selected} != set(args.pages):
        parser.error("Requested page missing from prepared input")
    for page in selected:
        page["headings"] = [h["heading"] for h in index[page["chapter"]]]

    config = yaml.safe_load(Path(__file__).with_name("routes.yaml").read_text())
    with tempfile.TemporaryDirectory() as work:
        dataset = Path(work) / "pages.json"
        dataset.write_text(json.dumps(selected, ensure_ascii=False))
        config["datasets"]["pages"]["path"] = str(dataset)
        config["pipeline"]["output"]["path"] = str(Path(work) / "raw.json")
        runner = DSLRunner(config, max_threads=1)
        rows, seconds = runner.run()
    if len(rows) != len(selected) or {r["page"] for r in rows} != set(args.pages):
        raise RuntimeError("DocETL did not return each requested page exactly once.")
    result = []
    for row in sorted(rows, key=lambda r: r["page"]):
        result.append({"source_page": row["page"], "chapter": row["chapter"],
                       "prognostic_scores": row["prognostic_scores"],
                       "routes": [check_route(r, row, index[row["chapter"]]) for r in row["routes"]]})
    output = {"status": "needs_review", "source_file": selected[0]["document"],
              "explicit_definitions_by_chapter": explicit_definitions(pages),
              "model": config["default_model"], "docetl_seconds": round(seconds, 2), "pages": result}
    args.output.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
