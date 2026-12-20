"""Document upload, text extraction, chunking, retry, and user isolation tests."""

import io
from typing import Dict

from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.core.config import get_settings


def _register_and_headers(client: TestClient, email: str) -> Dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF containing `text` without external binaries."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_body = f"BT\n/F1 12 Tf\n72 720 Td\n({escaped}) Tj\nET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        (
            f"4 0 obj\n<< /Length {len(stream_body)} >>\nstream\n".encode("latin-1")
            + stream_body
            + b"endstream\nendobj\n"
        ),
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buffer = io.BytesIO()
    buffer.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buffer.tell())
        buffer.write(obj)
    xref_pos = buffer.tell()
    buffer.write(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    buffer.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buffer.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
    buffer.write(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return buffer.getvalue()


def _build_docx(paragraphs: list[str]) -> bytes:
    doc = DocxDocument()
    for para in paragraphs:
        doc.add_paragraph(para)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_upload_markdown_and_inspect_chunks(client: TestClient) -> None:
    headers = _register_and_headers(client, "mduser@example.com")
    content = (
        "# Neural Networks\n\n"
        "Neural networks are computing systems inspired by biological brains.\n\n"
        "Deep learning stacks multiple representation layers."
    ).encode("utf-8")

    upload = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("neural_notes.md", content, "text/markdown")},
        data={"title": "Neural Notes"},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["id"]

    detail = client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    body = detail.json()
    assert body["title"] == "Neural Notes"
    assert body["file_type"] == "md"
    assert body["processing_status"] == "completed"
    assert len(body["chunks"]) >= 1
    assert all(chunk["has_embedding"] for chunk in body["chunks"])


def test_upload_pdf_and_docx_extract_text(client: TestClient) -> None:
    headers = _register_and_headers(client, "formats@example.com")

    pdf_bytes = _build_minimal_pdf("Computer vision enables automated image understanding.")
    pdf_resp = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("vision.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_resp.status_code == 201
    pdf_detail = client.get(f"/api/v1/documents/{pdf_resp.json()['id']}", headers=headers).json()
    assert pdf_detail["processing_status"] == "completed"
    assert "Computer vision" in pdf_detail["content"]

    docx_bytes = _build_docx(
        [
            "Transformers rely on self-attention mechanisms.",
            "PyTorch is widely used for deep learning research.",
        ]
    )
    docx_resp = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={
            "file": (
                "transformers.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_resp.status_code == 201
    docx_detail = client.get(f"/api/v1/documents/{docx_resp.json()['id']}", headers=headers).json()
    assert docx_detail["processing_status"] == "completed"
    assert "self-attention" in docx_detail["content"]


def test_ingest_pasted_text_and_retry(client: TestClient) -> None:
    headers = _register_and_headers(client, "paste@example.com")
    resp = client.post(
        "/api/v1/documents/text",
        headers=headers,
        json={
            "title": "Reinforcement Learning Summary",
            "content": "Reinforcement learning trains agents via reward signals in an environment.",
        },
    )
    assert resp.status_code == 201
    doc_id = resp.json()["id"]

    retry = client.post(f"/api/v1/documents/{doc_id}/retry", headers=headers)
    assert retry.status_code == 200

    detail = client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["processing_status"] == "completed"
    assert len(detail.json()["chunks"]) == 1


def test_corrupt_pdf_marks_document_failed(client: TestClient) -> None:
    headers = _register_and_headers(client, "fail@example.com")
    resp = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("broken.pdf", b"not-a-real-pdf-stream", "application/pdf")},
    )
    assert resp.status_code == 201
    doc_id = resp.json()["id"]

    detail = client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["processing_status"] == "failed"
    assert detail.json()["error_message"]


def test_reject_unsupported_extension_and_oversized_upload(
    client: TestClient, monkeypatch
) -> None:
    headers = _register_and_headers(client, "limits@example.com")

    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    monkeypatch.setattr(get_settings(), "max_upload_size_mb", 0)
    oversized = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("tiny.txt", b"hello", "text/plain")},
    )
    assert oversized.status_code == 413


def test_document_user_isolation_and_delete(client: TestClient) -> None:
    user_a = _register_and_headers(client, "doc_a@example.com")
    user_b = _register_and_headers(client, "doc_b@example.com")

    created = client.post(
        "/api/v1/documents/text",
        headers=user_a,
        json={"title": "Private Research", "content": "Confidential findings on graphs."},
    )
    assert created.status_code == 201
    doc_id = created.json()["id"]

    # User B cannot see, inspect, retry, or delete User A's document
    assert client.get("/api/v1/documents", headers=user_b).json() == []
    assert client.get(f"/api/v1/documents/{doc_id}", headers=user_b).status_code == 404
    assert client.post(f"/api/v1/documents/{doc_id}/retry", headers=user_b).status_code == 404
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=user_b).status_code == 404

    # User A can delete their own document
    deleted = client.delete(f"/api/v1/documents/{doc_id}", headers=user_a)
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/documents/{doc_id}", headers=user_a).status_code == 404
