import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type NodeMouseHandler,
  type EdgeMouseHandler,
  type NodeTypes,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  ChevronLeft,
  ChevronRight,
  GitMerge,
  Link2,
  Loader2,
  Network,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { EntityNode, type EntityFlowNode } from "@/components/graph/EntityNode";
import {
  CreateEntityModal,
  CreateRelationshipModal,
  MergeReviewModal,
} from "@/components/graph/GraphModals";
import { NodeInspectorPanel } from "@/components/graph/NodeInspectorPanel";
import { RelationshipInspectorPanel } from "@/components/graph/RelationshipInspectorPanel";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { documentsApi, graphApi } from "@/lib/api";
import { computeForceLayout, type NodePosition } from "@/lib/graphLayout";
import { ENTITY_TYPE_STYLES } from "@/lib/graphTheme";
import { useUiStore } from "@/store/uiStore";
import type { Entity, Relationship } from "@/types/graph";

const nodeTypes: NodeTypes = {
  entity: EntityNode,
};

const PAGE_LIMIT = 60;

export function GraphPage() {
  const globalSearchQuery = useUiStore((s) => s.globalSearchQuery);

  // Filters & pagination
  const [searchInput, setSearchInput] = useState("");
  const [entityTypeFilter, setEntityTypeFilter] = useState("");
  const [documentFilter, setDocumentFilter] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [hiddenRelTypes, setHiddenRelTypes] = useState<string[]>([]);
  const [offset, setOffset] = useState(0);

  // Selection, expansion, collapse, and focus state
  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(null);
  const [selectedRelationship, setSelectedRelationship] =
    useState<Relationship | null>(null);
  const [focusEntityId, setFocusEntityId] = useState<string | null>(null);
  const [collapsedIds, setCollapsedIds] = useState<Set<string>>(new Set());
  const [extraEntities, setExtraEntities] = useState<Entity[]>([]);
  const [extraEdges, setExtraEdges] = useState<Relationship[]>([]);

  // Modals
  const [showCreateEntity, setShowCreateEntity] = useState(false);
  const [showCreateRel, setShowCreateRel] = useState(false);
  const [showMergeReview, setShowMergeReview] = useState(false);

  const positionsRef = useRef<Record<string, NodePosition>>({});

  const { data: stats } = useQuery({
    queryKey: ["graph", "stats"],
    queryFn: graphApi.stats,
  });

  const { data: documents = [] } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
  });

  const { data: mergeCandidates = [] } = useQuery({
    queryKey: ["graph", "merge-candidates"],
    queryFn: graphApi.listMergeCandidates,
  });

  const visibleRelTypes = useMemo(() => {
    const all = stats?.supported_relationship_types ?? [];
    if (hiddenRelTypes.length === 0 || all.length === 0) return undefined;
    const allowed = all.filter((t) => !hiddenRelTypes.includes(t));
    return allowed.length > 0 ? allowed.join(",") : "__NONE__";
  }, [stats?.supported_relationship_types, hiddenRelTypes]);

  const { data: graphSlice, isLoading } = useQuery({
    queryKey: [
      "graph",
      "slice",
      entityTypeFilter,
      documentFilter,
      methodFilter,
      visibleRelTypes,
      offset,
    ],
    queryFn: () =>
      graphApi.slice({
        entity_type: entityTypeFilter || undefined,
        document_id: documentFilter || undefined,
        extraction_method: methodFilter || undefined,
        relationship_type: visibleRelTypes,
        limit: PAGE_LIMIT,
        offset,
      }),
  });

  const { data: selectedEntityDetail, isLoading: detailLoading } = useQuery({
    queryKey: ["graph", "entity", selectedEntityId],
    queryFn: () => graphApi.getEntity(selectedEntityId!),
    enabled: Boolean(selectedEntityId),
  });

  // Merge base slice with expanded neighbor nodes & edges, excluding collapsed leaves
  const mergedEntities = useMemo(() => {
    const map = new Map<string, Entity>();
    for (const ent of graphSlice?.nodes ?? []) {
      if (!collapsedIds.has(ent.id)) map.set(ent.id, ent);
    }
    for (const ent of extraEntities) {
      if (!collapsedIds.has(ent.id) && !map.has(ent.id)) {
        map.set(ent.id, ent);
      }
    }
    return Array.from(map.values());
  }, [graphSlice?.nodes, extraEntities, collapsedIds]);

  const mergedEdges = useMemo(() => {
    const nodeIds = new Set(mergedEntities.map((e) => e.id));
    const map = new Map<string, Relationship>();
    for (const rel of graphSlice?.edges ?? []) {
      if (
        nodeIds.has(rel.source_entity_id) &&
        nodeIds.has(rel.target_entity_id) &&
        !hiddenRelTypes.includes(rel.relationship_type)
      ) {
        map.set(rel.id, rel);
      }
    }
    for (const rel of extraEdges) {
      if (
        nodeIds.has(rel.source_entity_id) &&
        nodeIds.has(rel.target_entity_id) &&
        !hiddenRelTypes.includes(rel.relationship_type) &&
        !map.has(rel.id)
      ) {
        map.set(rel.id, rel);
      }
    }
    return Array.from(map.values());
  }, [graphSlice?.edges, extraEdges, mergedEntities, hiddenRelTypes]);

  const activeSearch = (searchInput || globalSearchQuery).trim().toLowerCase();

  // Compute focus-mode visible neighborhood set
  const focusNeighborIds = useMemo(() => {
    if (!focusEntityId) return null;
    const set = new Set<string>([focusEntityId]);
    for (const rel of mergedEdges) {
      if (rel.source_entity_id === focusEntityId) set.add(rel.target_entity_id);
      if (rel.target_entity_id === focusEntityId) set.add(rel.source_entity_id);
    }
    return set;
  }, [focusEntityId, mergedEdges]);

  const [flowNodes, setFlowNodes, onNodesChange] = useNodesState<EntityFlowNode>([]);
  const [flowEdges, setFlowEdges, onEdgesChange] = useEdgesState<Edge>([]);

  const syncLayout = useCallback(
    (forceReset = false) => {
      if (forceReset) {
        positionsRef.current = {};
      }
      const nextPositions = computeForceLayout(
        mergedEntities,
        mergedEdges,
        forceReset ? {} : positionsRef.current
      );
      positionsRef.current = nextPositions;

      const builtNodes: EntityFlowNode[] = mergedEntities.map((entity) => {
        const isHighlighted = Boolean(
          activeSearch &&
            (entity.name.toLowerCase().includes(activeSearch) ||
              entity.aliases.some((a) => a.toLowerCase().includes(activeSearch)))
        );
        const isDimmed = Boolean(
          (focusNeighborIds && !focusNeighborIds.has(entity.id)) ||
            (activeSearch && !isHighlighted)
        );
        return {
          id: entity.id,
          type: "entity",
          position: nextPositions[entity.id] ?? { x: 0, y: 0 },
          selected: entity.id === selectedEntityId,
          data: {
            label: entity.name,
            entityType: entity.entity_type,
            degree: entity.degree,
            documentCount: entity.document_count,
            isHighlighted,
            isDimmed,
            isFocusedCenter: entity.id === focusEntityId,
          },
        };
      });

      const builtEdges: Edge[] = mergedEdges.map((rel) => {
        const isInferred = rel.extraction_method === "inferred";
        const isManual = rel.extraction_method === "manual";
        const strokeColor = isInferred
          ? "#22D3EE"
          : isManual
            ? "#10B981"
            : "#6366F1";
        const dimmed = Boolean(
          focusNeighborIds &&
            (!focusNeighborIds.has(rel.source_entity_id) ||
              !focusNeighborIds.has(rel.target_entity_id))
        );

        return {
          id: rel.id,
          source: rel.source_entity_id,
          target: rel.target_entity_id,
          label: isInferred
            ? `${rel.relationship_type} (inferred)`
            : rel.relationship_type,
          animated: isInferred,
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: strokeColor,
            width: 16,
            height: 16,
          },
          style: {
            stroke: strokeColor,
            strokeWidth: selectedRelationship?.id === rel.id ? 2.6 : 1.6,
            strokeDasharray: isInferred ? "6 4" : undefined,
            opacity: dimmed ? 0.15 : Math.max(0.45, rel.confidence),
          },
          labelStyle: {
            fill: "#CBD5E1",
            fontSize: 10,
            fontFamily: "JetBrains Mono, monospace",
          },
          labelBgStyle: {
            fill: "#0B0D11",
            fillOpacity: 0.85,
          },
          data: rel as unknown as Record<string, unknown>,
        };
      });

      setFlowNodes(builtNodes);
      setFlowEdges(builtEdges);
    },
    [
      mergedEntities,
      mergedEdges,
      activeSearch,
      focusNeighborIds,
      focusEntityId,
      selectedEntityId,
      selectedRelationship?.id,
      setFlowNodes,
      setFlowEdges,
    ]
  );

  useEffect(() => {
    syncLayout(false);
  }, [syncLayout]);

  const handleNodeDragStop: NodeMouseHandler<EntityFlowNode> = (_evt, node) => {
    positionsRef.current[node.id] = { x: node.position.x, y: node.position.y };
  };

  const handleNodeClick: NodeMouseHandler<EntityFlowNode> = (_evt, node) => {
    setSelectedRelationship(null);
    setSelectedEntityId(node.id);
  };

  const handleEdgeClick: EdgeMouseHandler = (_evt, edge) => {
    const found = mergedEdges.find((r) => r.id === edge.id) ?? null;
    if (found) {
      setSelectedEntityId(null);
      setSelectedRelationship(found);
    }
  };

  const handleExpandNeighbors = async (entityId: string) => {
    const neighbors = await graphApi.getNeighbors(entityId, 1, 50);
    setCollapsedIds((prev) => {
      const next = new Set(prev);
      neighbors.nodes.forEach((n) => next.delete(n.id));
      return next;
    });
    setExtraEntities((prev) => {
      const ids = new Set(prev.map((e) => e.id));
      const added = neighbors.nodes.filter((n) => !ids.has(n.id));
      return [...prev, ...added];
    });
    setExtraEdges((prev) => {
      const ids = new Set(prev.map((e) => e.id));
      const added = neighbors.edges.filter((e) => !ids.has(e.id));
      return [...prev, ...added];
    });
  };

  const handleCollapseBranches = (entityId: string) => {
    // Collapse neighbors of `entityId` that only connect to `entityId` in the current view
    const degreeInView = new Map<string, number>();
    const adjacentToCenter = new Set<string>();
    for (const rel of mergedEdges) {
      degreeInView.set(
        rel.source_entity_id,
        (degreeInView.get(rel.source_entity_id) ?? 0) + 1
      );
      degreeInView.set(
        rel.target_entity_id,
        (degreeInView.get(rel.target_entity_id) ?? 0) + 1
      );
      if (rel.source_entity_id === entityId) adjacentToCenter.add(rel.target_entity_id);
      if (rel.target_entity_id === entityId) adjacentToCenter.add(rel.source_entity_id);
    }

    const leavesToCollapse = Array.from(adjacentToCenter).filter(
      (id) => (degreeInView.get(id) ?? 0) <= 1
    );
    if (leavesToCollapse.length === 0) return;

    setCollapsedIds((prev) => {
      const next = new Set(prev);
      leavesToCollapse.forEach((id) => next.add(id));
      return next;
    });
  };

  const toggleRelTypeVisibility = (relType: string) => {
    setOffset(0);
    setHiddenRelTypes((prev) =>
      prev.includes(relType)
        ? prev.filter((item) => item !== relType)
        : [...prev, relType]
    );
  };

  const resetView = () => {
    setEntityTypeFilter("");
    setDocumentFilter("");
    setMethodFilter("");
    setHiddenRelTypes([]);
    setSearchInput("");
    setFocusEntityId(null);
    setCollapsedIds(new Set());
    setExtraEntities([]);
    setExtraEdges([]);
    setOffset(0);
    syncLayout(true);
  };

  const totalNodes = graphSlice?.total_nodes ?? 0;
  const hasPrevPage = offset > 0;
  const hasNextPage = offset + PAGE_LIMIT < totalNodes;

  return (
    <div className="flex h-[calc(100vh-7.5rem)] flex-col gap-3">
      {/* Header & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            Knowledge Graph
          </h1>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
            <span>{stats?.total_nodes ?? 0} nodes</span>
            <span>•</span>
            <span>{stats?.total_edges ?? 0} edges</span>
            <span>•</span>
            <span className="text-indigo-300">
              {stats?.explicit_edges ?? 0} explicit
            </span>
            <span>•</span>
            <span className="text-cyan-300">
              {stats?.inferred_edges ?? 0} inferred
            </span>
            <span>•</span>
            <span className="text-emerald-300">
              {stats?.manual_edges ?? 0} manual
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setShowMergeReview(true)}
          >
            <GitMerge className="h-3.5 w-3.5 text-amber-400" />
            Merge Review
            {mergeCandidates.length > 0 && (
              <Badge tone="amber">{mergeCandidates.length}</Badge>
            )}
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setShowCreateEntity(true)}
          >
            <Plus className="h-3.5 w-3.5" />
            Add Node
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={mergedEntities.length < 2}
            onClick={() => setShowCreateRel(true)}
          >
            <Link2 className="h-3.5 w-3.5" />
            Link Nodes
          </Button>
        </div>
      </div>

      {/* Filter & Pagination Bar */}
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-surface/90 p-2.5">
        <div className="relative min-w-[180px] flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted" />
          <Input
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Highlight node by name or alias..."
            className="h-8 bg-background/70 pl-8 text-xs"
          />
        </div>

        <select
          aria-label="Filter by entity category"
          value={entityTypeFilter}
          onChange={(e) => {
            setEntityTypeFilter(e.target.value);
            setOffset(0);
          }}
          className="h-8 rounded-lg border border-border bg-background/70 px-2.5 text-xs text-foreground"
        >
          <option value="">All Categories</option>
          {(stats?.supported_entity_types ?? Object.keys(ENTITY_TYPE_STYLES)).map(
            (type) => (
              <option key={type} value={type}>
                {type}
              </option>
            )
          )}
        </select>

        <select
          aria-label="Filter by source document"
          value={documentFilter}
          onChange={(e) => {
            setDocumentFilter(e.target.value);
            setOffset(0);
          }}
          className="h-8 max-w-[200px] rounded-lg border border-border bg-background/70 px-2.5 text-xs text-foreground"
        >
          <option value="">All Documents</option>
          {documents.map((doc) => (
            <option key={doc.id} value={doc.id}>
              {doc.title}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by extraction method"
          value={methodFilter}
          onChange={(e) => {
            setMethodFilter(e.target.value);
            setOffset(0);
          }}
          className="h-8 rounded-lg border border-border bg-background/70 px-2.5 text-xs text-foreground"
        >
          <option value="">All Methods</option>
          <option value="explicit">Explicit Only</option>
          <option value="inferred">Inferred Only</option>
          <option value="manual">Manual Only</option>
        </select>

        <Button
          size="sm"
          variant="ghost"
          title="Recompute force layout"
          onClick={() => syncLayout(true)}
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Layout
        </Button>

        <Button
          size="sm"
          variant="ghost"
          title="Reset filters and collapsed nodes"
          onClick={resetView}
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </Button>

        {totalNodes > PAGE_LIMIT && (
          <div className="flex items-center gap-1 border-l border-border pl-2 text-xs text-muted">
            <Button
              size="sm"
              variant="ghost"
              disabled={!hasPrevPage}
              onClick={() => setOffset((o) => Math.max(0, o - PAGE_LIMIT))}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </Button>
            <span className="font-mono text-[11px]">
              {offset + 1}–{Math.min(offset + PAGE_LIMIT, totalNodes)} / {totalNodes}
            </span>
            <Button
              size="sm"
              variant="ghost"
              disabled={!hasNextPage}
              onClick={() => setOffset((o) => o + PAGE_LIMIT)}
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        )}
      </div>

      {/* Relationship Category Toggles */}
      {stats && stats.supported_relationship_types.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="mr-1 text-muted">Edges:</span>
          {stats.supported_relationship_types.map((rt) => {
            const active = !hiddenRelTypes.includes(rt);
            return (
              <button
                key={rt}
                type="button"
                onClick={() => toggleRelTypeVisibility(rt)}
                className={`rounded-md border px-2 py-0.5 font-mono transition-colors ${
                  active
                    ? "border-accent/40 bg-accent/15 text-indigo-200"
                    : "border-border bg-surface text-muted/60 line-through"
                }`}
              >
                {rt}
              </button>
            );
          })}
        </div>
      )}

      {/* Canvas + Inspector Split */}
      <div className="relative flex min-h-0 flex-1 overflow-hidden rounded-xl border border-border bg-surface/60">
        <div className="relative flex-1">
          {isLoading ? (
            <div className="flex h-full items-center justify-center text-xs text-muted">
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Loading knowledge graph...
            </div>
          ) : mergedEntities.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center p-8 text-center">
              <Network className="mb-3 h-10 w-10 text-muted/60" />
              <p className="text-sm font-medium text-foreground">
                No graph nodes match your current filters
              </p>
              <p className="mt-1 max-w-md text-xs text-muted">
                Ingest a document in Documents, add a manual node above, or reset active filters.
              </p>
            </div>
          ) : (
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={handleNodeClick}
              onEdgeClick={handleEdgeClick}
              onNodeDragStop={handleNodeDragStop}
              fitView
              minZoom={0.2}
              maxZoom={2}
              proOptions={{ hideAttribution: true }}
            >
              <Background color="#1E2430" gap={22} size={1} />
              <Controls className="!border-border !bg-surface !text-foreground" />
              <MiniMap
                nodeColor="#6366F1"
                maskColor="rgba(11, 13, 17, 0.75)"
                className="!border !border-border !bg-surface"
              />
            </ReactFlow>
          )}

          {/* Visual Legend */}
          <div className="pointer-events-none absolute bottom-3 left-14 flex flex-wrap items-center gap-3 rounded-lg border border-border bg-surface/90 px-3 py-1.5 text-[10px] text-muted backdrop-blur-sm">
            <span className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 bg-accent" />
              Explicit
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 border-t-2 border-dashed border-accent-cyan" />
              Inferred
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 bg-accent-emerald" />
              Manual
            </span>
            {focusEntityId && (
              <button
                type="button"
                onClick={() => setFocusEntityId(null)}
                className="pointer-events-auto ml-1 rounded bg-accent/20 px-1.5 py-0.5 text-cyan-300 hover:bg-accent/30"
              >
                Exit Focus Mode
              </button>
            )}
          </div>
        </div>

        {(selectedEntityId || selectedRelationship) && (
          <aside className="w-80 shrink-0 border-l border-border bg-surface/95 lg:w-96">
            {selectedEntityId ? (
              <NodeInspectorPanel
                detail={selectedEntityDetail}
                isLoading={detailLoading}
                supportedEntityTypes={
                  stats?.supported_entity_types ?? Object.keys(ENTITY_TYPE_STYLES)
                }
                isFocusMode={focusEntityId === selectedEntityId}
                onClose={() => {
                  setSelectedEntityId(null);
                  setFocusEntityId(null);
                }}
                onSelectEntity={(id) => {
                  setSelectedRelationship(null);
                  setSelectedEntityId(id);
                }}
                onSelectRelationship={(rel) => {
                  setSelectedEntityId(null);
                  setSelectedRelationship(rel);
                }}
                onExpandNeighbors={handleExpandNeighbors}
                onToggleFocus={(id) =>
                  setFocusEntityId((curr) => (curr === id ? null : id))
                }
                onCollapseBranches={handleCollapseBranches}
                onDeleted={(deletedId) => {
                  if (focusEntityId === deletedId) setFocusEntityId(null);
                  setSelectedEntityId(null);
                }}
              />
            ) : selectedRelationship ? (
              <RelationshipInspectorPanel
                relationship={selectedRelationship}
                supportedRelationshipTypes={
                  stats?.supported_relationship_types ?? []
                }
                onClose={() => setSelectedRelationship(null)}
                onUpdated={(updated) => setSelectedRelationship(updated)}
                onDeleted={() => setSelectedRelationship(null)}
              />
            ) : null}
          </aside>
        )}
      </div>

      {showCreateEntity && (
        <CreateEntityModal
          supportedEntityTypes={
            stats?.supported_entity_types ?? Object.keys(ENTITY_TYPE_STYLES)
          }
          onClose={() => setShowCreateEntity(false)}
        />
      )}

      {showCreateRel && (
        <CreateRelationshipModal
          entities={mergedEntities}
          supportedRelationshipTypes={
            stats?.supported_relationship_types ?? ["RELATED_TO"]
          }
          onClose={() => setShowCreateRel(false)}
        />
      )}

      {showMergeReview && (
        <MergeReviewModal
          candidates={mergeCandidates}
          onClose={() => setShowMergeReview(false)}
        />
      )}
    </div>
  );
}
