from fastapi.testclient import TestClient

from src.api.main import app
from src.ingestion import service


client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "message": "IDP API is running"
    }


def test_upload_valid_document(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "INGESTION_DIR", tmp_path / "ingested")

    response = client.post(
        "/documents/upload",
        files={"file": ("invoice.txt", b"Invoice Number: INV-001", "text/plain")}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["filename"] == "invoice.txt"
    assert data["document_id"]


def test_upload_duplicate_document(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "INGESTION_DIR", tmp_path / "ingested")

    file_content = b"Invoice Number: INV-002"

    first_response = client.post(
        "/documents/upload",
        files={"file": ("invoice.txt", file_content, "text/plain")}
    )

    second_response = client.post(
        "/documents/upload",
        files={"file": ("another_invoice.txt", file_content, "text/plain")}
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["status"] == "success"
    assert second_data["status"] == "duplicate"
    assert first_data["document_id"] == second_data["document_id"]


def test_upload_unsupported_file_format():
    response = client.post(
        "/documents/upload",
        files={"file": ("document.exe", b"some content", "application/octet-stream")}
    )

    assert response.status_code == 400
    assert "Unsupported format" in response.json()["detail"]


def test_upload_invalid_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "INGESTION_DIR", tmp_path / "ingested")

    response = client.post(
        "/documents/upload",
        files={"file": ("document.pdf", b"This is not a PDF", "application/pdf")}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid file signature"


def test_upload_empty_file():
    response = client.post(
        "/documents/upload",
        files={"file": ("empty.txt", b"", "text/plain")}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Empty file"


def test_upload_oversized_file():
    oversized_content = b"A" * (25 * 1024 * 1024 + 1)

    response = client.post(
        "/documents/upload",
        files={"file": ("large.txt", oversized_content, "text/plain")}
    )

    assert response.status_code == 413
    assert "25 MB" in response.json()["detail"]
