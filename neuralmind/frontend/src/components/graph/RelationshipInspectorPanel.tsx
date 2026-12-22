import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Edit3, FileText, Trash2, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ApiError, graphApi } from "@/lib/api";
import type { Relationship } from "@/types/graph";

interface RelationshipInspectorPanelProps {
  relationship: Relationship;
  supportedRelationshipTypes: string[];
  onClose: () => void;
  onUpdated: (updated: Relationship) => void;
  onDeleted: (relationshipId: string) => void;
}

export function RelationshipInspectorPanel({
  relationship,
  supportedRelationshipTypes,
  onClose,
  onUpdated,
  onDeleted,
}: RelationshipInspectorPanelProps) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [relType, setRelType] = useState(relationship.relationship_type);
  const [confidence, setConfidence] = useState(String(relationship.confidence));
  const [supportingText, setSupportingText] = useState(
    relationship.supporting_text
  );
  const [error, setError] = useState<string | null>(null);

  const updateMutation = useMutation({
    mutationFn: () =>
      graphApi.updateRelationship(relationship.id, {
        relationship_type: relType,
        confidence: Math.max(0, Math.min(1, Number(confidence) || 0.8)),
        supporting_text: supportingText,
      }),
    onSuccess: (updated) => {
      setEditing(false);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      onUpdated(updated);
    },
    onError: (err) => {
      setError(
        err instanceof ApiError ? err.message : "Failed to update relationship"
      );
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => graphApi.deleteRelationship(relationship.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onDeleted(relationship.id);
    },
  });

  const handleSave = (e: FormEvent) => {
    e.preventDefault();
    updateMutation.mutate();
  };

  const confidencePct = Math.round(relationship.confidence * 100);

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <div className="flex items-start justify-between gap-2 border-b border-border p-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Badge
              tone={
                relationship.extraction_method === "inferred"
                  ? "cyan"
                  : relationship.extraction_method === "manual"
                    ? "emerald"
                    : "accent"
              }
            >
              {relationship.extraction_method}
            </Badge>
            <span className="font-mono text-[11px] text-muted">
              {confidencePct}% confidence
            </span>
          </div>
          <h2 className="mt-1.5 text-sm font-semibold text-foreground">
            Relationship Evidence
          </h2>
        </div>
        <button
          type="button"
          aria-label="Close relationship panel"
          onClick={onClose}
          className="rounded p-1 text-muted hover:bg-surface-elevated hover:text-foreground"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto p-4 text-xs">
        <div className="rounded-lg border border-border bg-background/70 p-3">
          <div className="flex flex-wrap items-center gap-2 text-sm font-medium text-foreground">
            <span>{relationship.source_entity_name}</span>
            <ArrowRight className="h-3.5 w-3.5 text-indigo-400" />
            <Badge tone="neutral">{relationship.relationship_type}</Badge>
            <ArrowRight className="h-3.5 w-3.5 text-indigo-400" />
            <span>{relationship.target_entity_name}</span>
          </div>
          <div className="mt-3">
            <div className="mb-1 flex justify-between text-[11px] text-muted">
              <span>Confidence Indicator</span>
              <span className="font-mono">{confidencePct}%</span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-elevated">
              <div
                className={`h-full rounded-full ${
                  relationship.extraction_method === "inferred"
                    ? "bg-accent-cyan"
                    : "bg-accent"
                }`}
                style={{ width: `${confidencePct}%` }}
              />
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setRelType(relationship.relationship_type);
              setConfidence(String(relationship.confidence));
              setSupportingText(relationship.supporting_text);
              setEditing((prev) => !prev);
            }}
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            size="sm"
            variant="danger"
            disabled={deleteMutation.isPending}
            onClick={() => deleteMutation.mutate()}
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </Button>
        </div>

        {editing ? (
          <form
            onSubmit={handleSave}
            className="space-y-3 rounded-lg border border-border bg-background/70 p-3"
          >
            {error && <p className="text-rose-300">{error}</p>}
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Relationship Type</label>
              <select
                value={relType}
                onChange={(e) => setRelType(e.target.value)}
                className="h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground"
              >
                {supportedRelationshipTypes.map((rt) => (
                  <option key={rt} value={rt}>
                    {rt}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Confidence (0–1)</label>
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                value={confidence}
                onChange={(e) => setConfidence(e.target.value)}
                className="h-9 w-full rounded-lg border border-border bg-surface px-2.5 text-xs text-foreground"
              />
            </div>
            <div className="space-y-1">
              <label className="text-[11px] text-muted">Supporting Evidence</label>
              <textarea
                rows={4}
                value={supportingText}
                onChange={(e) => setSupportingText(e.target.value)}
                className="w-full rounded-lg border border-border bg-surface p-2 text-xs text-foreground"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button
                size="sm"
                variant="ghost"
                type="button"
                onClick={() => setEditing(false)}
              >
                Cancel
              </Button>
              <Button size="sm" type="submit" disabled={updateMutation.isPending}>
                Save
              </Button>
            </div>
          </form>
        ) : (
          <div className="space-y-4">
            <div>
              <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">
                Supporting Evidence
              </h3>
              <div className="rounded-lg border border-border bg-background/60 p-3 leading-relaxed text-foreground/90">
                {relationship.supporting_text ||
                  "No supporting text snippet recorded."}
              </div>
              {relationship.extraction_method === "inferred" && (
                <p className="mt-2 text-[11px] text-cyan-300/90">
                  This connection was inferred from contextual proximity rather than stated explicitly in a single sentence.
                </p>
              )}
            </div>

            <div>
              <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">
                Source Attribution
              </h3>
              {relationship.source_document_title ? (
                <div className="flex items-center gap-2 rounded-lg border border-border bg-background/60 p-2.5">
                  <FileText className="h-3.5 w-3.5 text-indigo-400" />
                  <span className="text-foreground">
                    {relationship.source_document_title}
                  </span>
                </div>
              ) : (
                <p className="text-muted">User-authored manual relationship</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
