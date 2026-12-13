import difflib
import json
import re

from . import config, llm
from .ingest import SECTION_RE, build_chunks, load_documents
from .retriever import Retriever

REFUSAL = "The policy documents do not contain information about this."

SYSTEM_PROMPT = """You answer employee questions for Kestrel Nova Ltd using ONLY the policy excerpts provided.

Rules:
1. Use only facts stated in the excerpts. Never use outside knowledge and never guess.
2. If the excerpts do not contain the answer, set "answered" to false and leave citations empty.
   Related but different information is NOT an answer (e.g. maternity leave does not answer a paternity question).
3. If the question has several parts and only some are covered, set "answered" to true,
   answer the covered parts, and say plainly which part the documents do not cover.
4. When the question gives a figure (an amount, a number of months), compare it with the policy and state the conclusion.
   If the policy gives a percentage or rate, calculate the resulting amount and state it (e.g. "50% of NGN 300,000 = NGN 150,000").
5. Every fact in the answer needs a citation. Cite every document you rely on, and only text you actually use.
6. "quote" must be copied character for character from one excerpt: one sentence or bullet, kept short.
7. "doc_id" and "section" must be the values in the header of the excerpt the quote comes from.
8. Write the answer in short, plain language.

Reply with JSON only, in exactly this shape:
{"answered": true, "answer": "...", "citations": [{"doc_id": "...", "section": "...", "quote": "..."}]}"""


def normalise(text: str) -> tuple[str, list[int]]:
    """Remove markdown symbols (* # ` and list dashes), straighten quotes, collapse spaces.
    Also return, for each kept character, its position in the original text."""
    out, positions = [], []
    at_line_start = True
    for i, ch in enumerate(text):
        ch = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'}.get(ch, ch)
        if ch == "\n":
            at_line_start, ch = True, " "
        elif at_line_start and ch == "-" and text[i + 1 : i + 2] == " ":
            continue                                   # a list bullet
        elif not ch.isspace():
            at_line_start = False
        if ch in "*#`":
            continue
        if ch.isspace():
            if not out or out[-1] == " ":
                continue
            ch = " "
        out.append(ch)
        positions.append(i)
    return "".join(out), positions


class PolicyQA:
    def __init__(self, use_embeddings: bool = True):
        self.docs = load_documents(config.POLICIES_DIR)
        self.retriever = Retriever(build_chunks(self.docs), use_embeddings)
        self.normalised = {d: normalise(t) for d, t in self.docs.items()}
        # where each "## N." heading starts in each file, to find which section a quote is in
        self.headings = {d: [(m.start(), m.group(1)) for m in re.finditer(SECTION_RE.pattern, t, re.M)]
                         for d, t in self.docs.items()}

    def retrieve(self, question: str):
        results = self.retriever.search(question, config.TOP_K)
        parts = [p.strip() for p in re.split(r"[?.;]|,? and (?=what|who|when|how|where|which|is|do|can)", question)
                 if len(p.strip()) > 12]
        if len(parts) > 1:                             # multi-part question: search each part too
            for part in parts:
                for c in self.retriever.search(part, 3):
                    if c not in results:
                        results.append(c)
        return results

    def section_at(self, doc_id: str, position: int):
        current = None
        for start, number in self.headings[doc_id]:
            if start <= position:
                current = number
        return current

    def verify_quote(self, doc_id: str, quote: str):
        """Return (section, exact text from the file), or None if the quote isn't in the document."""
        if doc_id not in self.docs:
            return None
        raw = self.docs[doc_id]
        norm, positions = self.normalised[doc_id]
        q = normalise(quote.strip().strip('"'))[0].strip().rstrip(".")
        if len(q) < 8:
            return None
        hit = norm.lower().find(q.lower())
        if hit >= 0:                                   # exact match (ignoring markdown and spacing)
            start, end = positions[hit], positions[hit + len(q) - 1] + 1
            while end < len(raw) and raw[end] in "*.":
                end += 1
            section = self.section_at(doc_id, start)
            return (section, raw[start:end].strip()) if section else None
        # near match: the closest single line in the file, if at least 80% similar
        best, best_score = None, 0.0
        for m in re.finditer(r"[^\n]+", raw):
            line = re.sub(r"^\s*-\s+", "", m.group(0)).strip()
            score = difflib.SequenceMatcher(None, q.lower(), normalise(line)[0].lower()).ratio()
            if score > best_score:
                best, best_score = (m.start(), line), score
        if best and best_score >= 0.8:
            section = self.section_at(doc_id, best[0])
            return (section, best[1]) if section else None
        return None

    def check_citations(self, citations) -> list[dict]:
        verified, seen = [], set()
        for c in citations or []:
            if not isinstance(c, dict):
                continue
            doc_id = str(c.get("doc_id", "")).removesuffix(".md").strip()
            found = self.verify_quote(doc_id, str(c.get("quote", "")))
            if found and (doc_id, found[0], found[1]) not in seen:
                seen.add((doc_id, found[0], found[1]))
                verified.append({"doc_id": doc_id, "section": found[0], "quote": found[1]})
        return verified

    def call_model(self, question: str, context: str, reminder: str = "") -> dict:
        reply = llm.complete(SYSTEM_PROMPT, f"Policy excerpts:\n\n{context}\n\nQuestion: {question}\n{reminder}")
        match = re.search(r"\{.*\}", reply, re.S)      # take the JSON object out of the reply
        if not match:
            raise llm.LLMError("Model did not return JSON")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as e:
            raise llm.LLMError("Model returned invalid JSON") from e

    def ask(self, question: str) -> dict:
        context = "\n\n---\n\n".join(
            f"[doc_id: {c.doc_id} | section: {c.section} | {c.heading}]\n{c.text}" for c in self.retrieve(question))
        data = self.call_model(question, context)
        for attempt in range(2):
            if not data.get("answered") or not str(data.get("answer", "")).strip():
                break                                  # the model says the documents don't cover it
            citations = self.check_citations(data.get("citations"))
            if citations:
                return {"question": question, "answered": True,
                        "answer": str(data["answer"]).strip(), "citations": citations}
            if attempt == 0:                           # no quote could be verified: one retry
                data = self.call_model(question, context,
                                       "Your quotes were not found word for word. Copy each quote exactly from one excerpt.")
        return {"question": question, "answered": False, "answer": REFUSAL, "citations": []}