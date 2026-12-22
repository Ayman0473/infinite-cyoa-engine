import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, GitMerge, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { ApiError, graphApi } from "@/lib/api";
import type { Entity, MergeCandidate } from "@/types/graph";

interface CreateEntityModalProps {
  supportedEntityTypes: string[];
  onClose: () => void;
}

export function CreateEntityModal({
  supportedEntityTypes,
  onClose,
}: CreateEntityModalProps) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [entityType, setEntityType] = useState(
    supportedEntityTypes[0] ?? "Concept"
  );
  const [description, setDescription] = useState("");
  const [aliases, setAliases] = useState("");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      graphApi.createEntity({
        name: name.trim(),
        entity_type: entityType,
        description,
        aliases: aliases
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : "Failed to create node");
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("Entity name is required.");
      return;
    }
    mutation.mutate();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-xl border border-border-strong bg-surface p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-foreground">
            Add Knowledge Node
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-muted hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {error && (
            <div className="rounded-lg border border-accent-rose/30 bg-accent-rose/10 p-2 text-rose-300">
              {error}
            </div>
          )}
          <div className="space-y-1">
            <label className="text-muted">Entity Name</label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Attention Mechanism"
              required
            />
          </div>
          <div className="space-y-1">
            <label className="text-muted">Category</label>
            <select
              value={entityType}
              onChange={(e) => setEntityType(e.target.value)}
              className="h-9 w-full rounded-lg border border-border bg-background px-3 text-xs text-foreground"
            >
              {supportedEntityTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-muted">Aliases (comma-separated)</label>
            <Input
              value={aliases}
              onChange={(e) => setAliases(e.target.value)}
              placeholder="Self-Attention, Scaled Dot-Product"
            />
          </div>
          <div className="space-y-1">
            <label className="text-muted">Description</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-border bg-background p-2.5 text-xs text-foreground"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Creating..." : "Create Node"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface CreateRelationshipModalProps {
  entities: Entity[];
  supportedRelationshipTypes: string[];
  onClose: () => void;
}

export function CreateRelationshipModal({
  entities,
  supportedRelationshipTypes,
  onClose,
}: CreateRelationshipModalProps) {
  const queryClient = useQueryClient();
  const [sourceId, setSourceId] = useState(entities[0]?.id ?? "");
  const [targetId, setTargetId] = useState(entities[1]?.id ?? "");
  const [relType, setRelType] = useState(
    supportedRelationshipTypes[0] ?? "RELATED_TO"
  );
  const [supportingText, setSupportingText] = useState("");
  const [confidence, setConfidence] = useState("1.0");
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      graphApi.createRelationship({
        source_entity_id: sourceId,
        target_entity_id: targetId,
        relationship_type: relType,
        confidence: Math.max(0, Math.min(1, Number(confidence) || 1)),
        supporting_text: supportingText,
        extraction_method: "manual",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (err) => {
      setError(
        err instanceof ApiError ? err.message : "Failed to create relationship"
      );
    },
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!sourceId || !targetId || sourceId === targetId) {
      setError("Select two distinct entities.");
      return;
    }
    mutation.mutate();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-xl border border-border-strong bg-surface p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-foreground">
            Create Manual Relationship
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-muted hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          {error && (
            <div className="rounded-lg border border-accent-rose/30 bg-accent-rose/10 p-2 text-rose-300">
              {error}
            </div>
          )}
          <div className="space-y-1">
            <label className="text-muted">Source Entity</label>
            <select
              value={sourceId}
              onChange={(e) => setSourceId(e.target.value)}
              className="h-9 w-full rounded-lg border border-border bg-background px-3 text-xs text-foreground"
            >
              {entities.map((ent) => (
                <option key={ent.id} value={ent.id}>
                  {ent.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-muted">Relationship Type</label>
            <select
              value={relType}
              onChange={(e) => setRelType(e.target.value)}
              className="h-9 w-full rounded-lg border border-border bg-background px-3 text-xs text-foreground"
            >
              {supportedRelationshipTypes.map((rt) => (
                <option key={rt} value={rt}>
                  {rt}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-muted">Target Entity</label>
            <select
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
              className="h-9 w-full rounded-lg border border-border bg-background px-3 text-xs text-foreground"
            >
              {entities.map((ent) => (
                <option key={ent.id} value={ent.id}>
                  {ent.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <label className="text-muted">Confidence (0–1)</label>
            <Input
              type="number"
              step="0.05"
              min="0"
              max="1"
              value={confidence}
              onChange={(e) => setConfidence(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <label className="text-muted">Supporting Note / Evidence</label>
            <textarea
              rows={3}
              value={supportingText}
              onChange={(e) => setSupportingText(e.target.value)}
              placeholder="Explain why these concepts are linked..."
              className="w-full rounded-lg border border-border bg-background p-2.5 text-xs text-foreground"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Linking..." : "Create Relationship"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface MergeReviewModalProps {
  candidates: MergeCandidate[];
  onClose: () => void;
}

export function MergeReviewModal({
  candidates,
  onClose,
}: MergeReviewModalProps) {
  const queryClient = useQueryClient();

  const approveMutation = useMutation({
    mutationFn: (id: string) => graphApi.approveMerge(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: (id: string) => graphApi.rejectMerge(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["graph"] });
    },
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-xl border border-border-strong bg-surface p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <GitMerge className="h-4 w-4 text-amber-400" />
            <h3 className="text-sm font-semibold text-foreground">
              Uncertain Entity Merge Candidates
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-muted hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {candidates.length === 0 ? (
          <p className="py-8 text-center text-xs text-muted">
            No pending merge suggestions. Ambiguous entity pairs appear here for review.
          </p>
        ) : (
          <div className="max-h-96 space-y-3 overflow-y-auto pr-1">
            {candidates.map((cand) => (
              <div
                key={cand.id}
                className="rounded-lg border border-border bg-background/70 p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 font-medium text-foreground">
                    <span>{cand.source_entity.name}</span>
                    <span className="text-muted">→</span>
                    <span>{cand.target_entity.name}</span>
                  </div>
                  <Badge tone="amber">
                    {Math.round(cand.similarity_score * 100)}% match
                  </Badge>
                </div>
                <p className="mt-1.5 text-muted">{cand.reason}</p>
                <div className="mt-3 flex justify-end gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={rejectMutation.isPending}
                    onClick={() => rejectMutation.mutate(cand.id)}
                  >
                    Keep Separate
                  </Button>
                  <Button
                    size="sm"
                    disabled={approveMutation.isPending}
                    onClick={() => approveMutation.mutate(cand.id)}
                  >
                    <Check className="h-3.5 w-3.5" />
                    Merge Entities
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
