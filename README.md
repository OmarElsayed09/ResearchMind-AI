# ResearchMind AI

Local-first scientific-paper RAG workspace with PDF ingestion, page-aware chunks, hybrid BM25/dense-proxy retrieval, reciprocal-rank fusion, evidence cards, optional Ollama generation, and a professional React UI.

## Reviewer walkthrough

1. Start the API and frontend. Upload two text-based PDFs through the workspace.
2. Use Search Explorer to inspect the retrieved excerpts and PDF page numbers.
3. Select both documents in Library and open Compare. Each paper receives its own evidence budget. If a selected paper has no matching evidence, the app reports the gap.

**Verification.** A synthetic two-PDF test checks page citations and comparison coverage. The [lexical diagnostic](benchmarks/lecture-bm25-results.json) found the labeled page for 4 of 15 questions in the top five chunks on a small mixed-language fixture. This measures document-scoped BM25 retrieval.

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

![ResearchMind interface with no indexed papers](screenshots/local-empty-library.jpg)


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
