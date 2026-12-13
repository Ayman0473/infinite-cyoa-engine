import { Compass, FileText, MessageSquare, Network, StickyNote } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";

interface SectionShellProps {
  title: string;
  description: string;
  phase: string;
  icon: "graph" | "documents" | "notes" | "assistant" | "discovery";
}

const iconMap = {
  graph: Network,
  documents: FileText,
  notes: StickyNote,
  assistant: MessageSquare,
  discovery: Compass,
};

function SectionShell({ title, description, phase, icon }: SectionShellProps) {
  const Icon = iconMap[icon];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            {title}
          </h1>
          <p className="mt-1 text-sm text-muted">{description}</p>
        </div>
        <Badge tone="accent">{phase}</Badge>
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Icon className="h-4 w-4 text-indigo-400" />
            <span>{title} Workspace</span>
          </CardTitle>
          <CardDescription>
            Module scaffold ready for backend pipeline integration.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex h-72 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-6 text-center">
            <Icon className="mb-3 h-8 w-8 text-muted/70" />
            <p className="text-sm font-medium text-foreground">
              {title} activates in {phase}
            </p>
            <p className="mt-1 max-w-md text-xs text-muted">
              No synthetic or placeholder records are displayed; all data in this view comes strictly from processed user documents and extracted graph state.
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export function GraphPage() {
  return (
    <SectionShell
      title="Knowledge Graph"
      description="Explore explicit and AI-inferred relationships across entities, concepts, and source documents."
      phase="Phase 3–4"
      icon="graph"
    />
  );
}

export function DocumentsPage() {
  return (
    <SectionShell
      title="Documents"
      description="Upload PDF, Markdown, DOCX, TXT, or raw text and monitor chunking, embeddings, and graph extraction."
      phase="Phase 2"
      icon="documents"
    />
  );
}

export function NotesPage() {
  return (
    <SectionShell
      title="Notes"
      description="Author structured research notes linked directly to entities and source documents."
      phase="Phase 2–3"
      icon="notes"
    />
  );
}

export function AssistantPage() {
  return (
    <SectionShell
      title="AI Knowledge Assistant"
      description="Ask grounded questions across your documents and knowledge graph with verifiable citations."
      phase="Phase 5"
      icon="assistant"
    />
  );
}

export function DiscoveryPage() {
  return (
    <SectionShell
      title="Knowledge Discovery"
      description="Uncover central hubs, bridge paths, isolated concepts, duplicate candidates, and knowledge gaps."
      phase="Phase 6"
      icon="discovery"
    />
  );
}
