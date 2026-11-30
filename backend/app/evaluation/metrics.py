import math


def _relevant(retrieved, expected):
    expected = set(expected)
    seen = set()
    flags = []
    for item in retrieved:
        flags.append(item in expected and item not in seen)
        seen.add(item)
    return flags
def retrieval_metrics(retrieved_ids:list[str], evidence_ids:list[str], k:int=10):
    if k < 1:
        raise ValueError('k must be positive')
    flags=_relevant(retrieved_ids[:k], evidence_ids); total=len(set(evidence_ids))
    precision=sum(flags)/max(len(flags),1); recall=sum(flags)/max(total,1)
    first=next((i for i,v in enumerate(flags,1) if v),None); mrr=1/first if first else 0
    dcg=sum(v/math.log2(i+1) for i,v in enumerate(flags,1)); ideal=sum(1/math.log2(i+1) for i in range(1,min(total,k)+1)); ndcg=dcg/ideal if ideal else None
    return {f'recall@{k}':recall,f'precision@{k}':precision,'mrr':mrr,f'ndcg@{k}':ndcg}
