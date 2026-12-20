export interface Note {
  id: string;
  title: string;
  content: string;
  linked_document_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface NoteCreatePayload {
  title: string;
  content: string;
  linked_document_id?: string | null;
}

export interface NoteUpdatePayload {
  title?: string;
  content?: string;
  linked_document_id?: string | null;
}
