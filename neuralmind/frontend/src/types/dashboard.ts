import type { DocumentSummary } from "@/types/document";

export interface ActivityItem {
  id: string;
  action: string;
  target_type: string;
  target_id: string;
  summary: string;
  created_at: string;
}

export interface TopicCount {
  entity_id: string;
  name: string;
  entity_type: string;
  connection_count: number;
}

export interface DashboardSummary {
  total_documents: number;
  completed_documents: number;
  processing_documents: number;
  failed_documents: number;
  total_chunks: number;
  total_entities: number;
  total_relationships: number;
  total_notes: number;
  recent_documents: DocumentSummary[];
  recent_activity: ActivityItem[];
  top_connected_topics: TopicCount[];
}
