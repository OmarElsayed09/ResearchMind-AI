"""Measure lexical, dense and hybrid page hit@5 on the shared, pre-labeled lecture fixture."""
import argparse
import json
from math import dist

import httpx
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ingestion.pdf import parse_pdf
from app.retrieval.hybrid import rank_stages


def embed(texts):
    vectors = []
    with httpx.Client(timeout=120) as client:
        for start in range(0, len(texts), 16):
            response = client.post("http://127.0.0.1:11434/api/embed", json={
                "model": "bge-m3:latest", "input": texts[start:start + 16], "truncate": False,
            })
            response.raise_for_status()
            vectors.extend(response.json()["embeddings"])
    if len(vectors) != len(texts):
        raise ValueError("Ollama returned an unexpected embedding count")
    return vectors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="Omar's Library evaluation folder")
    parser.add_argument("--dense", action="store_true", help="Compare rankings with installed local bge-m3")
    parser.add_argument("--library", action="store_true", help="Search every PDF for each question")
    args = parser.parse_args()
    cases = json.loads((args.fixture / "lecture_cases.json").read_text(encoding="utf-8"))
    papers = {}
    for number in {case[1] for case in cases}:
        _, chunks = parse_pdf(args.fixture / "lectures" / f"MIT18_06S10_L{number:02}.pdf")
        papers[number] = [dict(chunk, id=f"{number}-{i}", paper=number) for i, chunk in enumerate(chunks)]
    eligible = [case for case in cases if case[4] and not case[5:]]
    query_vectors = embed([case[2] for case in eligible]) if args.dense else []
    paper_vectors = {
        number: embed([chunk["text"] for chunk in chunks])
        for number, chunks in papers.items()
    } if args.dense else {}
    methods = ("bm25", "dense", "hybrid") if args.dense else ("bm25",)
    results = []
    for index, (split, number, question, _, pages) in enumerate(eligible):
        scope = sorted(papers) if args.library else [number]
        chunks = [chunk for paper in scope for chunk in papers[paper]]
        # Ollama returns unit vectors, so Euclidean distance preserves cosine ranking.
        dense = {
            chunk["id"]: -dist(query_vectors[index], vector)
            for chunk, vector in zip(chunks, (vector for paper in scope for vector in paper_vectors[paper]))
        } if args.dense else {}
        stages = rank_stages(question, chunks, 5, dense)
        rankings = {method: [{"paper": hit["paper"], "page": hit["page"]} for hit in stages[method]] for method in methods}
        results.append({"split": split, "paper": number, "question": question, "expected_pages": pages,
                        "retrieved_pages": rankings,
                        "hit": {method: any(hit["paper"] == number and hit["page"] in pages for hit in ranking) for method, ranking in rankings.items()}})
    print(json.dumps({"scope": "library" if args.library else "known-paper", "top_k": 5, "hits": {method: sum(row["hit"][method] for row in results)
                                          for method in methods},
                      "cases": len(results), "details": results}, ensure_ascii=True, indent=2))



if __name__ == "__main__":
    main()
