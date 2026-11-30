from app.evaluation.metrics import retrieval_metrics
def test_retrieval_metrics():
    result=retrieval_metrics(['a','b'],['b'],2)
    assert result['recall@2']==1 and result['mrr']==0.5

def test_duplicate_retrieval_does_not_inflate_recall_or_ndcg():
    result = retrieval_metrics(['a', 'a', 'a'], ['a', 'a', 'b'], 3)
    assert result['recall@3'] == 0.5
    assert result['precision@3'] == 1 / 3
    assert 0 <= result['ndcg@3'] <= 1

def test_invalid_k_rejected():
    import pytest
    with pytest.raises(ValueError):
        retrieval_metrics(['a'], ['a'], 0)
