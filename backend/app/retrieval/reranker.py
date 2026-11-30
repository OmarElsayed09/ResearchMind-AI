"""Lazy, memory-conscious cross-encoder reranking."""
from __future__ import annotations
from functools import lru_cache

@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import CrossEncoder
    return CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2', max_length=384)

def rerank(query: str, candidates: list[dict], enabled: bool = False) -> list[dict]:
    if not enabled or not candidates: return candidates
    try:
        scores = _model().predict([(query, item['text']) for item in candidates])
        return [{**item, 'rerank_score': round(float(score), 5)} for item, score in sorted(zip(candidates, scores), key=lambda p:p[1], reverse=True)]
    except Exception:
        # Retrieval remains available if a constrained machine cannot load the optional model.
        return candidates
