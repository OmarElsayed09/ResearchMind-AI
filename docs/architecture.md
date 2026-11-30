# Architecture

```mermaid
flowchart LR
 PDF[PDF upload] --> Parse[PyMuPDF parsing & chunking]
 Parse --> Store[(Local metadata store)]
 Parse --> Hybrid[BM25 + dense retrieval]
 Hybrid --> RRF[Reciprocal rank fusion]
 RRF --> LLM[Ollama / Qwen]
 LLM --> UI[React evidence chat]
```

The current local development profile stores metadata in SQLite and uses a deterministic dense-proxy fallback. Its adapter boundary is deliberately isolated so Qdrant and BGE-M3 can be enabled after installing the optional ML dependencies. QASPER evaluation is intentionally not reported until its data pipeline executes.
