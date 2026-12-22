import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  Crosshair,
  Edit3,
  Expand,
  FileText,
  Loader2,
  Minimize2,
  StickyNote,
  Trash2,
  X,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { ApiError, graphApi } from "@/lib/api";
import { getEntityStyle } from "@/lib/graphTheme";
import type { EntityDetail, Relationship } from "@/types/graph";

interface NodeInspectorPanelProps {
  detail: EntityDetail | undefined;
  isLoading: boolean;
  supportedEntityTypes: string[];
  isFocusMode: boolean;
  onClose: () => void;
  onSelectEntity: (entityId: string) => void;
  onSelectRelationship: (relationship: Relationship) => void;
  onExpandNeighbors: (entityId: string) => void;
  onToggleFocus: (entityId: string) => void;
  onCollapseBranches: (entityId: string) => void;
  onDeleted: (entityId: string) => void;
}

export function NodeInspectorPanel({
  detail,
  isLoading,
  supportedEntityTypes,
  isFocusMode,
  onClose,
  onSelectEntity,
  onSelectRelationship,
  onExpandNeighbors,
  onToggleFocus,
  onCollapseBranches,
  onDeleted,
}: NodeInspectorPanelProps) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editType, setEditType] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editAliases, setEditAliases] = useState("");
  const [error, setError] = useState<string | null>(null);

  const startEdit = () => {
    if (!detail) return;
    setEditName(detail.name);
    setEditType(detail.entity_type);
    setEditDesc(detail.description);
    setEditAliases(detail.aliases.join(", "));
    setError(null);
    setEditing(true);
  };

  const updateMutation = useMutation({
    mutationFn: () =>
      graphApi.updateEntity(detail!.id, {
        name: editName.trim(),
        entity_type: editType,
        description: editDesc,
        aliases: editAliases
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
      }),
    onSuccess: () => {
      setEditing(false);
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({
        queryKey: ["graph", "entity", detail!.id],
      });
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to update entity");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => graphApi.deleteEntity(detail!.id),
    onSuccess: () => {
      const deletedId = detail!.id;
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onDeleted(deletedId);
    },
  });

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    if (!editName.trim()) {
      setError("Name cannot be empty");
      return;
    }
    updateMutation.mutate();
  };

  if (isLoading || !detail) {
    return (
      <div className="flex h-full items-center justify-center p-6 text-xs text-muted">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        Loading node details...
      </div>
    );
  }

  const style = getEntityStyle(detail.entity_type);

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <div className="flex items-start justify-between gap-2 border-b border-border p-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: style.dot }}
            />
            <Badge tone="accent">{detail.entity_type}</Badge>
            <span className="font-mono text-[11px] text-muted">
              {detail.degree} links
            </span>
          </div>
          <h2 className="mt-1.5 truncate text-base font-semibold text-foreground">
            {detail.name}
          </h2>
        </div>
        <button
          type="button"
          aria-label="Close node panel"
          onClick={onClose}
          className="rounded p-1 text-muted hover:bg-surface-elevated hover:text-foreground"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4 text-xs">
        <div className="flex flex-wrap gap-1.5">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => onExpandNeighbors(detail.id)}
          >
            <Expand className="h-3.5 w-3.5" />
            Expand
          </Button>
          <Button
            size="sm"
            variant={isFocusMode ? "primary" : "secondary"}
            onClick={() => onToggleFocus(detail.id)}
          >
            <Crosshair className="h-3.5 w-3.5" />
            {isFocusMode ? "Focused" : "Focus"}
          </Button>
          <Button
            size="sm"
            variant="secondary"
            title="Collapse leaf neighbors"
            onClick={() => onCollapseBranches(detail.id)}
          >
            <Minimize2 className="h-3.5 w-3.5" />
            Collapse
          </Button>
          <Button size="sm" variant="ghost" onClick={startEdit}>
            <Edit3 className="h-3.5 w-3.5" />
          </Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={deleteMutation.isPending}
            onClick={() => deleteMutation.mutate()}
          >
            <Trash2 className="h-3.5 w-3.5 text-accent-rose" />
          </Button>
        </div>

        {editing ? (
          <form onSubmit={handleSave} className="space-y-3 rounded-lg border border-border bg-background/70 p-3">
            {error && (
              <p className="text-rose-300">{error}</p>
            )}
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Name</label>
              <Input value={editName} onChange={(e) => setEditName(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Category</label>
              <select
                value={editType}
                onChange={(e) => setEditType(e.target.value)}
                className="h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground"
              >
                {supportedEntityTypes.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Aliases (comma-separated)</label>
              <Input
                value={editAliases}
                onChange={(e) => setEditAliases(e.target.value)}
                placeholder="AI, A.I."
              />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Description</label>
              <textarea
                rows={3}
                value={editDesc}
                onChange={(e) => setEditDesc(e.target.value)}
                className="w-full rounded-lg border border-border bg-surface p-2 text-xs text-foreground"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button size="sm" variant="ghost" type="button" onClick={() => setEditing(false)}>
                Cancel
              </Button>
              <Button size="sm" type="submit" disabled={updateMutation.isPending}>
                Save
              </Button>
            </div>
          </form>
        ) : (
          <div className="space-y-2">
            <p className="leading-relaxed text-foreground/90">
              {detail.description || "No description recorded."}
            </p>
            {detail.aliases.length > 0 && (
              <div className="flex flex-wrap gap-1">
                <span className="mr-1 text-muted">Aliases:</span>
                {detail.aliases.map((alias) => (
                  <Badge key={alias} tone="neutral">
                    {alias}
                  </Badge>
                ))}
              </div>
            )}
          </div>
        )}

        <div>
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Outgoing Relationships ({detail.outgoing_relationships.length})
          </h3>
          {detail.outgoing_relationships.length === 0 ? (
            <p className="text-muted">None</p>
          ) : (
            <div className="space-y-1.5">
              {detail.outgoing_relationships.map((rel) => (
                <button
                  key={rel.id}
                  type="button"
                  onClick={() => onSelectRelationship(rel)}
                  className="flex w-full items-center justify-between gap-2 rounded-lg border border-border bg-background/60 p-2 text-left transition-colors hover:border-border-strong hover:bg-surface-elevated"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 text-foreground">
                      <ArrowRight className="h-3 w-3 shrink-0 text-indigo-400" />
                      <span className="font-mono text-[10px] text-indigo-300">
                        {rel.relationship_type}
                      </span>
                      <span className="truncate font-medium">
                        {rel.target_entity_name}
                      </span>
                    </div>
                  </div>
                  <Badge
                    tone={
                      rel.extraction_method === "inferred"
                        ? "cyan"
                        : rel.extraction_method === "manual"
                          ? "emerald"
                          : "neutral"
                    }
                  >
                    {rel.extraction_method}
                  </Badge>
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Incoming Relationships ({detail.incoming_relationships.length})
          </h3>
          {detail.incoming_relationships.length === 0 ? (
            <p className="text-muted">None</p>
          ) : (
            <div className="space-y-1.5">
              {detail.incoming_relationships.map((rel) => (
                <button
                  key={rel.id}
                  type="button"
                  onClick={() => onSelectRelationship(rel)}
                  className="flex w-full items-center justify-between gap-2 rounded-lg border border-border bg-background/60 p-2 text-left transition-colors hover:border-border-strong hover:bg-surface-elevated"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 text-foreground">
                      <ArrowLeft className="h-3 w-3 shrink-0 text-cyan-400" />
                      <span className="truncate font-medium">
                        {rel.source_entity_name}
                      </span>
                      <span className="font-mono text-[10px] text-cyan-300">
                        {rel.relationship_type}
                      </span>
                    </div>
                  </div>
                  <Badge
                    tone={
                      rel.extraction_method === "inferred"
                        ? "cyan"
                        : rel.extraction_method === "manual"
                          ? "emerald"
                          : "neutral"
                    }
                  >
                    {rel.extraction_method}
                  </Badge>
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Connected Entities ({detail.connected_entities.length})
          </h3>
          {detail.connected_entities.length === 0 ? (
            <p className="text-muted">Isolated node</p>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {detail.connected_entities.map((neighbor) => (
                <button
                  key={neighbor.id}
                  type="button"
                  onClick={() => onSelectEntity(neighbor.id)}
                  className="rounded-md border border-border bg-surface-elevated px-2 py-1 text-[11px] text-foreground transition-colors hover:border-accent/50"
                >
                  {neighbor.name}
                </button>
              ))}
            </div>
          )}
        </div>

        <div>
          <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
            Source Documents ({detail.source_documents.length})
          </h3>
          {detail.source_documents.length === 0 ? (
            <p className="text-muted">Created manually</p>
          ) : (
            <div className="space-y-1.5">
              {detail.source_documents.map((doc) => (
                <div
                  key={doc.document_id}
                  className="flex items-center justify-between rounded-lg border border-border bg-background/60 p-2"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <FileText className="h-3.5 w-3.5 shrink-0 text-indigo-400" />
                    <span className="truncate text-foreground">{doc.title}</span>
                  </div>
                  <span className="font-mono text-[10px] text-muted">
                    {doc.mention_count}x
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {detail.related_notes.length > 0 && (
          <div>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted">
              Related Notes ({detail.related_notes.length})
            </h3>
            <div className="space-y-1.5">
              {detail.related_notes.map((note) => (
                <div
                  key={note.note_id}
                  className="flex items-center gap-2 rounded-lg border border-border bg-background/60 p-2"
                >
                  <StickyNote className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  <span className="truncate text-foreground">{note.title}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
