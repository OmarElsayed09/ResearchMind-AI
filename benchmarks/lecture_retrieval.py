"""Measure BM25 page hit@5 on the shared, pre-labeled lecture fixture."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ingestion.pdf import parse_pdf
from app.retrieval.hybrid import rrf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path, help="Omar's Library evaluation folder")
    args = parser.parse_args()
    cases = json.loads((args.fixture / "lecture_cases.json").read_text(encoding="utf-8"))
    papers = {}
    for number in {case[1] for case in cases}:
        _, chunks = parse_pdf(args.fixture / "lectures" / f"MIT18_06S10_L{number:02}.pdf")
        papers[number] = [dict(chunk, id=f"{number}-{i}") for i, chunk in enumerate(chunks)]
    results = []
    for split, number, question, _, pages, *context in cases:
        if not pages or context:
            continue
        retrieved = [hit["page"] for hit in rrf(question, papers[number], 5)]
        results.append({"split": split, "paper": number, "question": question, "expected_pages": pages,
                        "retrieved_pages": retrieved, "hit": bool(set(retrieved) & set(pages))})
    print(json.dumps({"hits": sum(row["hit"] for row in results), "cases": len(results),
                      "details": results}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
