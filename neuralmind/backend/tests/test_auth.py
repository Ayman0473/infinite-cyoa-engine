"""Authentication, JWT lifecycle, and user isolation tests."""

from fastapi.testclient import TestClient


def test_register_and_fetch_profile(client: TestClient) -> None:
    register_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Researcher@Example.com",
            "password": "StrongPassword123!",
            "full_name": "Ada Lovelace",
        },
    )
    assert register_resp.status_code == 201
    data = register_resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "researcher@example.com"
    assert data["user"]["full_name"] == "Ada Lovelace"
    assert "hashed_password" not in data["user"]

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == data["user"]["id"]


def test_duplicate_email_registration_fails(client: TestClient) -> None:
    payload = {"email": "dup@example.com", "password": "Password123!"}
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


def test_login_and_refresh_token(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "alan@example.com", "password": "EnigmaPassword99"},
    )

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alan@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alan@example.com", "password": "EnigmaPassword99"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()

    # Access token cannot be used on refresh endpoint
    wrong_type = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["access_token"]},
    )
    assert wrong_type.status_code == 401

    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    assert refresh_resp.json()["user"]["email"] == "alan@example.com"


def test_protected_endpoint_requires_valid_access_token(client: TestClient) -> None:
    unauthenticated = client.get("/api/v1/auth/me")
    assert unauthenticated.status_code == 401

    invalid_token = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert invalid_token.status_code == 401


def test_update_profile_only_affects_authenticated_user(client: TestClient) -> None:
    u1 = client.post(
        "/api/v1/auth/register",
        json={"email": "user1@example.com", "password": "Password123!", "full_name": "User One"},
    ).json()
    u2 = client.post(
        "/api/v1/auth/register",
        json={"email": "user2@example.com", "password": "Password123!", "full_name": "User Two"},
    ).json()

    patch_resp = client.patch(
        "/api/v1/auth/me",
        json={"full_name": "Updated One"},
        headers={"Authorization": f"Bearer {u1['access_token']}"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["full_name"] == "Updated One"

    u2_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {u2['access_token']}"},
    )
    assert u2_me.status_code == 200
    assert u2_me.json()["full_name"] == "User Two"
