"""Optional BGE-M3/Qdrant adapter with a truthful lexical fallback."""
from __future__ import annotations
from functools import lru_cache
import httpx
from app.core.config import EMBEDDING_MODEL, OLLAMA_CPU_ONLY, OLLAMA_URL, QDRANT_PATH, QDRANT_URL, VECTOR_COLLECTION

@lru_cache(maxsize=1)
def _encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBEDDING_MODEL)

def _embed(inputs: list[str]) -> list[list[float]]:
    """Prefer the already-running Ollama bge-m3 model; fall back to sentence-transformers."""
    try:
        payload = {'model': 'bge-m3:latest', 'input': inputs}
        if OLLAMA_CPU_ONLY:
            payload['options'] = {'num_gpu': 0}
        response = httpx.post(f'{OLLAMA_URL}/api/embed', json=payload, timeout=90)
        response.raise_for_status(); return response.json()['embeddings']
    except Exception:
        return _encoder().encode(inputs, normalize_embeddings=True).tolist()

class VectorIndex:
    def __init__(self): self._client = None; self.available = False
    def connect(self):
        try:
            from qdrant_client import QdrantClient
            self._client = QdrantClient(url=QDRANT_URL) if QDRANT_URL else QdrantClient(path=QDRANT_PATH)
            self.available = True
        except ImportError: self.available = False
        return self.available
    def _ensure_collection(self, size: int):
        from qdrant_client.models import Distance, VectorParams
        if not self._client.collection_exists(VECTOR_COLLECTION): self._client.create_collection(VECTOR_COLLECTION, vectors_config=VectorParams(size=size, distance=Distance.COSINE))
    def index(self, chunks: list[dict]):
        if not self.available or not chunks: return False
        try:
            from qdrant_client.models import PointStruct
            vectors = _embed([x['text'] for x in chunks]); self._ensure_collection(len(vectors[0]))
            self._client.upsert(VECTOR_COLLECTION, [PointStruct(id=x['id'], vector=v, payload={'document_id':x['document_id']}) for x,v in zip(chunks,vectors)], wait=True); return True
        except Exception: return False
    def search(self, query: str, limit: int, document_ids: list[str] | None = None):
        if not self.available: return {}
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchAny
            vector = _embed([query])[0]; filt=Filter(must=[FieldCondition(key='document_id', match=MatchAny(any=document_ids))]) if document_ids else None
            hits=self._client.query_points(VECTOR_COLLECTION, query=vector, query_filter=filt, limit=limit).points
            return {str(x.id):float(x.score) for x in hits}
        except Exception: return {}
    def delete_document(self, document_id: str):
        if not self.available: return
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            self._client.delete(VECTOR_COLLECTION, points_selector=Filter(must=[FieldCondition(key='document_id', match=MatchValue(value=document_id))]), wait=True)
        except Exception: pass

vector_index = VectorIndex()
