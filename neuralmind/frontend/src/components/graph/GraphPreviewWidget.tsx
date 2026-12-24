import { useQuery } from "@tanstack/react-query";
import {
  Background,
  MarkerType,
  ReactFlow,
  type Edge,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Loader2, Network } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { EntityNode, type EntityFlowNode } from "@/components/graph/EntityNode";
import { graphApi } from "@/lib/api";
import { computeForceLayout } from "@/lib/graphLayout";

const previewNodeTypes: NodeTypes = {
  entity: EntityNode,
};

export function GraphPreviewWidget() {
  const navigate = useNavigate();

  const { data: slice, isLoading } = useQuery({
    queryKey: ["graph", "preview"],
    queryFn: () => graphApi.slice({ limit: 16, offset: 0 }),
  });

  const { nodes, edges } = useMemo(() => {
    const entities = slice?.nodes ?? [];
    const rels = slice?.edges ?? [];
    const positions = computeForceLayout(entities, rels, {}, 60);

    const builtNodes: EntityFlowNode[] = entities.map((entity) => ({
      id: entity.id,
      type: "entity",
      position: positions[entity.id] ?? { x: 0, y: 0 },
      data: {
        label: entity.name,
        entityType: entity.entity_type,
        degree: entity.degree,
        documentCount: entity.document_count,
        isHighlighted: false,
        isDimmed: false,
        isFocusedCenter: false,
      },
    }));

    const builtEdges: Edge[] = rels.map((rel) => {
      const isInferred = rel.extraction_method === "inferred";
      const stroke = isInferred ? "#22D3EE" : "#6366F1";
      return {
        id: rel.id,
        source: rel.source_entity_id,
        target: rel.target_entity_id,
        markerEnd: { type: MarkerType.ArrowClosed, color: stroke },
        style: {
          stroke,
          strokeWidth: 1.4,
          strokeDasharray: isInferred ? "5 3" : undefined,
        },
      };
    });

    return { nodes: builtNodes, edges: builtEdges };
  }, [slice]);

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center rounded-lg border border-border bg-background/40 text-xs text-muted">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        Loading graph preview...
      </div>
    );
  }

  if (nodes.length === 0) {
    return (
      <div className="flex h-64 flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-background/50 p-6 text-center">
        <Network className="mb-3 h-8 w-8 text-muted/70" />
        <p className="text-sm font-medium text-foreground">
          No knowledge graph nodes yet
        </p>
        <p className="mt-1 max-w-md text-xs text-muted">
          Upload or paste a document to extract entities and render your interactive graph preview.
        </p>
      </div>
    );
  }

  return (
    <div className="h-64 overflow-hidden rounded-lg border border-border bg-background/60">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={previewNodeTypes}
        onNodeClick={() => navigate("/graph")}
        fitView
        nodesDraggable={false}
        nodesConnectable={false}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#1E2430" gap={20} size={1} />
      </ReactFlow>
    </div>
  );
}
