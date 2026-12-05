from fastapi.testclient import TestClient
from app.main import app, vector_index
from app.db import store
import app.main as main
import hashlib


def test_health(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    with TestClient(app) as client:
        assert client.get('/health/live').json()['status'] == 'live'


def test_save_turn_persists_conversation(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    store.init_db()
    conversation_id = store.save_turn(None, 'Question?', 'Answer', [])
    assert store.conversation_exists(conversation_id)
    assert [message['content'] for message in store.conversation_messages(conversation_id)] == ['Question?', 'Answer']


def test_upload_reports_lexical_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    monkeypatch.setattr(vector_index, 'index', lambda chunks: False)
    monkeypatch.setattr(main, 'parse_pdf', lambda path, size, overlap: (1, [{'text': 'Example', 'page': 1}]))
    with TestClient(app) as client:
        response = client.post('/api/v1/documents/upload', files={'file': ('paper.pdf', b'%PDF-example', 'application/pdf')})
        assert response.status_code == 201
        assert response.json()['status'] == 'lexical'
        assert client.get('/api/v1/documents').json()['items'][0]['status'] == 'lexical'


def test_upload_rejects_oversized_pdf(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(main, 'MAX_UPLOAD_BYTES', 8)
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    with TestClient(app) as client:
        response = client.post('/api/v1/documents/upload', files={'file': ('large.pdf', b'%PDF-too-large', 'application/pdf')})
        assert response.status_code == 400
        assert client.get('/api/v1/documents').json()['items'] == []


def test_upload_preserves_preexisting_untracked_file(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    upload_dir = tmp_path / 'uploads'
    monkeypatch.setattr(main, 'UPLOAD_DIR', upload_dir)
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    content = b'%PDF-existing'
    upload_dir.mkdir()
    target = upload_dir / (hashlib.sha256(content).hexdigest() + '.pdf')
    target.write_bytes(b'keep this file')
    with TestClient(app) as client:
        response = client.post('/api/v1/documents/upload', files={'file': ('paper.pdf', content, 'application/pdf')})
        assert response.status_code == 409
        assert target.read_bytes() == b'keep this file'
        assert client.get('/api/v1/documents').json()['items'] == []


def test_upload_failure_rolls_back_metadata_and_file(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    upload_dir = tmp_path / 'uploads'
    monkeypatch.setattr(main, 'UPLOAD_DIR', upload_dir)
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    monkeypatch.setattr(vector_index, 'index', lambda chunks: False)
    monkeypatch.setattr(vector_index, 'delete_document', lambda doc_id: None)
    monkeypatch.setattr(main, 'parse_pdf', lambda path, size, overlap: (1, [{'text': 'Example', 'page': 1}]))
    def fail_status(*args):
        raise RuntimeError('test failure')
    monkeypatch.setattr(main, 'set_index_status', fail_status)
    with TestClient(app) as client:
        response = client.post('/api/v1/documents/upload', files={'file': ('paper.pdf', b'%PDF-test', 'application/pdf')})
        assert response.status_code == 422
        assert client.get('/api/v1/documents').json()['items'] == []
        assert list(upload_dir.iterdir()) == []


def test_settings_apply_to_upload_and_search(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    monkeypatch.setattr(vector_index, 'index', lambda chunks: False)
    seen = {}
    def parse(path, size, overlap):
        seen['chunking'] = (size, overlap)
        return 1, [{'text': 'Example', 'page': 1}]
    monkeypatch.setattr(main, 'parse_pdf', parse)
    def search(query, limit, ids):
        seen['limit'] = limit
        return []
    monkeypatch.setattr(vector_index, 'search', search)
    with TestClient(app) as client:
        assert client.put('/api/v1/settings', json={'chunk_size': 400, 'chunk_overlap': 50, 'retrieval_top_k': 3}).json()['reindex_required']
        assert client.put('/api/v1/settings', json={'chunk_overlap': 400}).status_code == 422
        assert client.post('/api/v1/documents/upload', files={'file': ('paper.pdf', b'%PDF-test', 'application/pdf')}).status_code == 201
        assert seen['chunking'] == (400, 50)
        assert client.post('/api/v1/search', json={'question': 'Example'}).status_code == 200
        assert seen['limit'] == 9
        assert client.post('/api/v1/search', json={'question': 'Example', 'top_k': 2}).status_code == 200
        assert seen['limit'] == 6


def test_generation_uses_model_and_temperature(monkeypatch):
    import asyncio
    from app.generation import answer
    seen = {}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'response': 'ok'}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, json):
            seen.update(json)
            return Response()
    monkeypatch.setattr(answer.httpx, 'AsyncClient', Client)
    assert asyncio.run(answer.generate('Question', [{'id': 'a', 'text': 'Evidence'}], {'ollama_model': 'test-model', 'temperature': 0.7})) == 'ok'
    assert seen['model'] == 'test-model'
    assert seen['options']['temperature'] == 0.7


def test_empty_evidence_does_not_call_model(monkeypatch):
    import asyncio
    from app.generation import answer
    def fail(*args, **kwargs):
        raise AssertionError("model must not be called without evidence")
    monkeypatch.setattr(answer.httpx, 'AsyncClient', fail)
    result = asyncio.run(answer.generate('Question', []))
    assert 'No relevant evidence' in result


def test_compare_requires_evidence_for_each_document(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    monkeypatch.setattr(main, 'documents', lambda: [{'id': 'a'}, {'id': 'b'}])
    monkeypatch.setattr(main, 'all_chunks', lambda ids: [])
    def fail(*args, **kwargs):
        raise AssertionError('must not generate a comparison with missing evidence')
    monkeypatch.setattr(main, 'generate', fail)
    with TestClient(app) as client:
        response = client.post('/api/v1/research/compare', json={'document_ids': ['a', 'b']})
    assert response.status_code == 200
    assert 'Insufficient retrieved evidence' in response.json()['analysis']


def test_pdf_upload_search_and_comparison_with_page_citations(monkeypatch, tmp_path):
    import fitz
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(main, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    monkeypatch.setattr(vector_index, 'index', lambda chunks: False)
    monkeypatch.setattr(vector_index, 'search', lambda *args: {})
    async def fake_generate(question, hits, config):
        return 'Response generated from retrieved test evidence.'
    monkeypatch.setattr(main, 'generate', fake_generate)
    def pdf(text):
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), text)
        data = doc.tobytes()
        doc.close()
        return data
    with TestClient(app) as client:
        ids = []
        for name, text in [('alpha.pdf', 'Methodology uses randomized trials. Results show improvement.'),
                           ('beta.pdf', 'Methodology uses cohort studies. Results show limitations.')]:
            response = client.post('/api/v1/documents/upload', files={'file': (name, pdf(text), 'application/pdf')})
            assert response.status_code == 201, response.text
            ids.append(response.json()['id'])
        preview = client.get(f'/api/v1/documents/{ids[0]}/pdf')
        assert preview.status_code == 200
        assert preview.headers['content-type'] == 'application/pdf'
        assert preview.content.startswith(b'%PDF')
        assert client.get('/api/v1/documents/unknown/pdf').status_code == 404
        search = client.post('/api/v1/search', json={'question': 'randomized trials', 'document_ids': [ids[0]]}).json()
        assert search['results'][0]['page_number'] == 1
        assert search['results'][0]['document_id'] == ids[0]
        result = client.post('/api/v1/research/compare', json={'document_ids': ids}).json()
        assert {item['document_id'] for item in result['citations']} == set(ids)
        assert all(item['page_number'] == 1 for item in result['citations'])


def test_empty_library_does_not_start_vector_search(monkeypatch, tmp_path):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.db')
    monkeypatch.setattr(vector_index, 'connect', lambda: False)
    def fail(*args):
        raise AssertionError('empty library should not start embeddings')
    monkeypatch.setattr(vector_index, 'search', fail)
    with TestClient(app) as client:
        search = client.post('/api/v1/search', json={'question': 'What is in the paper?'})
        answer = client.post('/api/v1/research/ask', json={'question': 'What is in the paper?'})
    assert search.json()['results'] == []
    assert 'No relevant evidence' in answer.json()['answer']


def test_compare_reserves_evidence_for_shorter_paper(monkeypatch):
    import asyncio
    papers = [{'id': 'long'}, {'id': 'short'}]
    chunks = [
        {'id': f'long-{n}', 'document_id': 'long', 'text': 'methodology findings limitations results',
         'title': 'Long', 'page_number': n + 1}
        for n in range(15)
    ] + [{'id': 'short-1', 'document_id': 'short', 'text': 'results', 'title': 'Short', 'page_number': 1}]
    monkeypatch.setattr(main, 'documents', lambda: papers)
    monkeypatch.setattr(main, 'all_chunks', lambda ids: chunks)
    monkeypatch.setattr(main, 'get_settings', lambda: {})
    async def generate(question, evidence, config):
        return 'Comparison generated.'
    monkeypatch.setattr(main, 'generate', generate)
    result = asyncio.run(main.compare(main.Compare(document_ids=['long', 'short'])))
    assert 'did not produce valid references' in result['analysis']
    assert {citation['document_id'] for citation in result['citations']} == {'long', 'short'}


def test_comparison_uses_dense_passages_scoped_to_each_paper(monkeypatch):
    import asyncio
    papers = [{'id': 'a'}, {'id': 'b'}]
    chunks = [
        {'id': key, 'document_id': key, 'text': 'Ablation changed the outcome.',
         'title': key, 'page_number': 1}
        for key in ('a', 'b')
    ]
    queried = []
    def search(_query, _limit, ids):
        queried.append(ids)
        return {ids[0]: 0.9}

    async def generate(_prompt, evidence, _settings):
        assert {hit['document_id'] for hit in evidence} == {'a', 'b'}
        assert [hit['citation_label'] for hit in evidence] == ['E1', 'E2']
        assert _settings['response_schema']['type'] == 'object'
        return '{"claims":[{"category":"Findings","claim":"Alpha evidence","evidence":"E1"},{"category":"Findings","claim":"Beta evidence","evidence":"E2"}]}'

    monkeypatch.setattr(main, 'documents', lambda: papers)
    monkeypatch.setattr(main, 'all_chunks', lambda ids: chunks)
    monkeypatch.setattr(main, 'get_settings', lambda: {})
    monkeypatch.setattr(main.vector_index, 'search', search)
    monkeypatch.setattr(main, 'generate', generate)
    result = asyncio.run(main.compare(main.Compare(document_ids=['a', 'b'])))
    assert queried == [['a'], ['b']]
    assert len(result['citations']) == 2
    assert result['analysis'].splitlines() == ['Findings', '- a: Alpha evidence [a]', '- b: Beta evidence [b]']


def test_comparison_rejects_unknown_reference_even_when_other_papers_are_cited():
    import json
    references = {
        'E1': {'id': 'one', 'document_id': 'a', 'title': 'Paper A'},
        'E2': {'id': 'two', 'document_id': 'b', 'title': 'Paper B'},
    }
    claims = [{'category': 'Findings', 'claim': 'Finding', 'evidence': key}
              for key in ('E1', 'E2', 'E99')]
    result = main.render_comparison(json.dumps({'claims': claims}), references, {'a', 'b'}, ('Findings',))
    assert 'did not produce valid references' in result
    assert '[one]' not in result
