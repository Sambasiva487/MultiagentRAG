/** API Types */

export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  file_extension: string;
  status: DocumentStatus;
  chunk_count: number;
  total_tokens: number;
  metadata: Record<string, unknown>;
  error_message: string | null;
  uploaded_by: string | null;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
}

export type DocumentStatus =
  | 'pending'
  | 'processing'
  | 'completed'
  | 'failed'
  | 'deleted';

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  token_count: number;
  embedding: number[] | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  last_login: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatSession {
  id: string;
  user_id: string;
  title: string;
  system_prompt: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  token_count: number;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ChatRequest {
  message: string;
  session_id?: string;
  system_prompt?: string;
  use_rag: boolean;
  top_k: number;
  temperature: number;
  max_tokens: number;
  stream: boolean;
}

export interface ChatResponse {
  message: ChatMessage;
  session_id: string;
  sources: DocumentChunk[];
}

export interface RAGQueryRequest {
  query: string;
  top_k: number;
  similarity_threshold: number;
  filters: Record<string, unknown>;
  enable_reranking: boolean;
}

export interface RAGQueryResponse {
  answer: string;
  sources: DocumentChunk[];
  confidence: number;
  tokens_used: number;
  duration_ms: number;
}

export interface AgentStep {
  tool: string;
  input: string;
  output: string;
  tokens_used: number;
}

export interface AgentResult {
  answer: string;
  steps: AgentStep[];
  total_tokens: number;
  iterations: number;
  sources: Array<{
    tool: string;
    input: string;
    output: string;
  }>;
}

export interface HealthCheckResponse {
  status: string;
  version: string;
  environment: string;
  checks: Record<string, boolean>;
}

export interface ErrorResponse {
  error: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface UploadResponse {
  document: Document;
  upload_url?: string;
}