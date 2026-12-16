"""Extract routes, check their evidence and resolve references within a chapter."""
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

# Keep the reference kind as part of its identity (e.g. Table 2 and Step 2).
LABEL = r"(step|section|table|figure|algorithm|pathway)\s+([0-9]+(?:\.[0-9]+)*[a-z]?|[a-z])\b"
REFERENCE = re.compile(r"\b" + LABEL, re.I)
HEADING = re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?" + LABEL
                     + r"(?:\*\*)?\s*(?:[-—–:.](?!\d)|\(|$)", re.I)
# A quantity and schedule without an intervention name cannot be a destination by itself.
DOSE_SCHEDULE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:mcg|μg|mg|g|ml|iu|gy)(?:/(?:kg|m2|day|h))*"
    r"(?:\s*(?:[\d.,×/–-]|x|every|per|for|to|once|twice|daily|weekly|monthly|"
    r"days?|weeks?|months?|hours?|cycles?|doses?))*", re.I
)
EXCERPT_CHARS = 850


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
                    "kind": match[1].lower(), "step": match[2].upper(),
                    "page": page["page"], "heading": line.strip("# ")
                })
    return index


def page_context(page, by_location, headings, definitions):
    chapter = page["chapter"]
    number = page["page"]
    neighbors = []
    # A new heading, table, or paragraph of recommendations is a poor continuation:
    # small models can reproduce it as if it belonged to the focus page.
    following = by_location.get((chapter, number + 1))
    if following:
        first = following["text"].lstrip().split("\n\n", 1)[0].strip()
        if first and len(first) <= EXCERPT_CHARS and (first[0].islower() or first[0] == "("):
            neighbors.append({"page": number + 1, "text": first})

    # Send only definitions for terms printed on the focus page. Omit ambiguous ones.
    expansions = defaultdict(set)
    for entry in definitions:
        expansions[entry["term"]].add(entry["expansion"].casefold())
    focus = "\n".join([page["text"], *page.get("figures", [])])
    terms = set(re.findall(r"\b[A-Z]{2,10}\b", focus))
    glossary = [f"{d['term']} = {d['expansion']} (p. {d['source_page']})"
                for d in definitions if d["term"] in terms and len(expansions[d["term"]]) == 1]
    references = {(m[1].lower(), m[2].upper()) for m in REFERENCE.finditer(focus)}
    relevant = [h["heading"] for h in headings if (h["kind"], h["step"]) in references]
    return {**page, "figures": page.get("figures", []), "neighbors": neighbors,
            "headings": relevant, "glossary": glossary}


def check_route(route, page, headings):
    issues = []
    sections = re.split(r"(?m)(?=^#{1,6}\s)", page["text"])
    blocks = [block for block in [*sections, *page.get("figures", [])] if block.strip()]
    normalized_blocks = [normalized(block) for block in blocks]
    quotes = {field: normalized(route[field]) for field in ("condition_quote", "destination_quote")}
    locations = {field: {i for i, block in enumerate(normalized_blocks) if quote and quote in block}
                 for field, quote in quotes.items()}
    for field, indices in locations.items():
        if not indices:
            issues.append(f"{field} missing from a focus-page evidence block")
    focus_quotes_present = not issues
    shared = locations["condition_quote"] & locations["destination_quote"]
    if focus_quotes_present and not shared:
        issues.append("Quotes occur under different headings or in different figures; verify the connection")
    # A regimen prefix can also occur as a standalone option under another branch.
    # Compare occurrences specifically where the condition and action were both found.
    tails = [normalized_blocks[i][match.end():] for i in shared
             for match in re.finditer(re.escape(quotes["destination_quote"]), normalized_blocks[i])]
    truncated = bool(tails) and all(re.match(r"^\s*\+\s+\S", tail) for tail in tails)
    if truncated:
        issues.append("Destination quote stops at a plus sign joining additional text in the same block")

    condition_heading = None
    if len(locations["condition_quote"]) == 1:
        block = blocks[next(iter(locations["condition_quote"]))]
        heading = re.match(r"^#{1,6} +(.+)", block)
        if heading:
            condition_heading = heading[1].strip()
    action = normalized(route["destination"])
    incomplete_action = bool(DOSE_SCHEDULE.fullmatch(action) or re.search(r"(?:\b(?:and|or)|\s\+)$", action))
    if incomplete_action:
        issues.append("Destination is only a dose schedule or ends with an unfinished alternative")
    target = None
    references = {(m[1].lower(), m[2].upper()) for m in REFERENCE.finditer(route["destination"])}
    if references:
        quoted = {(m[1].lower(), m[2].upper()) for m in REFERENCE.finditer(route["destination_quote"])}
        matches = [h for h in headings if (h["kind"], h["step"]) in references]
        if len(references) != 1 or not references.issubset(quoted):
            issues.append("Destination reference is ambiguous or absent from its quote")
        elif len(matches) == 1 and locations["destination_quote"]:
            target = matches[0]
        else:
            issues.append("Verify destination quote and chapter heading match")

    continuation = route["continuation_quote"].strip()
    evidence = None
    if continuation:
        matches = [n for n in page["neighbors"] if normalized(continuation) in normalized(n["text"])]
        if len(matches) == 1:
            evidence = {"page": matches[0]["page"], "quote": continuation}
        else:
            issues.append("Continuation quote does not match exactly one neighboring excerpt")
    continuation_supported = not continuation or evidence is not None
    evidence_complete = focus_quotes_present and not (truncated or incomplete_action) and continuation_supported
    return {**route, "condition_heading": condition_heading, "focus_quotes_present": focus_quotes_present,
            "evidence_complete": evidence_complete, "continuation_evidence": evidence,
            "target_heading": target, "review_notes": issues}


def main():
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from docetl.runner import DSLRunner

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
    if len({p["document"] for p in pages}) != 1:
        parser.error("Prepared pages must belong to one document")
    by_location = {(p["chapter"], p["page"]): p for p in pages}
    definitions = explicit_definitions(
        {**p, "text": "\n".join([p["text"], *p.get("figures", [])])} for p in pages
    )
    selected = [page_context(p, by_location, index[p["chapter"]], definitions.get(p["chapter"], []))
                for p in selected]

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
        notes = []
        if row["figures"] or "<!-- image -->" in row["text"]:
            notes.append("Verify diagram arrows and column alignment against the PDF.")
        routes, ungrounded = [], []
        for candidate in row["routes"]:
            route = check_route(candidate, row, index[row["chapter"]])
            if route["evidence_complete"]:
                routes.append(route)
            else:
                ungrounded.append(route)
        cited = {r["continuation_evidence"]["page"] for r in routes if r["continuation_evidence"]}
        unmatched = [n for n in row["neighbors"] if n["page"] not in cited]
        result.append({"source_page": row["page"], "chapter": row["chapter"], "review_notes": notes,
                       "unassigned_continuations": unmatched,
                       "prognostic_scores": row["prognostic_scores"], "routes": routes,
                       "unverified_routes": ungrounded})
    output = {"status": "needs_review", "source_file": selected[0]["document"],
              "explicit_definitions_by_chapter": definitions,
              "model": config["default_model"], "docetl_seconds": round(seconds, 2), "pages": result}
    args.output.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
