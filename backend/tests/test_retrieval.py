from app.retrieval.hybrid import rrf
def test_hybrid_ranks_matching_chunk_first():
    docs=[{'id':'a','text':'Neural networks learn images.'},{'id':'b','text':'Plants need water.'}]
    assert rrf('neural images',docs,1)[0]['id']=='a'
