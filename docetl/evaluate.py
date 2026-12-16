"""Replay the ten source-specific route checks in rubric.md against either output."""
import argparse
import json
import re
import unicodedata
from pathlib import Path

# Patterns describe expected conditions and destinations independently. All must match.
CHECKS = [
    (8, "Unfit first-line", [r"not fit|unfit"], [r"step 5\b"], 10),
    (14, "Later relapse", [r"after 12 months|>\s*12 months", "r-chop"], [r"step 3a\b"], 15),
    (14, "Early relapse or progression", [r"within 12 months|≤\s*12 months", r"\bor\b", "progression", "r-chop"], [r"step 3b\b"], 16),
    (15, "Fit for salvage", [r"^(?!.*(?:not fit|unfit)).*\bfit\b", "asct"], [r"salvage chemotherapy"], None),
    (15, "Unfit for ASCT", [r"not fit|unfit", "asct"], [r"non.transplant salvage"], None),
    (15, "PR or better", [r"pr or better|ds\s*1\s*-\s*3"], [r"proceed to asct"], None),
    (15, "DS-4", [r"ds[ -]?4", r"no new sites"], [r"consider biopsy"], None),
    (15, "DS-5", [r"ds[ -]?5", r"progressive disease|no response"], [r"car[ -]?t"], None),
    (23, "Low tumour burden", [r"low tumou?r burden|none of the (?:above |gelf )?criteria"], [r"watchful waiting"], None),
    (23, "High tumour burden", [r"high tumou?r burden|any one of the (?:following|criteria)"], [r"step 3\b|systemic therapy"], 24),
]


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).lower().replace("–", "-").replace("—", "-").split())


def routes(page):
    if "routes" in page:
        for r in page["routes"]:
            yield (r["condition"] + " " + r["condition_quote"],
                   r["destination"] + " " + r["destination_quote"], r["target_heading"])
    else:
        steps = {s["id"]: s for s in page["steps"]}
        for b in page["branches"]:
            target = steps[b["destination"]]
            yield (steps[b["start"]]["label"] + " " + b["condition"],
                   target["label"] + " " + target["quote"], None)


def grade(path):
    pages = {p["source_page"]: p for p in json.loads(path.read_text())["pages"]}
    passed = linked = located = 0
    for n, label, conditions, destinations, target_page in CHECKS:
        matches = [ref for condition, destination, ref in routes(pages[n])
                   if all(re.search(p, norm(condition)) for p in conditions)
                   and all(re.search(p, norm(destination)) for p in destinations)]
        if target_page:
            located += any(ref and ref["page"] == target_page
                           and all(re.search(p, norm(destination)) for p in destinations)
                           for _, destination, ref in routes(pages[n]))
        passed += bool(matches)
        verified = any(ref and ref["page"] == target_page for ref in matches)
        linked += verified and target_page is not None
        print(f"p{n:02}  {label:26} {'pass' if matches else 'miss'}"
              + (f"  link {'pass' if verified else 'miss'}" if target_page else ""))
    print(f"Expected routes {passed}/{len(CHECKS)}. Complete condition + cross-page target {linked}/4. Located target pages {located}/4.")
    print("Review every emitted route for unsupported decisions, including the FLIPI exclusion.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    grade(parser.parse_args().draft)
