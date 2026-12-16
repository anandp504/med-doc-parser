"""Export Docling page text for each chapter range, retaining physical PDF page numbers."""
import argparse
import json
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption


def figure_texts(result):
    """Recover text cells inside figures that Markdown exports as placeholders."""
    parsed = {p.page_no: p for p in result.pages}
    figures = {}
    for picture in result.document.pictures:
        for region in picture.prov:
            page = parsed[region.page_no]
            height = result.document.pages[region.page_no].size.height
            box = region.bbox.to_bottom_left_origin(height)
            lines = []
            for cell in page.cells:
                bounds = cell.to_bounding_box().to_bottom_left_origin(height)
                if bounds.intersection_over_self(box) >= 0.8 and cell.text.strip():
                    lines.append(cell.text.strip())
            figures.setdefault(region.page_no, []).append("\n".join(lines))
    return figures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--chapters", nargs="+", required=True, metavar="FIRST-LAST")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    converter = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=PdfPipelineOptions(generate_parsed_pages=True))
    })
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
        figures = figure_texts(result)
        for n in sorted(numbers):
            pages.append({"document": args.pdf.name, "chapter": chapter, "page": n,
                          "figures": figures.get(n, []), "text": result.document.export_to_markdown(page_no=n)})
    args.output.write_text(json.dumps(pages, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
