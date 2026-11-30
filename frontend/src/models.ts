export interface Paper {
  id: string; title: string; filename?: string; status: string; pages: number; chunk_count: number; created_at: string;
}
export interface Source {
  chunk_id: string; document_id: string; title: string; page_number: number | null;
  section?: string; supporting_text: string; label?: string;
  bm25_score?: number; dense_score?: number | null; hybrid_score?: number; rerank_score?: number;
}
export type Stage = 'bm25' | 'dense' | 'hybrid' | 'reranked';
export interface SearchResponse {
  query: string; results: Source[]; stages?: Record<Stage, Source[]>; retrieval_mode?: string;
  reranking_status?: string; latency_ms: number;
}
export interface Result { answer?: string; analysis?: string; citations: Source[]; evidence?: Source[]; status?: string; conversation_id?: string }
export interface Message { id?: string; role: 'user' | 'assistant'; content: string; citations?: Source[]; evidence?: Source[]; status?: string }
export interface Conversation { id: string; preview: string | null; created_at: string }
export interface Analytics {
  documents: number; indexed_documents: number; chunks?: number; total_questions?: number;
  average_query_latency_ms: number | null; vector_index_available: boolean; embedding_model: string | null;
  recent_activity?: {kind:string; created_at:string; label:string; latency_ms?:number|null}[];
}
export interface Settings { ollama_model: string; chunk_size: number; chunk_overlap: number; retrieval_top_k: number; temperature: number; reranking: boolean; context_length?: number }
export interface Run { id: string; created_at:string; dataset:string; split:string; strategy:string; papers:number; questions_scored:number; questions_skipped:number; metrics: Record<string,number|null> }
export const pages = ['Overview','Library','Research chat','Search explorer','Compare papers','Evaluation','Settings'] as const;
export type Page = typeof pages[number];
export type Notice = (text:string, isError?:boolean) => void;
export type Scope = {papers:Paper[]; selected:string[]; onSelect:(ids:string[])=>void};
export function slug(page: Page) { return page.toLowerCase().replaceAll(' ', '-'); }
export function currentPage(hash: string): Page { return pages.find(page => '#' + slug(page) === hash) ?? 'Overview'; }
export function niceDate(iso: string) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? 'Unknown date' : date.toLocaleDateString(undefined, {month:'short',day:'numeric',year:'numeric'});
}
