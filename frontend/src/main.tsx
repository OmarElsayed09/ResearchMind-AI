import React,{useEffect,useState}from'react';import{createRoot}from'react-dom/client';import{BookOpen,Search,Send,Upload,Library,BarChart3,SlidersHorizontal,GitCompareArrows}from'lucide-react';import'./styles.css';
const API='http://localhost:8000';type Doc={id:string;title:string;pages:number;chunk_count:number;status:string};type Citation={chunk_id:string;document_id?:string;title:string;page_number?:number;supporting_text:string};const api=async(p:string,i?:RequestInit)=>{const r=await fetch(API+p,i),b=await r.json().catch(()=>({}));if(!r.ok)throw Error(b.detail||'Request failed');return b};
function App(){const[page,setPage]=useState('Chat'),[docs,setDocs]=useState<Doc[]>([]),[q,setQ]=useState(''),[ans,setAns]=useState(''),[src,setSrc]=useState<Citation[]>([]),[busy,setBusy]=useState(false),[err,setErr]=useState(''),[search,setSearch]=useState<any>(),[compare,setCompare]=useState<any>(),[selected,setSelected]=useState<string[]>([]),[settings,setSettings]=useState<any>();const load=async()=>{try{setDocs((await api('/api/v1/documents')).items)}catch{setErr('Backend is not reachable. Start it on port 8000.')}};useEffect(()=>{void load()},[]);useEffect(()=>{if(page==='Settings')void api('/api/v1/settings').then(setSettings)},[page]);const upload=async(e:React.ChangeEvent<HTMLInputElement>)=>{const f=e.target.files?.[0];if(!f)return;setBusy(true);try{const d=new FormData();d.append('file',f);await api('/api/v1/documents/upload',{method:'POST',body:d});await load()}catch(e:any){setErr(e.message)}finally{setBusy(false)}};const ask=async()=>{if(!q)return;setBusy(true);try{const x=await api('/api/v1/research/ask',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({question:q,document_ids:selected.length?selected:undefined})});setAns(x.answer);setSrc(x.citations)}catch(e:any){setErr(e.message)}finally{setBusy(false)}};const runSearch=async()=>{setBusy(true);try{setSearch(await api('/api/v1/search',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({question:q,document_ids:selected.length?selected:undefined})}))}catch(e:any){setErr(e.message)}finally{setBusy(false)}};const runCompare=async()=>{if(selected.length<2)return setErr('Select two papers in Library first.');setBusy(true);try{setCompare(await api('/api/v1/research/compare',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({document_ids:selected})}))}catch(e:any){setErr(e.message)}finally{setBusy(false)}};const nav:any=[['Chat',Send],['Library',Library],['Search Explorer',Search],['Compare',GitCompareArrows],['Evaluation',BarChart3],['Settings',SlidersHorizontal]];return <main><aside><div className="brand"><BookOpen/> ResearchMind</div><nav><b>WORKSPACE</b>{nav.map(([n,I]:any)=><button className={page===n?'active':''} onClick={()=>setPage(n)} key={n}><I size={16}/>{n}</button>)}</nav><div className="health">Local engine<br/><small>{docs.length} indexed papers</small></div></aside><section><header><div><small>RESEARCH WORKSPACE</small><h1>{page==='Chat'?'Evidence, not guesswork.':page}</h1></div><label className="upload"><Upload size={16}/> Upload PDF<input type="file" accept="application/pdf" onChange={upload}/></label></header>{err&&<div className="error">{err}</div>}{page==='Chat'&&<Chat answer={ans} sources={src} q={q} setQ={setQ} action={ask} busy={busy}/>} {page==='Library'&&<LibraryPage docs={docs} selected={selected} setSelected={setSelected} reload={load}/>} {page==='Search Explorer'&&<SearchPage q={q} setQ={setQ} action={runSearch} busy={busy} data={search}/>} {page==='Compare'&&<ComparePage selected={selected} action={runCompare} busy={busy} data={compare}/>} {page==='Evaluation'&&<article className="wide"><h2>Evaluation dashboard</h2><p>Metrics appear only after a reproducible QASPER experiment runs.</p></article>} {page==='Settings'&&<SettingsPage settings={settings} setSettings={setSettings}/>}<footer>Evidence is retrieved before generation. Local BGE-M3/Qdrant and Ollama activate when installed.</footer></section></main>}
function Composer({q,setQ,action,busy}:any){return <div className="composer"><textarea value={q} onChange={e=>setQ(e.target.value)} placeholder="Ask a research question…"/><button onClick={action} disabled={busy}>{busy?'Working…':<><Send size={16}/> Run</>}</button></div>};function Evidence({ sources = [], heading = 'Evidence', comparison = false }: { sources?: Citation[]; heading?: string; comparison?: boolean }) {
  return <article className="evidence">
    <h3 className="paneltitle"><Search size={17}/>{heading}<small>{sources.length} passages</small></h3>
    {sources.length ? sources.map(source => <div className="source" key={source.chunk_id} id={comparison ? `comparison-${source.chunk_id}` : undefined}>
      <b>{source.title}</b>
      {source.document_id && source.page_number
        ? <a className="page-link" target="_blank" rel="noreferrer"
            href={`${API}/api/v1/documents/${encodeURIComponent(source.document_id)}/pdf#page=${source.page_number}`}>
            Open page {source.page_number} ↗
          </a>
        : <small>{source.page_number ? `Page ${source.page_number}` : 'Section reference'}</small>}
      <details><summary>Read passage</summary><p>{source.supporting_text}</p></details>
    </div>) : <p className="empty">No passages retrieved for this paper.</p>}
  </article>
}
function Chat(p:any){return <div className="grid"><article className="chat"><div className="intro"><div className="spark">✦</div><h2>What are you investigating?</h2><p>Ask across indexed papers. Answers are grounded in retrieved evidence.</p></div>{p.answer&&<div className="answer"><h3>ResearchMind</h3><p>{p.answer}</p></div>}<Composer {...p}/></article><Evidence sources={p.sources}/></div>};function LibraryPage({docs,selected,setSelected,reload}:any){const toggle=(id:string)=>setSelected((x:string[])=>x.includes(id)?x.filter(a=>a!==id):[...x,id]);const del=async(id:string)=>{await api('/api/v1/documents/'+id,{method:'DELETE'});await reload()};return <article className="wide"><h2>Research library</h2><p>Select papers to constrain research features.</p>{docs.map((d:Doc)=><div className="doc" key={d.id}><input type="checkbox" checked={selected.includes(d.id)} onChange={()=>toggle(d.id)}/><div><b>{d.title}</b><small>{d.pages} pages · {d.chunk_count} chunks · {d.status}</small></div><button className="danger" onClick={()=>void del(d.id)}>Delete</button></div>)}</article>};function SearchPage(p:any){return <div className="grid"><article className="chat"><h2>Retrieval diagnostics</h2><p>Inspect BM25, dense, and RRF evidence.</p><Composer {...p}/></article><Evidence sources={p.data?.results}/></div>};function ComparePage({ selected, action, busy, data }: {
  selected: string[]; action: () => void; busy: boolean;
  data?: { analysis: string; documents: Doc[]; citations: Citation[] };
}) {
  return <article className="wide comparison">
    <div className="compare-toolbar"><div><h2>Paper comparison</h2>
      <p>{selected.length} selected · Choose at least two papers in Library.</p></div>
      <button onClick={action} disabled={busy || selected.length < 2}>
        {busy ? 'Comparing…' : 'Generate comparison'}
      </button></div>
    {data && <><div className="answer"><h3>Analysis</h3><p>
      {data.analysis.split(/(\[[^\]\n]+\])/g).map((part, index) => {
        const source = data.citations.find(item => `[${item.chunk_id}]` === part)
        return source ? <a key={index} className="page-link" href={`#comparison-${source.chunk_id}`}
          onClick={event => {
            event.preventDefault()
            const card = document.getElementById(`comparison-${source.chunk_id}`)
            const excerpt = card?.querySelector('details')
            if (excerpt) excerpt.open = true
            card?.scrollIntoView({ block: 'center' })
            excerpt?.querySelector('summary')?.focus({ preventScroll: true })
          }}>[{source.title}{source.page_number ? `, p. ${source.page_number}` : ''}]</a> : part
      })}
    </p></div>
      <h3>Evidence by paper</h3>
      <div className="comparison-grid">{data.documents.map(paper => <Evidence key={paper.id}
        heading={paper.title} comparison sources={data.citations.filter(source => source.document_id === paper.id)}/>)}</div>
    </>}
  </article>
}
function SettingsPage({settings,setSettings}:any){if(!settings)return <div className="empty">Loading settings…</div>;const save=async()=>setSettings((await api('/api/v1/settings',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify(settings)})).settings);return <article className="wide"><h2>Runtime settings</h2><p>Chunk settings apply to new uploads. To apply them to an existing paper, delete and upload it again.</p>{['chunk_size','chunk_overlap','retrieval_top_k','temperature'].map(k=><label className="setting" key={k}>{k.replaceAll('_',' ')}<input type="number" value={settings[k]} onChange={e=>setSettings({...settings,[k]:Number(e.target.value)})}/></label>)}<label className="setting"><input type="checkbox" checked={settings.reranking} onChange={e=>setSettings({...settings,reranking:e.target.checked})}/> Enable reranking</label><button onClick={()=>void save().catch((e:any)=>alert(e.message))}>Save settings</button></article>};createRoot(document.getElementById('root')!).render(<App/>);
