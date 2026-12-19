"""Integration tests for FastAPI invoice endpoints using an isolated temp database."""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app


def _setup_isolated_env(monkeypatch, tmp_path):
    db_file = tmp_path / "test.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("PRIVATE_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    init_db()


def test_health_and_empty_list(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    listing = client.get("/api/invoices")
    assert listing.status_code == 200
    assert listing.json() == []


def test_rejects_invalid_file_type(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    resp = client.post(
        "/api/invoices/upload",
        files={"file": ("malware.txt", b"not a pdf", "text/plain")},
    )
    assert resp.status_code == 400


def test_upload_patch_and_audit_flow(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    # Minimal valid PNG signature bytes
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    upload = client.post(
        "/api/invoices/upload",
        files={"file": ("invoice.png", png_bytes, "image/png")},
    )
    assert upload.status_code == 201
    created = upload.json()
    invoice_id = created["id"]
    assert created["status"] == "extraction_failed"
    assert created["review_required"] is True

    # AP officer manually corrects fields and verifies
    patch = client.patch(
        f"/api/invoices/{invoice_id}",
        json={
            "vendor_name": "City Parks Maintenance Pty Ltd",
            "invoice_number": "CPM-9001",
            "subtotal": 100.0,
            "tax_amount": 10.0,
            "total_amount": 110.0,
        },
    )
    assert patch.status_code == 200
    updated = patch.json()
    assert updated["math_verified"] is True
    assert updated["status"] == "verified"
    assert updated["review_required"] is False

    audit = client.get(f"/api/invoices/{invoice_id}/audit")
    assert audit.status_code == 200
    events = audit.json()
    assert len(events) == 2
    assert events[0]["event_type"] == "invoice_updated"
    assert events[1]["event_type"] == "invoice_uploaded"
