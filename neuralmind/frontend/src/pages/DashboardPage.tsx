import { useQuery } from "@tanstack/react-query";
import { Activity, FileText, GitFork, Network, Upload } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { systemApi } from "@/lib/api";

export function DashboardPage() {
  const navigate = useNavigate();
  const { data: health } = useQuery({
    queryKey: ["system", "health"],
    queryFn: systemApi.health,
  });

  const stats = [
    { label: "Total Documents", value: "0", icon: FileText, hint: "Upload PDF, MD, DOCX, or TXT" },
    { label: "Knowledge Nodes", value: "0", icon: Network, hint: "Extracted entities & concepts" },
    { label: "Relationships", value: "0", icon: GitFork, hint: "Explicit & inferred edges" },
    { label: "Recent Activity", value: "0", icon: Activity, hint: "Ingestion & graph updates" },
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
          <CardHeader>
            <CardTitle>Knowledge Graph Preview</CardTitle>
            <CardDescription>
              Interactive graph canvas populates once documents are processed.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex h-64 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-6 text-center">
              <Network className="mb-3 h-8 w-8 text-muted/70" />
              <p className="text-sm font-medium text-foreground">
                No entities extracted yet
              </p>
              <p className="mt-1 max-w-md text-xs text-muted">
                Phase 2 &amp; Phase 3 will enable document ingestion, chunk embeddings, and entity-relationship extraction.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Activity</CardTitle>
            <CardDescription>Latest ingestion and graph events</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex h-64 items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-4 text-center text-xs text-muted">
              No recorded workspace activity yet.
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
