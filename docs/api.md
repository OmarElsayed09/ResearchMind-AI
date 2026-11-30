# API

The interactive OpenAPI contract is exposed at `/docs` once the backend runs.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/documents/upload` | Validate, extract, chunk, and index a PDF |
| `GET /api/v1/documents` | List indexed documents |
| `DELETE /api/v1/documents/{id}` | Remove document metadata and chunks |
| `POST /api/v1/search` | Return dense-proxy, BM25, and RRF scores for retrieved chunks |
| `POST /api/v1/research/ask` | Grounded local-generation answer and structured citations |
| `GET`, `PUT /api/v1/settings` | Runtime controls; chunk changes identify required reindexing |
| `GET /api/v1/evaluation/results` | Real evaluation run records, empty until a run executes |
| `GET /health/live`, `/health/ready` | Container health endpoints |
