# Oncology PDF to workflow JSON

Docling reads each PDF page. MedGemma 2 E4B runs locally through Ollama and extracts workflow steps, branches and abbreviations with source quotes.

The [original extractor](original-extractor/) processes pages independently. The [DocETL pipeline](docetl/README.md) uses chapter context to resolve routes. See the [original outputs](original-extractor/output/), [DocETL outputs](docetl/output/), and [accuracy comparison](docetl/output/results.md).

## Original extractor setup

Run from the repository root with Python 3.12 and a running local Ollama server. Create the environment once.

```sh
python3.12 -m venv .venv
```

Activate it in each new shell. Install the dependencies and pull the model on first use.

```sh
source .venv/bin/activate
python -m pip install -r original-extractor/requirements.txt
ollama pull medgemma2:e4b
```

## Extract

Process page 22 only (PDF pages start at 1).

```sh
python original-extractor/extract.py Lymphoma_Guidelines-2026.pdf --page 22 --output original-extractor/output/workflow.json
```

Process the full PDF.

```sh
python original-extractor/extract.py Lymphoma_Guidelines-2026.pdf --output original-extractor/output/workflow.json
```

- Replace the PDF path to process another guideline.
- Review `original-extractor/output/workflow.json` against the cited pages, especially branch destinations, doses and abbreviations, before mapping it to the webapp’s [v2 encoding](../cdss-guidelines-review/encoding/).

## Run with GGUF

```sh
ollama pull medgemma2:e4b-q4_K_M
python original-extractor/extract.py Lymphoma_Guidelines-2026.pdf --page 22 --backend gguf --output original-extractor/output/gguf-page-22.json
```

Use `--backend gguf-cpu` to force CPU inference. On a 16 GB M2, a cold Ollama request using page 22 and a 96-token output cap took 29.5 s with GGUF on GPU, 42.7 s with the default MLX build, and 307.4 s with GGUF on CPU. The full page took 12.2 s in Docling and 163.6 s in Ollama with GGUF on GPU.

[View example JSON for page 22](original-extractor/output/sample-page-22.json)
