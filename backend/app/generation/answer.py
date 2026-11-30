import httpx
from app.core.config import OLLAMA_MODEL, OLLAMA_URL
async def generate(question, evidence, settings=None):
    settings = settings or {}
    if not evidence:
        return "No relevant evidence was found in the selected documents. Try a different question or upload a relevant paper."
    context='\n\n'.join(f"[{x['id']}] {x['text']}" for x in evidence)
    prompt=f"Answer only from the evidence below. If insufficient, say so. Cite sources using their bracket ids.\nEvidence:\n{context}\n\nQuestion: {question}"
    try:
        async with httpx.AsyncClient(timeout=50) as client:
            res=await client.post(f'{OLLAMA_URL}/api/generate',json={'model':settings.get('ollama_model', OLLAMA_MODEL),'prompt':prompt,'stream':False,'options':{'temperature':settings.get('temperature', 0.2)}}); res.raise_for_status(); answer=res.json()['response'].strip()
    except Exception:
        answer=('Local Ollama is unavailable. Retrieved evidence is shown below; start Ollama to generate a grounded answer.')
    return answer
