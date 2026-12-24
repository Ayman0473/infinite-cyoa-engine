import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  FileText,
  GitFork,
  Network,
  StickyNote,
  Upload,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { GraphPreviewWidget } from "@/components/graph/GraphPreviewWidget";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { dashboardApi, systemApi } from "@/lib/api";

export function DashboardPage() {
  const navigate = useNavigate();

  const { data: health } = useQuery({
    queryKey: ["system", "health"],
    queryFn: systemApi.health,
  });

  const { data: dashboard } = useQuery({
    queryKey: ["dashboard"],
    queryFn: dashboardApi.summary,
  });

  const stats = [
    {
      label: "Total Documents",
      value: String(dashboard?.total_documents ?? 0),
      icon: FileText,
      hint: `${dashboard?.total_chunks ?? 0} indexed chunks`,
    },
    {
      label: "Knowledge Nodes",
      value: String(dashboard?.total_entities ?? 0),
      icon: Network,
      hint: "Extracted entities & concepts",
    },
    {
      label: "Relationships",
      value: String(dashboard?.total_relationships ?? 0),
      icon: GitFork,
      hint: "Explicit & inferred edges",
    },
    {
      label: "Personal Notes",
      value: String(dashboard?.total_notes ?? 0),
      icon: StickyNote,
      hint: `${dashboard?.completed_documents ?? 0} docs completed`,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            Research Workspace Overview
          </h1>
          <p className="mt-1 text-sm text-muted">
            Transform unstructured documents and notes into a connected, verifiable knowledge graph.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {health && (
            <Badge tone="emerald">
              API: {health.status} ({health.database_dialect})
            </Badge>
          )}
          <Button onClick={() => navigate("/documents")}>
            <Upload className="h-4 w-4" />
            Ingest Document
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <Card key={stat.label}>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardTitle className="text-xs font-medium text-muted">
                  {stat.label}
                </CardTitle>
                <Icon className="h-4 w-4 text-indigo-400" />
              </CardHeader>
              <CardContent>
                <div className="font-mono text-2xl font-semibold text-foreground">
                  {stat.value}
                </div>
                <p className="mt-1 text-[11px] text-muted">{stat.hint}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recently Added Documents</CardTitle>
              <CardDescription>
                Latest ingested files and processing status
              </CardDescription>
            </div>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => navigate("/documents")}
            >
              View All
            </Button>
          </CardHeader>
          <CardContent>
            {!dashboard || dashboard.recent_documents.length === 0 ? (
              <div className="flex h-56 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-6 text-center">
                <FileText className="mb-3 h-7 w-7 text-muted/70" />
                <p className="text-sm font-medium text-foreground">
                  No documents ingested yet
                </p>
                <p className="mt-1 max-w-md text-xs text-muted">
                  Upload PDF, Markdown, DOCX, or TXT files to build searchable chunks and embeddings.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-border">
                {dashboard.recent_documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">
                        {doc.title}
                      </p>
                      <p className="font-mono text-[11px] text-muted">
                        {doc.file_type.toUpperCase()} • {doc.chunk_count} chunks
                      </p>
                    </div>
                    <Badge
                      tone={
                        doc.processing_status === "completed"
                          ? "emerald"
                          : doc.processing_status === "failed"
                            ? "rose"
                            : "amber"
                      }
                    >
                      {doc.processing_status}
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-indigo-400" />
              <span>Recent Activity</span>
            </CardTitle>
            <CardDescription>Latest workspace ingestion &amp; note events</CardDescription>
          </CardHeader>
          <CardContent>
            {!dashboard || dashboard.recent_activity.length === 0 ? (
              <div className="flex h-56 items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-4 text-center text-xs text-muted">
                No recorded workspace activity yet.
              </div>
            ) : (
              <div className="space-y-2.5">
                {dashboard.recent_activity.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-lg border border-border bg-background/60 p-2.5 text-xs"
                  >
                    <p className="text-foreground/90">{item.summary}</p>
                    <p className="mt-1 font-mono text-[10px] text-muted">
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Knowledge Graph Preview</CardTitle>
            <CardDescription>
              Interactive topology of your top entities — click any node to explore in full canvas
            </CardDescription>
          </div>
          <Button size="sm" variant="secondary" onClick={() => navigate("/graph")}>
            Explore Graph
          </Button>
        </CardHeader>
        <CardContent>
          <GraphPreviewWidget />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Most Connected Topics</CardTitle>
            <CardDescription>
              Highest-degree entities across your extracted knowledge graph
            </CardDescription>
          </div>
          <Button size="sm" variant="secondary" onClick={() => navigate("/graph")}>
            Open Graph
          </Button>
        </CardHeader>
        <CardContent>
          {!dashboard || dashboard.top_connected_topics.length === 0 ? (
            <p className="text-xs text-muted">
              Process documents to extract entities and inspect top connected topics.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
              {dashboard.top_connected_topics.map((topic) => (
                <div
                  key={topic.entity_id}
                  onClick={() => navigate("/graph")}
                  className="cursor-pointer rounded-lg border border-border bg-background/60 p-3 transition-colors hover:border-border-strong hover:bg-surface-elevated"
                >
                  <p className="truncate text-sm font-medium text-foreground">
                    {topic.name}
                  </p>
                  <div className="mt-2 flex items-center justify-between">
                    <Badge tone="accent">{topic.entity_type}</Badge>
                    <span className="font-mono text-xs text-muted">
                      {topic.connection_count} links
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
