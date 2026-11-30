import app.main as main


def test_analytics_counts_only_vector_indexed_documents(monkeypatch):
    monkeypatch.setattr(main, 'documents', lambda: [{'status': 'indexed'}, {'status': 'lexical'}])
    monkeypatch.setattr(main.vector_index, 'available', False)
    result = main.analytics()
    assert result['documents'] == 2
    assert result['indexed_documents'] == 1
    assert result['embedding_model'] is None
