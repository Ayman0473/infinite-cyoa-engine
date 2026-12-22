import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { getEntityStyle } from "@/lib/graphTheme";
import { cn } from "@/lib/utils";

export interface EntityNodeData extends Record<string, unknown> {
  label: string;
  entityType: string;
  degree: number;
  documentCount: number;
  isHighlighted: boolean;
  isDimmed: boolean;
  isFocusedCenter: boolean;
}

export type EntityFlowNode = Node<EntityNodeData, "entity">;

export function EntityNode({ data, selected }: NodeProps<EntityFlowNode>) {
  const style = getEntityStyle(data.entityType);

  return (
    <div
      className={cn(
        "min-w-[148px] max-w-[220px] rounded-xl border bg-surface/95 px-3.5 py-2.5 shadow-lg backdrop-blur-md transition-all duration-150",
        style.border,
        selected && "ring-2 ring-accent ring-offset-2 ring-offset-background",
        data.isFocusedCenter && "ring-2 ring-accent-cyan ring-offset-2 ring-offset-background",
        data.isHighlighted && !selected && "ring-2 ring-amber-400/80",
        data.isDimmed && "opacity-25"
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2 !w-2 !border-border-strong !bg-surface-elevated"
      />

      <div className="flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-wider text-muted">
          <span
            className="h-2 w-2 shrink-0 rounded-full"
            style={{ backgroundColor: style.dot }}
          />
          {data.entityType}
        </span>
        <span className="font-mono text-[10px] text-muted">
          {data.degree} deg
        </span>
      </div>

      <p className="mt-1 truncate text-xs font-semibold text-foreground" title={data.label}>
        {data.label}
      </p>

      {data.documentCount > 0 && (
        <p className="mt-1 text-[10px] text-muted/80">
          {data.documentCount} {data.documentCount === 1 ? "source" : "sources"}
        </p>
      )}

      <Handle
        type="source"
        position={Position.Right}
        className="!h-2 !w-2 !border-border-strong !bg-surface-elevated"
      />
    </div>
  );
}
