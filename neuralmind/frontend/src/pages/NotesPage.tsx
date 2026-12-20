import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Plus, Save, StickyNote, Trash2 } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { ApiError, documentsApi, notesApi } from "@/lib/api";
import { useUiStore } from "@/store/uiStore";
import type { Note } from "@/types/note";

export function NotesPage() {
  const queryClient = useQueryClient();
  const globalSearchQuery = useUiStore((s) => s.globalSearchQuery);

  const [selectedNoteId, setSelectedNoteId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [linkedDocId, setLinkedDocId] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const { data: notes = [], isLoading } = useQuery({
    queryKey: ["notes"],
    queryFn: notesApi.list,
  });

  const { data: documents = [] } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
  });

  const selectedNote = notes.find((n) => n.id === selectedNoteId) ?? null;

  useEffect(() => {
    if (selectedNote) {
      setTitle(selectedNote.title);
      setContent(selectedNote.content);
      setLinkedDocId(selectedNote.linked_document_id ?? "");
      setError(null);
      setNotice(null);
    }
  }, [selectedNote]);

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ["notes"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      notesApi.create({
        title: title.trim(),
        content,
        linked_document_id: linkedDocId || null,
      }),
    onSuccess: (created) => {
      setSelectedNoteId(created.id);
      setNotice("Note created.");
      setError(null);
      invalidate();
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to create note.");
    },
  });

  const updateMutation = useMutation({
    mutationFn: () =>
      notesApi.update(selectedNoteId!, {
        title: title.trim(),
        content,
        linked_document_id: linkedDocId || null,
      }),
    onSuccess: () => {
      setNotice("Note saved.");
      setError(null);
      invalidate();
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to save note.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => notesApi.delete(id),
    onSuccess: (_res, id) => {
      if (selectedNoteId === id) {
        startNewNote();
      }
      invalidate();
    },
  });

  const startNewNote = () => {
    setSelectedNoteId(null);
    setTitle("");
    setContent("");
    setLinkedDocId("");
    setError(null);
    setNotice(null);
  };

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setError("Note title is required.");
      return;
    }
    if (selectedNoteId) {
      updateMutation.mutate();
    } else {
      createMutation.mutate();
    }
  };

  const filteredNotes = notes.filter((note: Note) => {
    const q = globalSearchQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      note.title.toLowerCase().includes(q) ||
      note.content.toLowerCase().includes(q)
    );
  });

  const saving = createMutation.isPending || updateMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            Notes
          </h1>
          <p className="mt-1 text-sm text-muted">
            Capture markdown synthesis notes and link them directly to source documents.
          </p>
        </div>
        <Button onClick={startNewNote}>
          <Plus className="h-4 w-4" />
          New Note
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Your Notes</CardTitle>
            <CardDescription>{notes.length} saved notes</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="flex h-36 items-center justify-center text-xs text-muted">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Loading notes...
              </div>
            ) : filteredNotes.length === 0 ? (
              <div className="flex h-48 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/40 p-4 text-center">
                <StickyNote className="mb-2 h-6 w-6 text-muted/70" />
                <p className="text-xs text-muted">
                  No notes yet. Create your first research note on the right.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {filteredNotes.map((note) => {
                  const active = note.id === selectedNoteId;
                  return (
                    <div
                      key={note.id}
                      onClick={() => setSelectedNoteId(note.id)}
                      className={`group flex cursor-pointer items-start justify-between gap-2 rounded-lg border p-3 transition-colors ${
                        active
                          ? "border-accent/50 bg-accent/15"
                          : "border-border bg-background/60 hover:border-border-strong hover:bg-surface-elevated"
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-foreground">
                          {note.title}
                        </p>
                        <p className="mt-1 line-clamp-2 text-xs text-muted">
                          {note.content || "Empty note"}
                        </p>
                        <p className="mt-1.5 font-mono text-[10px] text-muted/80">
                          Updated {new Date(note.updated_at).toLocaleDateString()}
                        </p>
                      </div>
                      <button
                        type="button"
                        aria-label="Delete note"
                        onClick={(e) => {
                          e.stopPropagation();
                          deleteMutation.mutate(note.id);
                        }}
                        className="rounded p-1 text-muted opacity-0 transition-opacity hover:bg-surface hover:text-accent-rose group-hover:opacity-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>
                {selectedNoteId ? "Edit Note" : "Create New Note"}
              </CardTitle>
              <CardDescription>
                Markdown-compatible note workspace
              </CardDescription>
            </div>
            {selectedNoteId && <Badge tone="cyan">Editing</Badge>}
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSave} className="space-y-4">
              {error && (
                <div className="rounded-lg border border-accent-rose/30 bg-accent-rose/10 px-3 py-2 text-xs text-rose-300">
                  {error}
                </div>
              )}
              {notice && (
                <div className="rounded-lg border border-accent-emerald/30 bg-accent-emerald/10 px-3 py-2 text-xs text-emerald-300">
                  {notice}
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="note-title" className="text-xs font-medium text-muted">
                    Title
                  </label>
                  <Input
                    id="note-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Transformer Self-Attention Notes"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="note-doc" className="text-xs font-medium text-muted">
                    Linked Source Document (optional)
                  </label>
                  <select
                    id="note-doc"
                    value={linkedDocId}
                    onChange={(e) => setLinkedDocId(e.target.value)}
                    className="h-9 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground focus:border-accent/70 focus:outline-none focus:ring-1 focus:ring-accent/40"
                  >
                    <option value="">None</option>
                    {documents.map((doc) => (
                      <option key={doc.id} value={doc.id}>
                        {doc.title}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="note-content" className="text-xs font-medium text-muted">
                  Markdown Content
                </label>
                <textarea
                  id="note-content"
                  rows={12}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Write your observations, hypotheses, and cross-document links..."
                  className="w-full rounded-lg border border-border bg-background/70 p-3 font-mono text-xs leading-relaxed text-foreground placeholder:text-muted/70 focus:border-accent/70 focus:outline-none focus:ring-1 focus:ring-accent/40"
                />
              </div>

              <div className="flex justify-end gap-2">
                <Button type="submit" disabled={saving}>
                  <Save className="h-4 w-4" />
                  {saving
                    ? "Saving..."
                    : selectedNoteId
                      ? "Save Changes"
                      : "Create Note"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
