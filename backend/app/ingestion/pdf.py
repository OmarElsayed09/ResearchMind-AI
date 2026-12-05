import re
from pathlib import Path
import pymupdf

def chunk_text(text, page, size=900, overlap=150):
    text=re.sub(r'\s+', ' ', text).strip(); out=[]; start=0
    while start < len(text):
        end=min(len(text),start+size); boundary=text.rfind('. ',start,end)
        if boundary>start+size//2: end=boundary+1
        piece=text[start:end].strip()
        if piece: out.append({'text':piece,'page':page,'section':None})
        if end >= len(text): break
        start=max(end-overlap,start+1)
    return out
def parse_pdf(path: Path, size=900, overlap=150):
    try: doc=pymupdf.open(path)
    except Exception as e: raise ValueError('The uploaded file is not a readable PDF.') from e
    with doc:
        chunks = []
        for number, page in enumerate(doc, 1):
            chunks.extend(chunk_text(page.get_text('text'), number, size, overlap))
        if not chunks:
            raise ValueError('No extractable text was found in this PDF.')
        return len(doc), chunks
