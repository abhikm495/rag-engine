/**
 * @fileoverview Frontend DTO types aligned with FastAPI Pydantic responses
 * @description Schemas live in backend/app/schemas and route modules
 */

/**
 * Document task status
 * @description Tracks upload processing progress
 */
export interface ProcessingTask {
  id: number;
  status: string;
  error_message: string | null;
  document_id: number | null;
  knowledge_base_id: number;
  created_at: string;
  updated_at: string;
}

/** Ingested document in a knowledge base */
export interface DocumentItem {
  id: number;
  file_name: string;
  file_path: string;
  file_hash: string;
  file_size: number;
  content_type: string;
  knowledge_base_id: number;
  created_at: string;
  updated_at: string;
  processing_tasks: ProcessingTask[];
  chunk_count?: number | null;
  /** When KB uses parent-child chunking: parent chunk count (DB only, not embedded) */
  parent_chunk_count?: number | null;
  /** When KB uses parent-child chunking: child chunk count (searchable) */
  child_chunk_count?: number | null;
  /** whether the knowledge base uses parent-child chunking */
  parent_child_chunking?: boolean;
}

/** upload queue tasks not yet linked to a Document (may appear on KB detail API) */
export interface PendingUploadTask {
  task_id: number;
  status: string;
  file_name: string;
  error_message: string | null;
}

export interface KnowledgeBase {
  id: number;
  name: string;
  description: string | null;
  /** parent-child chunking on ingest (parents in DB, children embedded) */
  parent_child_chunking: boolean;
  user_id: number;
  created_at: string;
  updated_at: string;
  documents: DocumentItem[];
  pending_upload_tasks?: PendingUploadTask[];
}

export interface UploadResult {
  upload_id?: number;
  document_id?: number;
  file_name: string;
  temp_path?: string;
  status: string;
  message?: string;
  skip_processing: boolean;
  /** differs from same-name document: overwrites and updates vectors incrementally */
  replace?: boolean;
  file_hash?: string;
  file_size?: number;
  content_type?: string;
}

/** POST .../documents/{docId}/replace same-name overwrite with incremental vector update */
export interface ReplaceDocumentResult {
  document_id: number;
  file_name: string;
  file_hash: string;
  file_size: number;
  message: string;
}

export interface TaskStatus {
  document_id: number | null;
  status: string;
  error_message: string | null;
  upload_id: number | null;
  file_name: string | null;
}

export interface PreviewChunk {
  content: string;
  metadata: Record<string, unknown> | null;
}

export interface PreviewResult {
  chunks: PreviewChunk[];
  /** Parent + child chunks (document_chunks; preview list is child chunks only) */
  total_chunks: number;
  parent_chunk_count?: number;
  child_chunk_count?: number;
}

/** chunk fields aligned with PreviewRequest / ProcessDocumentsRequest */
export interface DocumentIngestChunkParams {
  chunk_size: number;
  chunk_overlap: number;
  parent_chunk_size?: number | null;
  parent_chunk_overlap?: number | null;
  child_chunk_size?: number | null;
  child_chunk_overlap?: number | null;
}

export interface PreviewDocumentsBody extends DocumentIngestChunkParams {
  document_ids: number[];
}

export interface ProcessDocumentsBody extends DocumentIngestChunkParams {
  upload_results: UploadResult[];
}

/** Replace document query: required chunk params; parent-child KBs may pass parent/child quadruple */
export interface ReplaceDocumentChunkParams {
  chunk_size: number;
  chunk_overlap: number;
  parent_chunk_size?: number;
  parent_chunk_overlap?: number;
  child_chunk_size?: number;
  child_chunk_overlap?: number;
}

export interface RetrievalResult {
  content: string;
  metadata: Record<string, unknown>;
  score: number;
}

/** RAG chat citation snippets (parsed from streaming payload) */
export interface Citation {
  index: number;
  page_content: string;
  metadata: Record<string, unknown>;
}

/** Aligned with backend RagPipelineOptions (POST /api/chat/{id}/messages) */
export interface RagPipelineOptions {
  top_k: number;
  query_rewrite: boolean;
  multi_kb: boolean;
  hybrid: boolean;
  multi_route: boolean;
  rerank: boolean;
  parent_child: boolean;
  rerank_top_n?: number | null;
  hybrid_vector_weight: number;
}

/** GET /api/knowledge-base/{kb_id}/chunks/{chunk_id} */
export interface ChunkDetail {
  id: string;
  kb_id: number;
  document_id: number;
  file_name: string;
  chunk_metadata: Record<string, unknown> | null;
  document_file_path: string | null;
  parent_child_chunking?: boolean;
  parent_chunk_id?: string | null;
  parent_page_content?: string | null;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant";
  content: string;
  chat_id?: number;
  created_at?: string;
  updated_at?: string;
  citations?: Citation[];
}

export interface Chat {
  id: number;
  title: string;
  user_id: number;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
  knowledge_base_ids: number[];
}

/** Matches EvaluationJudgeConfig: per-task RAGAS judge override (merged with global model config) */
export interface EvaluationJudgeConfig {
  chat_provider?: "openai" | "ollama";
  embeddings_provider?: "openai" | "ollama";
  openai_api_base?: string;
  openai_api_key?: string;
  openai_model?: string;
  openai_embeddings_api_base?: string;
  openai_embeddings_api_key?: string;
  openai_embeddings_model?: string;
  ollama_api_base?: string;
  ollama_model?: string;
  ollama_embeddings_api_base?: string;
  ollama_embeddings_model?: string;
}

export interface EvaluationTestCaseCreate {
  query: string;
  reference?: string | null;
}

export interface EvaluationTestCase {
  id: number;
  query: string;
  reference: string | null;
}

export interface EvaluationTask {
  id: number;
  name: string;
  description: string | null;
  knowledge_base_id: number | null;
  top_k: number;
  evaluation_type: string;
  evaluation_metrics?: string[] | null;
  judge_config?: EvaluationJudgeConfig | null;
  status: string;
  error_message: string | null;
  summary: Record<string, unknown> | null;
  test_cases?: EvaluationTestCase[] | null;
}

/** GET /api/evaluation/resolve/{id}：200 even when missing task, ok=false */
export interface EvaluationResolveResponse {
  ok: boolean;
  task_id: number;
  task?: EvaluationTask;
}

export interface EvaluationResult {
  id: number;
  task_id: number;
  test_case_id: number | null;
  retrieved_contexts: unknown[] | null;
  generated_answer: string | null;
  context_relevance: number | null;
  faithfulness: number | null;
  answer_relevance: number | null;
  context_recall: number | null;
  context_precision: number | null;
  ragas_score: number | null;
  passed: number | null;
  judge_details: Record<string, unknown> | null;
}

/** single item from GET /api/evaluation/types */
export interface EvaluationTypeInfo {
  type: string;
  label: string;
  description: string;
  metrics: string[];
  allowed_metrics?: string[];
  needs_retrieval: boolean;
  needs_generation: boolean;
}

/** Aligned with AiRuntimeSettings */
export interface AiRuntimeSettings {
  embeddings_provider: string;
  chat_provider: string;
  openai_api_base: string;
  openai_api_key: string;
  openai_model: string;
  openai_embeddings_model: string;
  openai_embeddings_api_base: string;
  openai_embeddings_api_key: string;
  ollama_api_base: string;
  ollama_embeddings_api_base: string;
  ollama_model: string;
  ollama_embeddings_model: string;
}

export interface LlmEmbeddingConfigItem {
  id: number;
  name: string;
  config: AiRuntimeSettings;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LlmEmbeddingConfigListResponse {
  items: LlmEmbeddingConfigItem[];
  active_id: number | null;
}
