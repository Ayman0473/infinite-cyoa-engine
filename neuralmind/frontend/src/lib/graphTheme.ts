export interface EntityStyle {
  dot: string;
  border: string;
  bg: string;
  badgeText: string;
}

export const ENTITY_TYPE_STYLES: Record<string, EntityStyle> = {
  Concept: {
    dot: "#6366F1",
    border: "border-indigo-500/50",
    bg: "bg-indigo-500/10",
    badgeText: "text-indigo-300",
  },
  Technology: {
    dot: "#22D3EE",
    border: "border-cyan-400/50",
    bg: "bg-cyan-500/10",
    badgeText: "text-cyan-300",
  },
  Person: {
    dot: "#10B981",
    border: "border-emerald-400/50",
    bg: "bg-emerald-500/10",
    badgeText: "text-emerald-300",
  },
  Organization: {
    dot: "#F59E0B",
    border: "border-amber-400/50",
    bg: "bg-amber-500/10",
    badgeText: "text-amber-300",
  },
  Location: {
    dot: "#EC4899",
    border: "border-pink-400/50",
    bg: "bg-pink-500/10",
    badgeText: "text-pink-300",
  },
  Event: {
    dot: "#F43F5E",
    border: "border-rose-400/50",
    bg: "bg-rose-500/10",
    badgeText: "text-rose-300",
  },
  ResearchTopic: {
    dot: "#A855F7",
    border: "border-purple-400/50",
    bg: "bg-purple-500/10",
    badgeText: "text-purple-300",
  },
  ScientificTerm: {
    dot: "#3B82F6",
    border: "border-blue-400/50",
    bg: "bg-blue-500/10",
    badgeText: "text-blue-300",
  },
};

export function getEntityStyle(entityType: string): EntityStyle {
  return ENTITY_TYPE_STYLES[entityType] ?? ENTITY_TYPE_STYLES.Concept;
}
