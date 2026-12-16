"""Find explicit long form (INITIALS) pairs and keep their chapter provenance."""
import re
from collections import defaultdict


def explicit_definitions(pages):
    entries = defaultdict(dict)
    for page in pages:
        for line in page["text"].splitlines():
            for match in re.finditer(r"\(([A-Z]{2,10})\)", line):
                term = match[1]
                prefix = line[:match.start()].rstrip()
                words = list(re.finditer(r"[A-Za-z]+", prefix))[-len(term):]
                if "".join(w[0][0].upper() for w in words) != term:
                    continue
                expansion = prefix[words[0].start():]
                if not re.fullmatch(r"[A-Za-z]+(?:[ -]+[A-Za-z]+)*", expansion):
                    continue
                key = (term, expansion.casefold())
                chapter = entries[page["chapter"]]
                if key not in chapter:
                    chapter[key] = {"term": term, "expansion": expansion,
                                    "source_page": page["page"],
                                    "quote": line[words[0].start():match.end()]}
    return {chapter: list(values.values()) for chapter, values in entries.items()}
