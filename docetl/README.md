# DocETL oncology routing pilot

Docling prepares page text. DocETL asks the local MedGemma GGUF model for condition–destination pairs, source quotes and prognostic score names. Python flags unmatched quotes and looks up numbered destinations within the supplied chapter range. A separate exact-initials rule indexes explicit abbreviation definitions with their source pages.

```mermaid
flowchart TD
    pdf["Guideline PDF"] --> pages["Docling extracts page text by chapter"]
    pages -->|Selected pages and chapter headings| model["DocETL + local MedGemma extract routes and scores"]
    model --> checks["Check source quotes and resolve step links"]
    pages -->|All prepared pages| glossary["Index explicit abbreviation definitions"]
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

Compare the saved runs with the source checks.

```sh
python docetl/evaluate.py original-extractor/output/lymphoma-workflow-extraction.json
python docetl/evaluate.py docetl/output/pilot-output.json
```

The chapter ranges supply context for links. Only the four specified source pages receive model calls. The output is a review draft. A quote match verifies text presence, while a unique heading match verifies where a step exists. A reviewer still needs to verify that each condition leads to its proposed destination.

See the [comparison](output/results.md), [grading rubric](rubric.md), [saved output](output/pilot-output.json) and [DocETL configuration](routes.yaml).
