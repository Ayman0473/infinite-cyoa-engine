export type ExtractionMethod = "explicit" | "inferred" | "manual";

export interface Entity {
  id: string;
  name: string;
  normalized_name: string;
  description: string;
  entity_type: string;
  aliases: string[];
  degree: number;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface Relationship {
  id: string;
  source_entity_id: string;
  source_entity_name: string;
  target_entity_id: string;
  target_entity_name: string;
  relationship_type: string;
  confidence: number;
  supporting_text: string;
  extraction_method: ExtractionMethod;
  source_document_id: string | null;
  source_document_title: string | null;
  created_at: string;
}

export interface EntitySourceDocument {
  document_id: string;
  title: string;
  file_type: string;
  mention_count: number;
}

export interface EntityLinkedNote {
  note_id: string;
  title: string;
  updated_at: string;
}

export interface EntityDetail extends Entity {
  source_documents: EntitySourceDocument[];
  outgoing_relationships: Relationship[];
  incoming_relationships: Relationship[];
  connected_entities: Entity[];
  related_notes: EntityLinkedNote[];
}

export interface GraphSlice {
  nodes: Entity[];
  edges: Relationship[];
  total_nodes: number;
  total_edges: number;
  limit: number;
  offset: number;
}

export interface GraphStats {
  total_nodes: number;
  total_edges: number;
  explicit_edges: number;
  inferred_edges: number;
  manual_edges: number;
  pending_merge_candidates: number;
  entity_type_counts: Record<string, number>;
  relationship_type_counts: Record<string, number>;
  supported_entity_types: string[];
  supported_relationship_types: string[];
}

export interface MergeCandidate {
  id: string;
  source_entity: Entity;
  target_entity: Entity;
  similarity_score: number;
  reason: string;
  status: string;
  created_at: string;
}
