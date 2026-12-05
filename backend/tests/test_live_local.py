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


def test_live_comparison_preserves_two_paper_provenance(monkeypatch, tmp_path):
    import re
    import fitz
    from fastapi.testclient import TestClient
    import app.main as main
    from app.db import store
    import app.embeddings.vector_index as vi

    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'research.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(vi, 'QDRANT_PATH', str(tmp_path / 'qdrant'))
    monkeypatch.setattr(vi, 'QDRANT_URL', '')
    ids = {}
    try:
        with TestClient(main.app) as client:
            for paper, value in [('Alpha', 17), ('Beta', 42)]:
                with fitz.open() as pdf:
                    pdf.new_page().insert_textbox(
                        fitz.Rect(50, 50, 550, 300),
                        f'{paper} trial. Methodology: controlled laboratory test. '
                        f'Results: the sample contained {value} widgets. '
                        'Limitation: one laboratory.',
                    )
                    upload = client.post('/api/v1/documents/upload', files={
                        'file': (f'{paper}.pdf', pdf.tobytes(), 'application/pdf')
                    })
                assert upload.status_code == 201, upload.text
                assert upload.json()['status'] == 'indexed'
                ids[paper] = upload.json()['id']
            response = client.post('/api/v1/research/compare', json={'document_ids': list(ids.values())})
            assert response.status_code == 200, response.text
            data = response.json()
            print(data['analysis'])
            references = {source['chunk_id']: source for source in data['citations']}
            cited = {key for key in re.findall(r'\[([^\]]+)\]', data['analysis']) if key in references}
            for paper, value in [('Alpha', '17'), ('Beta', '42')]:
                assert any(
                    value in line and any(
                        f'[{key}]' in line and references[key]['document_id'] == ids[paper]
                        and references[key]['page_number'] == 1
                        for key in cited
                    )
                    for line in data['analysis'].splitlines()
                ), data['analysis']
    finally:
        if vi.vector_index._client is not None:
            vi.vector_index._client.close()
            vi.vector_index._client = None
            vi.vector_index.available = False
