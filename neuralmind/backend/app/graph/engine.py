"""NetworkX graph construction, neighborhood traversal, and topology helpers."""

from typing import Dict, Iterable, List, Set, Tuple

import networkx as nx

from app.models.knowledge import Entity, Relationship


def build_user_graph(
    entities: Iterable[Entity],
    relationships: Iterable[Relationship],
) -> nx.MultiDiGraph:
    """Build an in-memory NetworkX MultiDiGraph from a user's entities and relationships."""
    graph = nx.MultiDiGraph()
    for entity in entities:
        graph.add_node(
            entity.id,
            name=entity.name,
            entity_type=entity.entity_type,
            normalized_name=entity.normalized_name,
        )
    for rel in relationships:
        if rel.source_entity_id in graph and rel.target_entity_id in graph:
            graph.add_edge(
                rel.source_entity_id,
                rel.target_entity_id,
                key=rel.id,
                relationship_type=rel.relationship_type,
                confidence=rel.confidence,
                extraction_method=rel.extraction_method,
            )
    return graph


def get_neighborhood_node_ids(
    graph: nx.MultiDiGraph,
    center_entity_id: str,
    depth: int = 1,
    limit: int = 50,
) -> Set[str]:
    """Return node IDs within `depth` hops (undirected) of `center_entity_id`."""
    if center_entity_id not in graph:
        return set()
    clamped_depth = max(1, min(depth, 3))
    clamped_limit = max(1, min(limit, 200))

    undirected = graph.to_undirected(as_view=True)
    lengths = nx.single_source_shortest_path_length(
        undirected, center_entity_id, cutoff=clamped_depth
    )
    # Sort by hop distance first, then by degree descending for meaningful truncation
    ordered = sorted(
        lengths.items(),
        key=lambda item: (item[1], -graph.degree(item[0])),
    )
    return {node_id for node_id, _dist in ordered[:clamped_limit]}


def compute_node_degrees(graph: nx.MultiDiGraph) -> Dict[str, int]:
    """Return total degree (in + out) per node ID."""
    return {node_id: int(deg) for node_id, deg in graph.degree()}


def find_shortest_entity_path(
    graph: nx.MultiDiGraph,
    source_entity_id: str,
    target_entity_id: str,
) -> List[Tuple[str, str, str]]:
    """Find shortest undirected path returning list of `(from_id, to_id, edge_id)`."""
    if source_entity_id not in graph or target_entity_id not in graph:
        return []
    undirected = graph.to_undirected(as_view=True)
    try:
        node_path = nx.shortest_path(undirected, source_entity_id, target_entity_id)
    except nx.NetworkXNoPath:
        return []

    steps: List[Tuple[str, str, str]] = []
    for u, v in zip(node_path, node_path[1:]):
        edge_id = ""
        if graph.has_edge(u, v):
            edge_data = graph.get_edge_data(u, v)
            if edge_data:
                edge_id = next(iter(edge_data.keys()))
                steps.append((u, v, edge_id))
                continue
        if graph.has_edge(v, u):
            edge_data = graph.get_edge_data(v, u)
            if edge_data:
                edge_id = next(iter(edge_data.keys()))
                steps.append((v, u, edge_id))
    return steps
