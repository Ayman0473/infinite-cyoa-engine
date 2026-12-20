"""Personal notes CRUD, dashboard summary, and user isolation tests."""

from typing import Dict

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str) -> Dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_notes_crud_and_document_link(client: TestClient) -> None:
    headers = _auth_headers(client, "notes@example.com")
    doc_resp = client.post(
        "/api/v1/documents/text",
        headers=headers,
        json={"title": "Graph Theory Paper", "content": "Betweenness centrality measures bridge nodes."},
    )
    doc_id = doc_resp.json()["id"]

    create_resp = client.post(
        "/api/v1/notes",
        headers=headers,
        json={
            "title": "Centrality Takeaways",
            "content": "Bridge nodes connect otherwise separate clusters.",
            "linked_document_id": doc_id,
        },
    )
    assert create_resp.status_code == 201
    note_id = create_resp.json()["id"]
    assert create_resp.json()["linked_document_id"] == doc_id

    patch_resp = client.patch(
        f"/api/v1/notes/{note_id}",
        headers=headers,
        json={"title": "Updated Centrality Notes"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["title"] == "Updated Centrality Notes"

    dashboard = client.get("/api/v1/dashboard", headers=headers)
    assert dashboard.status_code == 200
    dash_json = dashboard.json()
    assert dash_json["total_documents"] == 1
    assert dash_json["completed_documents"] == 1
    assert dash_json["total_notes"] == 1
    assert dash_json["total_chunks"] == 1

    del_resp = client.delete(f"/api/v1/notes/{note_id}", headers=headers)
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/notes/{note_id}", headers=headers).status_code == 404


def test_notes_user_isolation(client: TestClient) -> None:
    user_a = _auth_headers(client, "note_a@example.com")
    user_b = _auth_headers(client, "note_b@example.com")

    doc_a = client.post(
        "/api/v1/documents/text",
        headers=user_a,
        json={"title": "User A Doc", "content": "Private content."},
    ).json()["id"]

    # User B cannot link a note to User A's document
    bad_link = client.post(
        "/api/v1/notes",
        headers=user_b,
        json={"title": "Sneaky Note", "content": "...", "linked_document_id": doc_a},
    )
    assert bad_link.status_code == 404

    note_a = client.post(
        "/api/v1/notes",
        headers=user_a,
        json={"title": "A Note", "content": "Secret"},
    ).json()["id"]

    assert client.get("/api/v1/notes", headers=user_b).json() == []
    assert client.get(f"/api/v1/notes/{note_a}", headers=user_b).status_code == 404
    assert client.patch(f"/api/v1/notes/{note_a}", headers=user_b, json={"title": "Hacked"}).status_code == 404
    assert client.delete(f"/api/v1/notes/{note_a}", headers=user_b).status_code == 404
