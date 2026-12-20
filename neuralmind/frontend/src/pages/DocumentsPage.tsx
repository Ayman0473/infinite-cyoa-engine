import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useState, type DragEvent, type FormEvent } from "react";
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
import { ApiError, documentsApi } from "@/lib/api";
import { useUiStore } from "@/store/uiStore";
import type { DocumentSummary, ProcessingStatus } from "@/types/document";

const statusBadgeConfig: Record<
  ProcessingStatus,
  { tone: "amber" | "cyan" | "emerald" | "rose"; label: string }
> = {
  pending: { tone: "amber", label: "Pending" },
  processing: { tone: "cyan", label: "Processing" },
  completed: { tone: "emerald", label: "Completed" },
  failed: { tone: "rose", label: "Failed" },
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentsPage() {
  const queryClient = useQueryClient();
  const globalSearchQuery = useUiStore((s) => s.globalSearchQuery);

  const [mode, setMode] = useState<"upload" | "paste">("upload");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [title, setTitle] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [pastedText, setPastedText] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [inspectedDocId, setInspectedDocId] = useState<string | null>(null);

  const {
    data: documents = [],
    isLoading,
    error: listError,
  } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
    refetchInterval: (query) => {
      const rows = query.state.data;
      if (
        rows?.some(
          (doc) =>
            doc.processing_status === "pending" ||
            doc.processing_status === "processing"
        )
      ) {
        return 2000;
      }
      return false;
    },
  });

  const { data: inspectedDoc, isLoading: inspectingLoading } = useQuery({
    queryKey: ["documents", inspectedDocId],
    queryFn: () => documentsApi.get(inspectedDocId!),
    enabled: Boolean(inspectedDocId),
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["documents"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const uploadMutation = useMutation({
    mutationFn: () => {
      if (!selectedFile) throw new Error("Select a file to upload.");
      return documentsApi.upload(selectedFile, title, sourceUrl);
    },
    onSuccess: () => {
      setSelectedFile(null);
      setTitle("");
      setSourceUrl("");
      setFormError(null);
      refreshAll();
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : "Upload failed.");
    },
  });

  const pasteMutation = useMutation({
    mutationFn: () =>
      documentsApi.ingestText({
        title: title.trim(),
        content: pastedText,
        source_url: sourceUrl.trim() || undefined,
      }),
    onSuccess: () => {
      setTitle("");
      setSourceUrl("");
      setPastedText("");
      setFormError(null);
      refreshAll();
    },
    onError: (err) => {
      setFormError(err instanceof ApiError ? err.message : "Ingestion failed.");
    },
  });

  const retryMutation = useMutation({
    mutationFn: (id: string) => documentsApi.retry(id),
    onSuccess: refreshAll,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => documentsApi.delete(id),
    onSuccess: (_data, deletedId) => {
      if (inspectedDocId === deletedId) {
        setInspectedDocId(null);
      }
      refreshAll();
    },
  });

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      setSelectedFile(file);
      setFormError(null);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (mode === "upload") {
      if (!selectedFile) {
        setFormError("Please choose a PDF, TXT, Markdown, or DOCX file.");
        return;
      }
      uploadMutation.mutate();
    } else {
      if (!title.trim() || !pastedText.trim()) {
        setFormError("Both title and text content are required.");
        return;
      }
      pasteMutation.mutate();
    }
  };

  const filteredDocuments = documents.filter((doc) => {
    const q = globalSearchQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      doc.title.toLowerCase().includes(q) ||
      doc.filename.toLowerCase().includes(q) ||
      doc.file_type.toLowerCase().includes(q)
    );
  });

  const isSubmitting = uploadMutation.isPending || pasteMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            Documents
          </h1>
          <p className="mt-1 text-sm text-muted">
            Ingest PDF, Markdown, DOCX, TXT, or pasted sources into normalized searchable chunks and embeddings.
          </p>
        </div>
        <Badge tone="accent">{documents.length} Sources</Badge>
      </div>

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>Knowledge Ingestion</CardTitle>
            <CardDescription>
              Files are validated, cleaned, chunked, and embedded asynchronously.
            </CardDescription>
          </div>
          <div className="flex rounded-lg border border-border bg-background p-1">
            <button
              type="button"
              onClick={() => {
                setMode("upload");
                setFormError(null);
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                mode === "upload"
                  ? "bg-accent text-white"
                  : "text-muted hover:text-foreground"
              }`}
            >
              Upload File
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("paste");
                setFormError(null);
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                mode === "paste"
                  ? "bg-accent text-white"
                  : "text-muted hover:text-foreground"
              }`}
            >
              Paste Text
            </button>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {formError && (
              <div className="flex items-center gap-2 rounded-lg border border-accent-rose/30 bg-accent-rose/10 px-3 py-2 text-xs text-rose-300">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{formError}</span>
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="doc-title" className="text-xs font-medium text-muted">
                  Title {mode === "upload" ? "(optional)" : "(required)"}
                </label>
                <Input
                  id="doc-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Attention Is All You Need"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="doc-url" className="text-xs font-medium text-muted">
                  Source Reference / URL (optional)
                </label>
                <Input
                  id="doc-url"
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  placeholder="https://arxiv.org/abs/..."
                />
              </div>
            </div>

            {mode === "upload" ? (
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={handleDrop}
                className={`flex flex-col items-center justify-center rounded-xl border border-dashed p-6 text-center transition-colors ${
                  dragActive
                    ? "border-accent bg-accent/10"
                    : "border-border-strong bg-background/60"
                }`}
              >
                <Upload className="mb-2 h-7 w-7 text-indigo-400" />
                <p className="text-sm font-medium text-foreground">
                  {selectedFile
                    ? `${selectedFile.name} (${formatBytes(selectedFile.size)})`
                    : "Drop a PDF, DOCX, Markdown, or TXT file here"}
                </p>
                <p className="mt-1 text-xs text-muted">
                  Maximum file size: 25 MB
                </p>
                <label className="mt-3 cursor-pointer rounded-lg border border-border bg-surface-elevated px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-border/60">
                  Browse File
                  <input
                    type="file"
                    accept=".pdf,.txt,.md,.docx"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0] ?? null;
                      setSelectedFile(file);
                      setFormError(null);
                    }}
                  />
                </label>
              </div>
            ) : (
              <div className="space-y-1.5">
                <label htmlFor="paste-content" className="text-xs font-medium text-muted">
                  Content
                </label>
                <textarea
                  id="paste-content"
                  rows={6}
                  value={pastedText}
                  onChange={(e) => setPastedText(e.target.value)}
                  placeholder="Paste research excerpts, lecture notes, or article text..."
                  className="w-full rounded-lg border border-border bg-background/70 p-3 text-sm text-foreground placeholder:text-muted/70 focus:border-accent/70 focus:outline-none focus:ring-1 focus:ring-accent/40"
                />
              </div>
            )}

            <div className="flex justify-end">
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Ingesting...
                  </>
                ) : (
                  <>
                    <Upload className="h-4 w-4" />
                    {mode === "upload" ? "Upload & Process" : "Ingest Text"}
                  </>
                )}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className={`grid gap-5 ${inspectedDocId ? "lg:grid-cols-3" : "grid-cols-1"}`}>
        <Card className={inspectedDocId ? "lg:col-span-2" : ""}>
          <CardHeader>
            <CardTitle>Document Repository</CardTitle>
            <CardDescription>
              All uploaded documents and text sources in your isolated repository.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="flex h-40 items-center justify-center text-xs text-muted">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Loading documents...
              </div>
            ) : listError ? (
              <div className="rounded-lg border border-accent-rose/30 bg-accent-rose/10 p-4 text-xs text-rose-300">
                Failed to load documents.
              </div>
            ) : filteredDocuments.length === 0 ? (
              <div className="flex h-44 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/40 p-6 text-center">
                <FileText className="mb-2 h-7 w-7 text-muted/70" />
                <p className="text-sm font-medium text-foreground">
                  No documents match your view
                </p>
                <p className="mt-1 text-xs text-muted">
                  Upload a file or paste text above to start building your knowledge base.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-border">
                {filteredDocuments.map((doc: DocumentSummary) => {
                  const statusCfg =
                    statusBadgeConfig[doc.processing_status] ??
                    statusBadgeConfig.pending;
                  return (
                    <div
                      key={doc.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3.5 first:pt-0 last:pb-0"
                    >
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="truncate text-sm font-medium text-foreground">
                            {doc.title}
                          </span>
                          <Badge tone="neutral" className="uppercase">
                            {doc.file_type}
                          </Badge>
                          <Badge tone={statusCfg.tone}>
                            {doc.processing_status === "completed" && (
                              <CheckCircle2 className="h-3 w-3" />
                            )}
                            {doc.processing_status === "processing" && (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            )}
                            {doc.processing_status === "pending" && (
                              <Clock className="h-3 w-3" />
                            )}
                            {doc.processing_status === "failed" && (
                              <AlertCircle className="h-3 w-3" />
                            )}
                            {statusCfg.label}
                          </Badge>
                        </div>
                        <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
                          <span className="font-mono">{doc.filename}</span>
                          <span>{formatBytes(doc.file_size_bytes)}</span>
                          <span>{doc.chunk_count} chunks</span>
                          <span>{doc.entity_count} entities</span>
                          <span>
                            {new Date(doc.created_at).toLocaleDateString()}
                          </span>
                        </div>
                        {doc.error_message && (
                          <p className="text-xs text-rose-300">
                            {doc.error_message}
                          </p>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setInspectedDocId(doc.id)}
                        >
                          <Eye className="h-3.5 w-3.5" />
                          Inspect
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Retry / Reprocess"
                          disabled={retryMutation.isPending}
                          onClick={() => retryMutation.mutate(doc.id)}
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          title="Delete document"
                          disabled={deleteMutation.isPending}
                          onClick={() => deleteMutation.mutate(doc.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5 text-accent-rose" />
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {inspectedDocId && (
          <Card className="h-fit">
            <CardHeader className="flex flex-row items-start justify-between gap-2">
              <div className="min-w-0">
                <CardTitle className="truncate">
                  {inspectedDoc?.title ?? "Inspecting Document"}
                </CardTitle>
                <CardDescription>
                  Normalized text &amp; embedded chunks
                </CardDescription>
              </div>
              <button
                type="button"
                aria-label="Close inspector"
                onClick={() => setInspectedDocId(null)}
                className="rounded p-1 text-muted hover:bg-surface-elevated hover:text-foreground"
              >
                <X className="h-4 w-4" />
              </button>
            </CardHeader>
            <CardContent className="space-y-4">
              {inspectingLoading || !inspectedDoc ? (
                <div className="flex h-32 items-center justify-center text-xs text-muted">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Loading document details...
                </div>
              ) : (
                <>
                  <div className="flex flex-wrap gap-2">
                    <Badge tone="cyan">
                      {inspectedDoc.chunks.length} Chunks
                    </Badge>
                    <Badge tone="emerald">
                      {
                        inspectedDoc.chunks.filter((c) => c.has_embedding)
                          .length
                      }{" "}
                      Embedded
                    </Badge>
                  </div>
                  <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                    {inspectedDoc.chunks.length === 0 ? (
                      <p className="text-xs text-muted">
                        No chunks available yet.
                      </p>
                    ) : (
                      inspectedDoc.chunks.map((chunk) => (
                        <div
                          key={chunk.id}
                          className="rounded-lg border border-border bg-background/70 p-3 text-xs"
                        >
                          <div className="mb-1.5 flex items-center justify-between font-mono text-[11px] text-muted">
                            <span>Chunk #{chunk.chunk_index + 1}</span>
                            <span>{chunk.token_count} tokens</span>
                          </div>
                          <p className="whitespace-pre-wrap leading-relaxed text-foreground/90">
                            {chunk.content}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
