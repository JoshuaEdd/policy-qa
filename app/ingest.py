import re
from dataclasses import dataclass
from pathlib import Path

# Matches a top-level section heading such as "## 4. Accommodation"
SECTION_RE = re.compile(r"^##\s+(\d+)[.)]?\s*(.*)$")


@dataclass
class Chunk:
    doc_id: str      # file name without .md, e.g. "04_business_travel_policy"
    doc_title: str   # e.g. "Business Travel Policy"
    section: str     # e.g. "4"
    heading: str     # e.g. "Accommodation"
    text: str        # the section's full markdown

    @property
    def search_text(self) -> str:
        # what search looks at: title + heading + body
        return f"{self.doc_title}. {self.heading}.\n{self.text}"


def load_documents(folder: Path) -> dict[str, str]:
    docs = {p.stem: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*.md"))}
    if not docs:
        raise RuntimeError(f"No .md policy files found in {folder}")
    return docs


def build_chunks(docs: dict[str, str]) -> list[Chunk]:
    chunks = []
    for doc_id, text in docs.items():
        title_match = re.search(r"^#\s+(.+)$", text, re.M)
        title = title_match.group(1).strip() if title_match else doc_id

        section, heading, lines = None, "", []
        for line in text.splitlines() + ["## 0. END"]:   # sentinel flushes the last section
            m = SECTION_RE.match(line)
            if m:
                if section is not None:   # skip everything before section 1
                    chunks.append(Chunk(doc_id, title, section, heading, "\n".join(lines).strip()))
                section, heading, lines = m.group(1), m.group(2).strip(), [line]
            else:
                lines.append(line)
    return chunks