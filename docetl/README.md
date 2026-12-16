# DocETL oncology routing pilot

Docling extracts page text and recovers text cells inside figures when available. DocETL gives local MedGemma the focus page, referenced chapter headings, unambiguous local definitions, and a short opening fragment from the next page when it looks like a continuation within the same chapter. Each route needs two focus-page quotes. A cross-page qualifier also needs a separately matched quote and page number. Candidates with missing quotes, clipped combinations, dose-only destinations or unfinished alternatives go into `unverified_routes`. Unmatched next-page fragments stay available in `unassigned_continuations`.

```mermaid
flowchart TD
    pdf["Guideline PDF"] --> pages["Docling extracts page and figure text"]
    pages -->|Focus page and chapter context| model["DocETL + local MedGemma extract routes and scores"]
    model --> checks["Check quotes, continuations and references"]
    pages -->|All prepared pages| glossary["Index explicit abbreviation definitions"]
    glossary -->|Terms on focus page| model
    checks --> draft["Workflow JSON for review"]
    glossary --> draft
```

[View the diagram as a PNG](pipeline.png) · [Mermaid source](pipeline.mmd)

## DocETL and the Claude skill

**Use the Claude skill for the webapp encoding.** It inspects rendered flowcharts and builds linked decisions, interventions, and schedules. **DocETL’s strongest role is an independent check on which branches the PDF actually prints.** It produces a condition quote and an action quote for each accepted route, so a reviewer can compare an encoded transition with the source even when the workflow passes structural validation.

| Spot-check against the lymphoma PDF | What the two outputs show |
| --- | --- |
| Page 14, relapse decision | DocETL extracts the two printed branches. Claude encodes both and adds an entry to Pathway C to make it reachable. Claude explicitly labels that entry as an encoder decision. A reviewer can use the difference to decide whether to approve the extra connection. [Claude decision table](../../cdss-guidelines-review/encoding/lymphoma-2026-v2/guidelines/dlbcl-rr-2026.json) |
| Pages 23–24, optional rituximab | Claude correctly attaches the patient’s decision to decline observation as an eligibility condition. DocETL leaves that qualifier unassigned and sends the standalone dose to review. Claude is more complete on this case. [Claude intervention](../../cdss-guidelines-review/encoding/lymphoma-2026-v2/guidelines/follicular-2026.json) · [DocETL routes and review items](output/lymphoma-context.json) |

The pilot’s 9/10 score measures recovery of selected routes in one guideline. The comparison above was manual. A case for adding DocETL would be fewer missed or unsupported transitions, or less reviewer time, when reviewers use both outputs on previously unseen guidelines. Neither benefit has been measured yet.

## Reproduce

Run from the repository root after the [original extractor setup](../README.md#original-extractor-setup).

Prepare the pages in the Docling environment.

```sh
source .venv/bin/activate
python docetl/prepare.py Lymphoma_Guidelines-2026.pdf --chapters 8-10 14-17 23-24 --output docetl/output/pages.json
```

Create the DocETL environment once using the active Python 3.12 interpreter.

```sh
python -m venv docetl/.venv
```

Switch to the DocETL environment to run the pipeline. Install the dependencies and pull the model on first use.

```sh
deactivate
source docetl/.venv/bin/activate
python -m pip install -r docetl/requirements.txt
ollama pull medgemma2:e4b-q4_K_M
python docetl/run.py docetl/output/pages.json --pages 8 14 15 23 --output docetl/output/rerun.json
```

Compare the two saved baselines and the new run on the lymphoma pilot checks.

```sh
python docetl/evaluate.py original-extractor/output/lymphoma-workflow-extraction.json
python docetl/evaluate.py docetl/output/pilot-output.json
python docetl/evaluate.py docetl/output/rerun.json
```

The chapter ranges supply context for links. Only the four specified source pages receive model calls. The output is a review draft. Review the PDF for diagram arrows, column alignment, and flagged routes with quotes from different sections. Older prepared page files still work. Rerun preparation to include figure text.

See the [comparison](output/results.md), [grading rubric](rubric.md), [saved output](output/pilot-output.json) and [DocETL configuration](routes.yaml).

## Context checks

- [Lymphoma, four pages](output/lymphoma-context.json) recovered 9/10 expected routes and 3/4 complete cross-page links, matching the prior pilot. Page 23 sends a standalone dose and an unfinished alternative to review. The qualifier on page 24 is saved for review because the model did not attach it.
- [Lung cancer, one figure-heavy page](output/lung-context.json) recovered both histology-specific branches absent from the previous run on that page. Two clipped combination regimens went to review. One alternative still has an ambiguous eligibility condition. This was a source spot-check.
