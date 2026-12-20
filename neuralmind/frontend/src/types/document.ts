export type ProcessingStatus = "pending" | "processing" | "completed" | "failed";

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  token_count: number;
  has_embedding: boolean;
  created_at: string;
}

export interface DocumentSummary {
  id: string;
  title: string;
  filename: string;
  file_type: string;
  file_size_bytes: number;
  processing_status: ProcessingStatus;
  error_message: string | null;
  chunk_count: number;
  entity_count: number;
  relationship_count: number;
  source_url: string | null;
  processed_at: string | null;
  created_at: string;
}

export interface DocumentDetail extends DocumentSummary {
  content: string;
  chunks: DocumentChunk[];
}

export interface DocumentTextCreatePayload {
  title: string;
  content: string;
  source_url?: string;
}
