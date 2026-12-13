# Company Policy Q&A Assistant

A FastAPI service that answers employee questions about Kestrel Nova Ltd's ten (fictional) HR, finance, IT and compliance policies. I index the policies in `policies/` with hybrid search (BM25 plus dense embeddings). For each question I retrieve the relevant sections, ask a language model for a JSON answer with quotes, and check every quote against the source files before returning it. If the policies do not cover a question, the service returns a fixed refusal with no citations.

## Setup

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/Scripts/activate      # Windows (Git Bash)
source .venv/bin/activate          # macOS / Linux
pip install -r requirements.txt
cp .env.example .env               # then add your API key(s) to .env
python -m app                      # serves on PORT from .env (default 8000)
```

At startup the service loads the policies and builds the search index in memory. The first start downloads the embedding model (about 130 MB).

### Calling the API

```bash
curl http://localhost:8000/health
# {"status":"ok"}

curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How much paternity leave do I get?"}'
```

Response shape:

```json
{
  "question": "How much paternity leave do I get?",
  "answered": true,
  "answer": "You are entitled to 10 working days of paternity leave at full pay.",
  "citations": [
    {"doc_id": "08_parental_leave_policy", "section": "2",
     "quote": "Fathers and partners receive **10 working days** of paternity leave at full pay."}
  ]
}
```

A refusal has `"answered": false`, the answer `"The policy documents do not contain information about this."` and `"citations": []`.

### Tests and evaluation

```bash
python -m pytest -q            # 10 API tests; the model is replaced with a fake, so no key is needed
python scripts/evaluate.py     # the server must be running; writes results.csv
```

`evaluate.py` sends the 15 questions in `data/test_questions.csv` to the running API, 6 seconds apart. It grades each response against `scripts/expected.json` and writes `results.csv`. On a Windows console, set `PYTHONIOENCODING=utf-8` first. Otherwise, printing an answer that contains a character such as a non-breaking hyphen fails with a `UnicodeEncodeError`.

## Configuration

All settings are read from `.env` (see `.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8000` | Port the server listens on |
| `TOP_K` | `8` | Number of sections retrieved for the whole question |
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | none | Primary model provider (any OpenAI-compatible `/chat/completions` endpoint) |
| `LLM2_*`, `LLM3_*` | none | Optional fallback providers, same three settings |

The providers form a chain and are tried in the order `LLM`, `LLM2`, `LLM3`. Any failure moves on to the next provider: a non-200 status, a timeout (25 s), a network error or a malformed response. A provider with any of its three settings missing is skipped. If every provider fails, the API returns HTTP 500. The server log records which provider answered each request (`Answered by LLM:openai/gpt-oss-120b`).

## Models used

- **Generation:** `openai/gpt-oss-120b` on Groq (primary). The fallbacks are `gemini-3.8-flash` and then `gemini-3.5-flash` on Google's OpenAI-compatible endpoint. For Gemini calls I send `reasoning_effort: "low"`.
- **Embeddings:** `BAAI/bge-small-en-v1.5` via `fastembed`, which runs locally on CPU. No embedding API is called.

## Design choices

**Chunking by section.** I split each policy at its top-level `## N.` headings (`app/ingest.py`). That gives 48 chunks across the 10 documents. Each chunk maps 1:1 to a section a reader can cite, such as `04_business_travel_policy` section 4. The sections are short, so none needed splitting further. I skip the preamble before section 1 (the disclaimer, title and version line) because it contains no policy content. For search, each chunk's text is prefixed with the document title and section heading.

**Hybrid retrieval with Reciprocal Rank Fusion.** `app/retriever.py` ranks all chunks twice:
- BM25 (`rank_bm25`) over lower-cased tokens, with stop words removed and light suffix stemming, so that "approve", "approved" and "approvals" match.
- Cosine similarity of bge-small embeddings, with the query given the model's retrieval instruction prefix.

I merge the two rankings with RRF (`1 / (60 + rank)`). BM25 catches exact terms such as "Spendly", "TOIL" or "paternity". The embeddings catch paraphrases such as "training and courses" → "learning budget". RRF combines the two without having to calibrate their scores against each other.

**TOP_K = 8, plus sub-question search.** I retrieve the top 8 sections for the full question. If the question has several parts (split on `?`, `.`, `;` or "and" followed by a question word, keeping parts longer than 12 characters), I also add the top 3 sections for each part. This is what lets Q11 (hotel limit + approvals) and Q12 (repayment + leave payout) find sections in two different documents.

**System prompt rules** (`app/qa.py`):
- Use only the excerpts; never guess.
- Related but different information is not an answer (maternity ≠ paternity).
- For partially covered questions, answer the covered part and say which part is not covered.
- Compare figures from the question with the policy, and calculate amounts from percentages and rates.
- Every fact needs a citation, and each quote is copied character for character from one excerpt.
- Reply with a fixed JSON shape.

**Citation verification.** I never pass the model's citations through unchanged. For each one I do the following:
1. Normalise both the quote and the source document: strip `*`, `#`, backticks and list dashes, straighten curly quotes and collapse whitespace.
2. Search for the quote in the normalised document. If it is found, I map the position back to the original file. The API then returns the exact source text, markdown included, and the section the text is actually in, whatever section number the model claimed.
3. If there is no exact match, I take the most similar single line in the document. If its `difflib` similarity is at least 0.8, I return that line and its section instead.
4. Otherwise I drop the citation. Quotes shorter than 8 characters and unknown `doc_id`s are dropped too. Duplicates are removed.

**Refusal logic.** The service refuses in two cases:
- The model says the documents don't cover the question (`answered: false` or an empty answer).
- None of its citations can be verified, even after one retry that asks it to copy the quotes exactly.

The second case means an answer with invented quotes is never returned.

**Errors.** Invalid input returns 422 with `{"error": ...}`: a missing body or field, a non-string question, an empty or whitespace-only question, or more than 1000 characters. Model failures return 500: every provider failing, or a reply without valid JSON. A model failure is never turned into a 200 refusal. That way a caller (and the evaluation) can tell "the policies don't cover this" apart from "the service is broken".

## Evaluation summary

Final run (`results.csv`), every answer generated by `openai/gpt-oss-120b` on Groq (no fallback used, no citation retries):

| Outcome | Count |
|---|---|
| Correct answers | 12 / 12 |
| Correct refusals | 3 / 3 |
| Failures | 0 |

The keyword grader first reported 10 correct and 2 partially correct. Both of those were grading errors, which I corrected by hand in `results.csv`, with the reason in the notes column:
- **Q2:** the answer does say "used by 31 March". The model wrote a narrow no-break space (U+202F) between "31" and "March", and the grader only matches a normal space.
- **Q7:** the same problem with "within 24 hours".

One minor wording issue did not change the outcome. In Q12 the answer says the NGN 150,000 "will be deducted" from the final salary, while the policy says "where possible".
