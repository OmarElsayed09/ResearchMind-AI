"""Rank only chunks actually returned by a retriever."""
import math
import re
from collections import Counter


def tokens(text):
    return re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE)


def bm25(query, docs):
    terms = tokens(query)
    corpus = [tokens(doc["text"]) for doc in docs]
    count = len(corpus)
    average_length = sum(map(len, corpus)) / max(count, 1) or 1
    frequencies = Counter(term for row in corpus for term in set(row))
    scores = []
    for row in corpus:
        counts = Counter(row)
        length_factor = 1.2 * (0.25 + 0.75 * len(row) / average_length)
        scores.append(sum(
            math.log1p((count - frequencies[term] + 0.5) / (frequencies[term] + 0.5))
            * counts[term] * 2.2 / (counts[term] + length_factor)
            for term in terms if counts[term]
        ))
    return scores


def rank_stages(query, docs, limit, dense_scores=None):
    dense_scores = dense_scores or {}
    by_id = {doc["id"]: doc for doc in docs}
    sparse_scores = dict(zip(by_id, bm25(query, docs)))
    sparse = sorted((key for key in by_id if sparse_scores[key] > 0),
                    key=sparse_scores.get, reverse=True)[:limit]
    dense = sorted((key for key in dense_scores if key in by_id and math.isfinite(dense_scores[key])),
                   key=dense_scores.get, reverse=True)[:limit]
    fusion = Counter()
    for ranking in (sparse, dense):
        for rank, key in enumerate(ranking, 1):
            fusion[key] += 1 / (60 + rank)
    rows = {
        key: {**by_id[key], "chunk_id": key, "supporting_text": by_id[key]["text"],
              "section": by_id[key].get("section_title"), "bm25_score": sparse_scores[key],
              "dense_score": dense_scores.get(key), "hybrid_score": score}
        for key, score in fusion.items()
    }
    return {
        "bm25": [rows[key] for key in sparse],
        "dense": [rows[key] for key in dense],
        "hybrid": [rows[key] for key, _ in fusion.most_common(limit)],
        "reranked": [],
    }


def rrf(query, docs, limit=8, dense_scores=None):
    return rank_stages(query, docs, limit, dense_scores)["hybrid"]
