import json
import logging
from fastapi.responses import FileResponse
import hashlib, shutil, time
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.core.config import UPLOAD_DIR, MAX_UPLOAD_BYTES, EMBEDDING_MODEL
from app.db.store import init_db, add_document, documents, get_document, delete_document, all_chunks, get_settings, save_settings, save_turn, conversation_exists, conversation_messages, recent_conversations, set_index_status
from app.ingestion.pdf import parse_pdf
from app.retrieval.hybrid import rrf
from app.embeddings.vector_index import vector_index
from app.retrieval.reranker import rerank
from app.generation.answer import generate

logger = logging.getLogger(__name__)

app=FastAPI(title='ResearchMind AI',version='0.1.0'); app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173'],allow_methods=['*'],allow_headers=['*'])
@app.on_event('startup')
def startup(): init_db(); UPLOAD_DIR.mkdir(parents=True,exist_ok=True); vector_index.connect()
class Ask(BaseModel): question:str=Field(min_length=3,max_length=2000); document_ids:list[str]|None=None; top_k:int|None=Field(default=None,ge=1,le=20); conversation_id:str|None=None
class Compare(BaseModel): document_ids:list[str]=Field(min_length=2,max_length=8)
class Settings(BaseModel): ollama_model:str|None=None; chunk_size:int|None=Field(default=None,ge=200,le=3000); chunk_overlap:int|None=Field(default=None,ge=0,le=800); retrieval_top_k:int|None=Field(default=None,ge=1,le=20); reranking:bool|None=None; temperature:float|None=Field(default=None,ge=0,le=2)
@app.get('/health/live')
def live(): return {'status':'live'}
@app.get('/health/ready')
def ready(): return {'status':'ready','documents':len(documents())}
@app.get('/api/v1/documents')
def list_documents(): return {'items':documents()}
@app.get('/api/v1/documents/{document_id}')
def document(document_id:str):
    d=get_document(document_id)
    if not d: raise HTTPException(404,'Document not found')
    return d
@app.post('/api/v1/documents/upload',status_code=201)
async def upload(file:UploadFile=File(...)):
    if file.content_type not in ('application/pdf','application/x-pdf') or not (file.filename or '').lower().endswith('.pdf'): raise HTTPException(415,'Only PDF files are accepted')
    safe=Path(file.filename).name
    content=await file.read(MAX_UPLOAD_BYTES + 1)
    if not content.startswith(b'%PDF') or len(content)>MAX_UPLOAD_BYTES: raise HTTPException(400,'Invalid or oversized PDF')
    sha=hashlib.sha256(content).hexdigest(); target=UPLOAD_DIR / f'{sha}.pdf'
    if any(d['sha256']==sha for d in documents()): raise HTTPException(409,'Duplicate document')
    try:
        with target.open('xb') as output:
            output.write(content)
    except FileExistsError:
        raise HTTPException(409, 'A file with this content already exists in the upload directory')
    doc_id = None
    try:
        config=get_settings(); pages,chunks=parse_pdf(target, config['chunk_size'], config['chunk_overlap']); doc_id=add_document(safe,sha,pages,chunks)
        indexed=vector_index.index(all_chunks([doc_id]))
        status='indexed' if indexed else 'lexical'
        set_index_status(doc_id,status)
    except Exception as e:
        logger.exception('PDF processing failed')
        if doc_id is not None:
            vector_index.delete_document(doc_id)
            delete_document(doc_id)
        target.unlink(missing_ok=True)
        raise HTTPException(422, 'Unable to process document') from e
    return {'id':doc_id,'pages':pages,'chunks':len(chunks),'status':status}
@app.get('/api/v1/documents/{document_id}/pdf')
def preview_pdf(document_id: str):
    document = get_document(document_id)
    if not document:
        raise HTTPException(404, 'Document not found')
    path = UPLOAD_DIR / f"{document['sha256']}.pdf"
    if not path.is_file():
        raise HTTPException(404, 'PDF file not found')
    return FileResponse(path, media_type='application/pdf',
                        headers={'X-Content-Type-Options': 'nosniff'})


@app.delete('/api/v1/documents/{document_id}',status_code=204)
def remove(document_id:str):
    document=get_document(document_id)
    if not document: raise HTTPException(404,'Document not found')
    vector_index.delete_document(document_id)
    delete_document(document_id)
    (UPLOAD_DIR / f"{document['sha256']}.pdf").unlink(missing_ok=True)
@app.post('/api/v1/search')
def search(body:Ask):
    started=time.perf_counter(); config=get_settings(); top_k=body.top_k or config['retrieval_top_k']; docs=all_chunks(body.document_ids); dense=vector_index.search(body.question,top_k * 3,body.document_ids) if docs else {}; hits=rrf(body.question,docs,top_k,dense); hits=rerank(body.question,hits,config['reranking'])
    return {'query':body.question,'results':hits,'latency_ms':round((time.perf_counter()-started)*1000,2)}
@app.post('/api/v1/research/ask')
async def ask(body:Ask):
    if body.conversation_id and not conversation_exists(body.conversation_id): raise HTTPException(404,'Conversation not found')
    config=get_settings(); top_k=body.top_k or config['retrieval_top_k']; docs=all_chunks(body.document_ids); dense=vector_index.search(body.question,top_k * 3,body.document_ids) if docs else {}; hits=rerank(body.question,rrf(body.question,docs,top_k,dense),config['reranking'])
    answer=await generate(body.question,hits,config)
    citations=[{'document_id':x['document_id'],'chunk_id':x['id'],'title':x['title'],'section':x['section_title'],'page_number':x['page_number'],'supporting_text':x['text']} for x in hits]
    conversation_id=save_turn(body.conversation_id,body.question,answer,citations)
    return {'answer':answer,'citations':citations,'evidence_count':len(citations),'conversation_id':conversation_id}
@app.get('/api/v1/conversations')
def list_conversations(): return {'items':recent_conversations()}
@app.get('/api/v1/conversations/{conversation_id}')
def get_conversation(conversation_id:str): return {'id':conversation_id,'messages':conversation_messages(conversation_id)}
def render_comparison(draft, references, covered, categories):
    fallback = (
        'The model did not produce valid references for every selected paper. '
        'Review the retrieved passages below, or try generating the comparison again.'
    )
    try:
        claims = json.loads(draft)['claims']
        if not isinstance(claims, list) or not 1 <= len(claims) <= 36:
            return fallback
        grouped = {category: [] for category in categories}
        cited = set()
        for entry in claims:
            passage = references[entry['evidence']]
            claim = entry['claim'].strip()
            if not claim or len(claim) > 500 or '[' in claim or len(claim.splitlines()) != 1:
                return fallback
            grouped[entry['category']].append(f"- {passage['title']}: {claim} [{passage['id']}]")
            cited.add(passage['document_id'])
        if cited == covered:
            return '\n\n'.join(category + '\n' + '\n'.join(lines)
                               for category, lines in grouped.items() if lines)
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return fallback


@app.post('/api/v1/research/compare')
async def compare(body:Compare):
    selected=[d for d in documents() if d['id'] in body.document_ids]
    if len(selected)!=len(body.document_ids): raise HTTPException(404,'One or more documents were not found')
    query = 'methodology findings limitations results'
    chunks = all_chunks(body.document_ids)
    per_paper = max(1, 12 // len(selected))
    evidence = []
    for paper in selected:
        paper_chunks = [chunk for chunk in chunks if chunk['document_id'] == paper['id']]
        dense = vector_index.search(query, per_paper * 3, [paper['id']]) if paper_chunks else {}
        evidence.extend(rrf(query, paper_chunks, per_paper, dense))
    covered = {hit['document_id'] for hit in evidence}
    if any(doc['id'] not in covered for doc in selected):
        answer = 'Insufficient retrieved evidence to compare every selected paper. Inspect the available citations or try different papers.'
    else:
        labeled = [dict(hit, citation_label=f'E{index}') for index, hit in enumerate(evidence, 1)]
        references = {hit['citation_label']: hit for hit in labeled}
        categories = ('Methodology', 'Findings', 'Limitations')
        schema = {
            'type': 'object',
            'required': ['claims'],
            'properties': {'claims': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'required': ['category', 'claim', 'evidence'],
                    'properties': {
                        'category': {'type': 'string', 'enum': list(categories)},
                        'claim': {'type': 'string'},
                        'evidence': {'type': 'string', 'enum': list(references)},
                    },
                },
            }},
        }
        prompt = (
            'Return a JSON object with a claims array. For each paper, extract its methodology, '
            'numeric findings when available, and limitations. Each claim must come from a '
            'single passage. Use its E-number in the evidence field, for example E1. '
            'Use only explicit facts from the selected passage. Omit missing details.'
        )
        draft = await generate(prompt, labeled, {
            **get_settings(), 'temperature': 0, 'response_schema': schema,
        })
        answer = render_comparison(draft, references, covered, categories)
    return {'documents':selected,'analysis':answer,'citations':[{'document_id':x['document_id'],'chunk_id':x['id'],'title':x['title'],'page_number':x['page_number'],'supporting_text':x['text']} for x in evidence]}
@app.get('/api/v1/analytics')
def analytics():
    items = documents()
    return {'documents':len(items),'indexed_documents':sum(item.get('status') == 'indexed' for item in items),'vector_index_available':vector_index.available,'embedding_model':EMBEDDING_MODEL if vector_index.available else None,'average_query_latency_ms':None,'note':'Latency metrics appear after evaluated queries.'}
@app.get('/api/v1/settings')
def settings(): return get_settings()
@app.put('/api/v1/settings')
def settings_update(body:Settings):
    changed=body.model_dump(exclude_none=True); previous=get_settings(); proposed={**previous, **changed}
    if proposed['chunk_overlap'] >= proposed['chunk_size']: raise HTTPException(422, 'Chunk overlap must be smaller than chunk size')
    current=save_settings(changed)
    return {'settings':current,'reindex_required':any(previous[k] != current[k] for k in ('chunk_size','chunk_overlap'))}
@app.get('/api/v1/evaluation/results')
def evaluation_results(): return {'runs':[],'message':'No benchmark has run. Run datasets/scripts/prepare_qasper.py, then evaluate without mixing test data into development.'}
