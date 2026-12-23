# ResearchMind AI

Local-first scientific-paper RAG workspace with PDF ingestion, page-aware chunks, hybrid BM25/dense-proxy retrieval, reciprocal-rank fusion, evidence cards, optional Ollama generation, and a professional React UI.

## At a glance

- **Search:** Page-aware PDF ingestion, BM25, optional dense retrieval with BGE-M3/Qdrant, and reciprocal-rank fusion.
- **Compare:** Separate evidence budgets for selected papers, citations linked to source pages, and abstention if evidence is missing.
- **Stack:** FastAPI, React, SQLite, Ollama, Docker Compose.

The [retrieval diagnostic](#lexical-dense-and-hybrid-retrieval) compares lexical, dense and hybrid rankings on 15 mixed-language lecture questions. It does not measure answer accuracy or performance on scientific papers.

## Reviewer walkthrough

1. Start the API and frontend. Upload two text-based PDFs through the workspace.
2. Use Search Explorer to inspect the retrieved excerpts and PDF page numbers.
3. Select both documents in Library and open Compare. Each paper receives its own evidence budget. If a selected paper has no matching evidence, the app reports the gap.

**Verification.** A synthetic two-PDF test checks page citations and comparison coverage. The [lexical diagnostic](benchmarks/lecture-bm25-results.json) found the labeled page for 4 of 15 questions in the top five chunks on a small mixed-language fixture. This measures document-scoped BM25 retrieval.

### Reproduce the local PDF walkthrough

With the optional ML dependencies installed and Ollama serving `bge-m3` and `qwen2.5:3b`, run from `backend`:

```powershell
$env:LIVE_RESEARCHMIND='1'
$env:OLLAMA_CPU_ONLY='1'
python -m pytest -q tests/test_live_local.py
```

Both live checks passed with disposable SQLite and Qdrant stores: indexed PDF search returned the expected document and page, and the comparison traced the synthetic counts 17 and 42 to their respective papers. This exercises the API on constructed inputs. It does not measure performance on real scientific papers or exercise browser controls.

## Run locally

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[test]"
uvicorn app.main:app --reload
```

In another shell:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`; API docs are at `http://localhost:8000/docs`.

## AI runtime

If Ollama reports a CUDA out-of-memory error, set `$env:OLLAMA_CPU_ONLY='1'` in PowerShell before starting the API. This runs embedding and generation on the CPU, uses a 2,048-token generation context, and can increase latency. Use a smaller retrieval depth with long passages in this mode.

Install Ollama and run `ollama pull qwen2.5:3b`. If Ollama is not available, uploads and retrieval remain functional and the UI clearly reports that generation is unavailable. BGE-M3/Qdrant are declared as an optional dependency path, not falsely claimed as active in this baseline.

## Testing

`cd backend; pytest`

The backend suite passed 18 tests in the existing local environment (with one opt-in live test skipped in the ordinary suite); FastAPI/Starlette and pytest-asyncio emitted deprecation warnings. The tests include lexical fallback, upload rollback and retrieval metric edge cases, but do not establish answer quality. The frontend production build also passed. No benchmark score is claimed without a completed evaluation run.

## CV description

Built ResearchMind AI, a local-first scientific RAG platform with secure PDF ingestion, page-level provenance, hybrid retrieval and RRF, evidence-grounded Ollama generation, FastAPI services, React UI, Docker Compose, and CI.

**Suggested GitHub topics:** `rag`, `fastapi`, `ollama`, `qdrant`, `research-assistant`, `information-retrieval`, `react`, `llmops`.

Runtime settings affect new uploads (chunk size and overlap), search and question retrieval (default top-k), and Ollama generation (model and temperature). Existing documents keep their original chunks; applying new chunk settings requires deleting and uploading those documents again. Reranking depends on the optional local model.

A separate opt-in smoke test (`$env:LIVE_RESEARCHMIND="1"; pytest tests/test_live_local.py -q`) used a synthetic PDF and temporary SQLite/Qdrant paths with local bge-m3 and qwen2.5:3b. PDF upload, vector indexing, a dense search result, page citation and model response completed. It is not a benchmark or a validation of generated claims. The regular suite also exercises two generated PDFs, lexical search, document filtering and comparison citations. When no relevant chunks are found, generation returns an explicit no-evidence message; comparisons require at least one retrieved chunk per selected paper. No independent QASPER evaluation has run.

Architecture: PDFs are parsed into page-aware chunks stored in SQLite; BM25 and optional Qdrant dense rankings are fused, optionally reranked, and supplied to Ollama. The React client talks to FastAPI. The local API has no authentication and should be used only on a trusted machine. UI smoke testing used an empty temporary library: settings persisted and a question returned the no-evidence message.

## Interface screenshot

The interface was captured with an empty temporary library.

![ResearchMind’s dark research workspace with the question composer and evidence panel](screenshots/researchmind-workspace.png)


Paper comparison gives each selected paper its own lexical evidence budget
within a maximum of 12 passages. This prevents a longer paper from consuming
the entire context. The comparison still abstains when a selected paper
supplies no matching passage. This is coverage control, and the generated
claims still require source review.

The lecture retrieval diagnostic in `benchmarks/lecture_retrieval.py` can
read the separately bundled Omar's Library lecture fixtures. On one run,
BM25 returned a labeled page in its top five chunks for 4 of 15 answerable
single-turn cases scoped to the labeled PDF. This mixed-language check
does not exercise dense retrieval, comparison generation, or QASPER.

### Lexical, dense, and hybrid retrieval

From the project root, run the following with local Ollama and bge-m3 installed.

```powershell
backend\.venv\Scripts\python.exe benchmarks/lecture_retrieval.py ../rag-agent/evaluation --dense
```

On the same 15 mixed-language questions, a labeled page appeared within the first five retrieved chunks as follows:

| Retrieval method | Known PDF (hits/15) | Full library (hits/15) |
| --- | ---: | ---: |
| BM25 | 4 | 3 |
| Dense (BGE-M3) | 14 | 10 |
| Hybrid (RRF) | 15 | 10 |

Add `--library` after `--dense` to rank all three PDFs for every question, requiring both the correct paper and the reference page. The runner scores in-memory embeddings using the application's fusion function. This small fixture evaluates page retrieval only; it does not measure generated answer quality, Qdrant behavior, or QASPER performance.

[Known-PDF results](benchmarks/lecture-ranking-results.json) · [Full-library results](benchmarks/lecture-library-results.json)

In Compare, each paper has its own evidence panel. Recognized inline
citations open the corresponding passage, with a link to the PDF page.
Passages and links help reviewers check the generated claims manually.

Paper comparison combines lexical and available dense results within each
selected paper. Each passage passed to generation carries the paper title
and PDF page when available. A regression test checks that comparison
retains passages from both selected papers even when neither passage
matches the lexical query. Claim accuracy still needs reviewer annotation.

Ollama returns comparison claims as JSON records with a section and a
short evidence label. The API reads the paper title from the matching passage
and builds the citation link. Invalid references or missing paper coverage
leave the retrieved passages available for review. This verifies reference coverage; readers still
need to check whether each cited passage supports its claim.

An opt-in comparison test uploads two synthetic PDFs to a temporary local
index and checks whether the model attributes both findings to their
respective page-one citations. From the backend folder, enable
`LIVE_RESEARCHMIND=1` in the environment and run
`python -m pytest tests/test_live_local.py -k comparison -q`.

In the local two-paper smoke test, Qwen 2.5 3B returned Alpha's sample of 17
and Beta's sample of 42 with valid references to page 1 of the respective
PDFs. The fixture verifies the upload-to-citation path for two synthetic
findings. It does not estimate accuracy on real scientific comparisons.

## Review guide — Compare two results without mixing up the sources

Index two papers with different results and ask for a side-by-side comparison. Remove evidence for one paper and repeat.

The FastAPI backend retrieves passages per paper. Verify the paper ID and page behind each result.

**Next experiment** — Build a reviewed cross-paper comparison set with contradictory results.

[Omar Elsayed](https://github.com/OmarElsayed09) · [Portfolio and contact](https://omar-elsayed-portfolio.vercel.app/#contact)

Check the license terms for the code, datasets and models separately before redistribution.
