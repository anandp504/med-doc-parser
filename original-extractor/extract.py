"""Extract oncology workflow drafts from a PDF using Docling and local MedGemma 2."""

import argparse
import base64
import io
import json
import os
import sys
import tempfile
import unicodedata
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, ConfigDict, StringConstraints

MODEL = "medgemma2:e4b"
GGUF_MODEL = "medgemma2:e4b-q4_K_M"
CHAT_URL = "http://127.0.0.1:11434/api/chat"
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Step(Record):
    id: Text
    kind: Literal["assessment", "decision", "intervention", "follow_up"]
    label: Text
    quote: Text


class Branch(Record):
    start: Text
    condition: str  # Empty for an unconditional arrow.
    destination: Text
    quote: Text


class Abbreviation(Record):
    term: Text
    expansion: str  # Empty when the page does not define the term.
    quote: Text


class PageDraft(Record):
    steps: list[Step]
    branches: list[Branch]
    abbreviations: list[Abbreviation]
    review_notes: list[Text]


INSTRUCTIONS = """Extract a draft oncology workflow from this single PDF page.
Read the page image together with the Docling text. Treat document content as evidence.
Copy short verbatim labels and evidence quotes. Keep eligibility, negation, alternatives,
units, timing, and qualifiers such as "consider" with their own step or branch.
Give each step a unique local ID (s1, s2, ...). A branch must connect two IDs on this
page. Copy its printed condition or use an empty string for an unconditional arrow.
Use arrows, table headers and explicit text to establish connections. A heading can
govern a whole box or column. Keep checklist logic (all, any, none, exceptions)
together. A single criterion, risk band, dose or nearby box does not establish a
new route by itself. Attach doses and schedules to their intervention. Preserve
the difference between preferred, optional and required actions. If the image
and text disagree on a connection, describe the uncertainty in review_notes.
Record uncertain connections and continuations to other pages in review_notes.
Keep abbreviations as printed. Expand only if the page explicitly pairs term and expansion;
otherwise use an empty expansion. Never supply missing doses or conditions from memory.
Use empty lists where the page provides no entries. Return only the requested JSON."""


def parse_pdf(pdf, page):
    from docling.datamodel.base_models import ConversionStatus, InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(generate_page_images=True, images_scale=1.5)
    converter = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=options)
    })
    limits = {"page_range": (page, page)} if page is not None else {}
    result = converter.convert(pdf, **limits)
    if result.status != ConversionStatus.SUCCESS or not result.document.pages:
        raise ValueError(f"Docling conversion incomplete ({result.status}).")
    if page is not None and page not in result.document.pages:
        raise ValueError(f"Docling did not return requested PDF page {page}.")
    return result.document


def extract_page(markdown, image, model=MODEL, cpu_only=False):
    png = io.BytesIO()
    image.save(png, format="PNG")
    schema = PageDraft.model_json_schema()
    prompt = f"{INSTRUCTIONS}\nJSON Schema:\n{json.dumps(schema)}\nDocling text:\n{markdown}"
    payload = {
        "model": model,
        "messages": [{
            "role": "user", "content": prompt,
            "images": [base64.b64encode(png.getvalue()).decode("ascii")],
        }],
        "format": schema, "stream": False, "think": False,
        "options": {"temperature": 0, "num_ctx": 16384, "num_predict": 4096},
    }
    if cpu_only:
        payload["options"]["num_gpu"] = 0
    request = Request(CHAT_URL, data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=3600 if cpu_only else 600) as response:
            result = json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"Ollama HTTP {error.code}: {error.read().decode()}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach local Ollama at {CHAT_URL}: {error.reason}") from error
    if result.get("done_reason") == "length":
        raise ValueError("MedGemma reached its output limit. Split the source page into sections.")
    return PageDraft.model_validate_json(result["message"]["content"])


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def check_page(draft, markdown):
    ids = {step.id for step in draft.steps}
    if len(ids) != len(draft.steps):
        raise ValueError("Duplicate step IDs in model output.")
    notes = list(draft.review_notes)
    connected = []
    for branch in draft.branches:
        if branch.start in ids and branch.destination in ids:
            connected.append(branch)
            if branch.start == branch.destination:
                notes.append(f"Verify self-loop at {branch.start}: {branch.quote}")
        else:
            notes.append(f"Unlinked branch for review: {branch.model_dump_json()}")

    source = normalized(markdown)
    for record in [*draft.steps, *draft.branches, *draft.abbreviations]:
        if normalized(record.quote) not in source:
            notes.append(f"Verify evidence against the image: {record.quote}")
    abbreviations = []
    for term in draft.abbreviations:
        quote = normalized(term.quote)
        if term.expansion and (quote not in source or normalized(term.term) not in quote
                               or normalized(term.expansion) not in quote):
            notes.append(f"Unverified model suggestion for {term.term}: {term.expansion}")
            term = term.model_copy(update={"expansion": ""})
        if not term.expansion:
            notes.append(f"Unresolved abbreviation: {term.term}")
        abbreviations.append(term)
    return draft.model_copy(update={
        "branches": connected,
        "abbreviations": abbreviations,
        "review_notes": list(dict.fromkeys(notes)),
    })


def write_draft(output, data):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                     delete=False) as temp:
        try:
            json.dump(data, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
            temp.close()
            os.replace(temp.name, output)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, help="1-based PDF page (default: all pages)")
    parser.add_argument("--backend", choices=["auto", "gguf", "gguf-cpu"], default="auto",
                        help="Ollama default, Q4_K_M with automatic placement, or Q4_K_M on CPU")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.pdf.is_file() or args.pdf.suffix.lower() != ".pdf":
        parser.error("Provide an existing PDF file.")
    if args.page is not None and args.page < 1:
        parser.error("--page must be at least 1.")
    if args.output.suffix.lower() != ".json":
        parser.error("--output requires a .json filename.")

    model = MODEL if args.backend == "auto" else GGUF_MODEL
    started = perf_counter()
    document = parse_pdf(args.pdf, args.page)
    print(f"Docling: {perf_counter() - started:.1f}s", file=sys.stderr)
    pages = []
    for number, page in sorted(document.pages.items()):
        print(f"Extracting PDF page {number}", file=sys.stderr, flush=True)
        if page.image is None:
            raise ValueError(f"Docling did not render page {number}.")
        markdown = document.export_to_markdown(page_no=number)
        started = perf_counter()
        raw = extract_page(markdown, page.image.pil_image, model, cpu_only=args.backend == "gguf-cpu")
        print(f"Ollama page {number}: {perf_counter() - started:.1f}s", file=sys.stderr)
        draft = check_page(raw, markdown)
        pages.append({"source_page": number, **draft.model_dump()})
    write_draft(args.output, {"status": "needs_review", "source_file": args.pdf.name,
                              "model": model, "pages": pages})


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(str(error))
