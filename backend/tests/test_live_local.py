"""Opt-in local integration: temporary storage and synthetic PDFs, no downloads."""
import os
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(os.getenv("LIVE_RESEARCHMIND") != "1", reason="requires local Ollama and Qdrant")


def test_local_qdrant_ollama_and_pdf_api(monkeypatch, tmp_path):
    import fitz
    from fastapi.testclient import TestClient
    from app.db import store
    import app.main as main
    from app.embeddings.vector_index import vector_index
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'research.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    # Point Qdrant to a disposable local path before the startup hook.
    import app.embeddings.vector_index as vi
    monkeypatch.setattr(vi, 'QDRANT_PATH', str(tmp_path / 'qdrant'))
    monkeypatch.setattr(vi, 'QDRANT_URL', '')
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), 'The sample experiment studied blue widgets. The measured sample contained 17 widgets.')
    pdf = doc.tobytes()
    doc.close()
    with TestClient(main.app) as client:
        response = client.post('/api/v1/documents/upload', files={'file': ('synthetic.pdf', pdf, 'application/pdf')})
        assert response.status_code == 201, response.text
        assert response.json()['status'] == 'indexed'
        document_id = response.json()['id']
        result = client.post('/api/v1/search', json={'question': 'How many blue widgets were measured?', 'document_ids': [document_id]}).json()
        assert result['results'][0]['page_number'] == 1
        assert result['results'][0]['document_id'] == document_id
        assert result['results'][0]['dense_score'] is not None
        result = client.post('/api/v1/research/ask', json={'question': 'How many blue widgets were measured?', 'document_ids': [document_id]}).json()
        assert result['citations'][0]['page_number'] == 1
        assert 'unavailable' not in result['answer'].lower()
    if vector_index._client is not None:
        vector_index._client.close()
        vector_index._client = None
