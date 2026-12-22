import type { Entity, Relationship } from "@/types/graph";

export interface NodePosition {
  x: number;
  y: number;
}

/**
 * Compute deterministic force-directed 2D layout positions (Fruchterman-Reingold style)
 * while preserving any existing user-dragged positions for incremental expansion.
 */
export function computeForceLayout(
  entities: Entity[],
  edges: Relationship[],
  existingPositions: Record<string, NodePosition> = {},
  iterations = 90
): Record<string, NodePosition> {
  if (entities.length === 0) return {};

  const count = entities.length;
  const width = Math.max(720, Math.sqrt(count) * 260);
  const height = Math.max(520, Math.sqrt(count) * 220);
  const centerX = width / 2;
  const centerY = height / 2;

  const positions: Record<string, NodePosition> = {};
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));

  entities.forEach((entity, idx) => {
    const existing = existingPositions[entity.id];
    if (existing) {
      positions[entity.id] = { x: existing.x, y: existing.y };
      return;
    }
    const radius = 90 + 55 * Math.sqrt(idx + 1);
    const angle = idx * goldenAngle;
    positions[entity.id] = {
      x: centerX + Math.cos(angle) * radius,
      y: centerY + Math.sin(angle) * radius,
    };
  });

  if (count <= 1) {
    return positions;
  }

  const area = width * height;
  const k = Math.max(150, Math.sqrt(area / count) * 0.95);
  const entityIds = entities.map((e) => e.id);
  const idSet = new Set(entityIds);
  const validEdges = edges.filter(
    (e) =>
      idSet.has(e.source_entity_id) &&
      idSet.has(e.target_entity_id) &&
      e.source_entity_id !== e.target_entity_id
  );

  let temperature = Math.min(width, height) * 0.14;

  for (let iter = 0; iter < iterations; iter += 1) {
    const disp: Record<string, NodePosition> = {};
    for (const id of entityIds) {
      disp[id] = { x: 0, y: 0 };
    }

    // Repulsive forces between all node pairs
    for (let i = 0; i < entityIds.length; i += 1) {
      const idA = entityIds[i];
      const posA = positions[idA];
      for (let j = i + 1; j < entityIds.length; j += 1) {
        const idB = entityIds[j];
        const posB = positions[idB];
        const dx = posA.x - posB.x;
        const dy = posA.y - posB.y;
        const dist = Math.max(12, Math.hypot(dx, dy));
        const force = (k * k) / dist;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        disp[idA].x += fx;
        disp[idA].y += fy;
        disp[idB].x -= fx;
        disp[idB].y -= fy;
      }
    }

    // Attractive forces along relationship edges
    for (const edge of validEdges) {
      const posSrc = positions[edge.source_entity_id];
      const posTgt = positions[edge.target_entity_id];
      const dx = posSrc.x - posTgt.x;
      const dy = posSrc.y - posTgt.y;
      const dist = Math.max(12, Math.hypot(dx, dy));
      const force = (dist * dist) / k;
      const fx = (dx / dist) * force * 0.75;
      const fy = (dy / dist) * force * 0.75;
      disp[edge.source_entity_id].x -= fx;
      disp[edge.source_entity_id].y -= fy;
      disp[edge.target_entity_id].x += fx;
      disp[edge.target_entity_id].y += fy;
    }

    // Gentle gravity toward center to prevent disconnected components from drifting away
    for (const id of entityIds) {
      const pos = positions[id];
      disp[id].x += (centerX - pos.x) * 0.04;
      disp[id].y += (centerY - pos.y) * 0.04;

      // Keep manually placed nodes slightly anchored if already positioned
      const damping = existingPositions[id] ? 0.35 : 1.0;
      const mag = Math.max(1, Math.hypot(disp[id].x, disp[id].y));
      const step = Math.min(mag, temperature) * damping;
      pos.x += (disp[id].x / mag) * step;
      pos.y += (disp[id].y / mag) * step;
    }

    temperature *= 0.96;
  }

  return positions;
}
