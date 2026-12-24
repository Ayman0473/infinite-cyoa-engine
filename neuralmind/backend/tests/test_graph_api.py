"""Knowledge graph ingestion, traversal, manual CRUD, merge review, and isolation tests."""

from typing import Dict

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> Dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_end_to_end_multi_document_graph_generation(client: TestClient) -> None:
    headers = _auth_headers(client, "graph@example.com")

    docs = [
        (
            "Neural Networks Guide",
            "Neural Networks form the foundation of Deep Learning.",
        ),
        (
            "Deep Learning Paper",
            "Deep Learning powers modern Computer Vision pipelines.",
        ),
        (
            "Computer Vision Notes",
            "Computer Vision uses Image Recognition to classify visual scenes.",
        ),
    ]
    doc_ids = []
    for title, content in docs:
        resp = client.post(
            "/api/v1/documents/text",
            headers=headers,
            json={"title": title, "content": content},
        )
        assert resp.status_code == 201
        doc_ids.append(resp.json()["id"])

    graph_resp = client.get("/api/v1/graph", headers=headers)
    assert graph_resp.status_code == 200
    graph_data = graph_resp.json()
    node_names = {n["name"].lower(): n for n in graph_data["nodes"]}

    assert "neural networks" in node_names
    assert "deep learning" in node_names
    assert "computer vision" in node_names
    assert len(graph_data["edges"]) >= 2

    # Inspect Deep Learning entity detail across multiple documents
    dl_id = node_names["deep learning"]["id"]
    detail = client.get(f"/api/v1/graph/entities/{dl_id}", headers=headers)
    assert detail.status_code == 200
    detail_json = detail.json()
    assert len(detail_json["source_documents"]) >= 2

    # Filter graph by specific source document
    filtered = client.get(
        f"/api/v1/graph?document_id={doc_ids[2]}", headers=headers
    )
    assert filtered.status_code == 200
    filtered_names = {n["name"].lower() for n in filtered.json()["nodes"]}
    assert "computer vision" in filtered_names

    # Neighborhood traversal
    neighbors = client.get(
        f"/api/v1/graph/entities/{dl_id}/neighbors?depth=1", headers=headers
    )
    assert neighbors.status_code == 200
    assert any(n["id"] == dl_id for n in neighbors.json()["nodes"])

    # Stats endpoint
    stats = client.get("/api/v1/graph/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["total_nodes"] == graph_data["total_nodes"]

    # Comma-separated multi-category filter
    multi_rel = client.get(
        "/api/v1/graph?relationship_type=USES,CAUSES", headers=headers
    )
    assert multi_rel.status_code == 200
    assert all(
        edge["relationship_type"] in {"USES", "CAUSES"}
        for edge in multi_rel.json()["edges"]
    )


def test_manual_entity_and_relationship_crud(client: TestClient) -> None:
    headers = _auth_headers(client, "manual@example.com")

    e1 = client.post(
        "/api/v1/graph/entities",
        headers=headers,
        json={
            "name": "Knowledge Graph",
            "entity_type": "Concept",
            "description": "Structured semantic network.",
        },
    )
    assert e1.status_code == 201
    e1_id = e1.json()["id"]

    # Duplicate normalized name rejected
    dup = client.post(
        "/api/v1/graph/entities",
        headers=headers,
        json={"name": "knowledge-graph", "entity_type": "Concept"},
    )
    assert dup.status_code == 409

    e2 = client.post(
        "/api/v1/graph/entities",
        headers=headers,
        json={"name": "NetworkX", "entity_type": "Technology"},
    )
    assert e2.status_code == 201
    e2_id = e2.json()["id"]

    # Self-loop rejected
    self_rel = client.post(
        "/api/v1/graph/relationships",
        headers=headers,
        json={
            "source_entity_id": e1_id,
            "target_entity_id": e1_id,
            "relationship_type": "RELATED_TO",
        },
    )
    assert self_rel.status_code == 400

    rel = client.post(
        "/api/v1/graph/relationships",
        headers=headers,
        json={
            "source_entity_id": e1_id,
            "target_entity_id": e2_id,
            "relationship_type": "USES",
            "confidence": 0.95,
            "supporting_text": "Manual analyst link.",
            "extraction_method": "manual",
        },
    )
    assert rel.status_code == 201
    rel_id = rel.json()["id"]
    assert rel.json()["extraction_method"] == "manual"

    patch_rel = client.patch(
        f"/api/v1/graph/relationships/{rel_id}",
        headers=headers,
        json={"confidence": 0.85, "relationship_type": "DEPENDS_ON"},
    )
    assert patch_rel.status_code == 200
    assert patch_rel.json()["relationship_type"] == "DEPENDS_ON"

    patch_ent = client.patch(
        f"/api/v1/graph/entities/{e2_id}",
        headers=headers,
        json={"description": "Python graph analytics library."},
    )
    assert patch_ent.status_code == 200
    assert "Python" in patch_ent.json()["description"]

    assert client.delete(f"/api/v1/graph/relationships/{rel_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/graph/entities/{e2_id}", headers=headers).status_code == 200


def test_merge_candidate_approve_and_reject_and_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "merge_a@example.com")
    user_b = _auth_headers(client, "merge_b@example.com")

    # Create two similar entities via ingestion to trigger ambiguous merge candidate
    client.post(
        "/api/v1/documents/text",
        headers=user_a,
        json={
            "title": "Doc 1",
            "content": "Neural Network models learn patterns. PyTorch trains Neural Network weights.",
        },
    )
    client.post(
        "/api/v1/documents/text",
        headers=user_a,
        json={
            "title": "Doc 2",
            "content": "Neural Networks scale with GPUs.",
        },
    )

    candidates = client.get("/api/v1/graph/merge-candidates", headers=user_a).json()
    assert len(candidates) >= 1
    cand_id = candidates[0]["id"]

    # User B cannot view or act on User A's candidates or graph
    assert client.get("/api/v1/graph/merge-candidates", headers=user_b).json() == []
    assert (
        client.post(f"/api/v1/graph/merge-candidates/{cand_id}/approve", headers=user_b).status_code
        == 404
    )
    assert (
        client.post(f"/api/v1/graph/merge-candidates/{cand_id}/reject", headers=user_b).status_code
        == 404
    )

    approve = client.post(
        f"/api/v1/graph/merge-candidates/{cand_id}/approve", headers=user_a
    )
    assert approve.status_code == 200

    # Approved candidate should no longer appear in pending queue
    remaining = client.get("/api/v1/graph/merge-candidates", headers=user_a).json()
    assert all(c["id"] != cand_id for c in remaining)
