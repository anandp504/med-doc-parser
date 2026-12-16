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
