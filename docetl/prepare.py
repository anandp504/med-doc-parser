"""Export Docling page text for each chapter range, retaining physical PDF page numbers."""
import argparse
import json
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus
from docling.document_converter import DocumentConverter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--chapters", nargs="+", required=True, metavar="FIRST-LAST")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    converter = DocumentConverter()
    pages = []
    seen = set()
    for chapter in args.chapters:
        first, last = map(int, chapter.split("-"))
        numbers = set(range(first, last + 1))
        if not numbers or first < 1 or numbers & seen:
            parser.error("Use positive, disjoint chapter ranges.")
        seen.update(numbers)
        result = converter.convert(args.pdf, page_range=(first, last))
        if result.status != ConversionStatus.SUCCESS or set(result.document.pages) != numbers:
            raise ValueError(f"Incomplete Docling conversion of {chapter}")
        for n in sorted(numbers):
            pages.append({"document": args.pdf.name, "chapter": chapter, "page": n,
                          "text": result.document.export_to_markdown(page_no=n)})
    args.output.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
