"""Download, inspect, and normalize QASPER without mixing benchmark evidence with PDF pages."""
from __future__ import annotations
import argparse, json
from collections import Counter
from pathlib import Path

def main():
    p=argparse.ArgumentParser(); p.add_argument('--output',default='../prepared/qasper_summary.json'); args=p.parse_args()
    try: from datasets import load_dataset
    except ImportError as e: raise SystemExit('Install `datasets` first: pip install datasets') from e
    ds=load_dataset('allenai/qasper')
    report={'splits':{},'warnings':['QASPER evidence references paragraphs/sections, not PDF pages.']}
    for split, rows in ds.items():
        lengths=[]; questions=0; missing=0; types=Counter()
        for row in rows:
            questions+=len(row.get('qas',[]) or []); lengths.append(len(str(row.get('full_text',''))))
            missing+=sum(not q.get('question') for q in (row.get('qas',[]) or []))
            for q in row.get('qas',[]) or []: types['unanswerable' if q.get('answers',{}).get('unanswerable') else 'answerable']+=1
        report['splits'][split]={'papers':len(rows),'questions':questions,'mean_document_chars':sum(lengths)/max(len(lengths),1),'missing_questions':missing,'answer_types':dict(types)}
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2),encoding='utf8'); print(out)
if __name__=='__main__': main()
