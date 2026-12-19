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


def test_default_currency_is_inr_and_explicit_currency_preserved(monkeypatch, tmp_path):
    from unittest.mock import patch

    from app.models.invoice import ExtractedInvoiceData, ExtractedLineItem

    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    # 1. Default currency when extraction fails (no Gemini key) is INR
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    r_default = client.post(
        "/api/invoices/upload",
        files={"file": ("default_currency.png", png_bytes, "image/png")},
    )
    assert r_default.status_code == 201
    assert r_default.json()["currency"] == "INR"

    # 2. Explicit USD invoice preserves USD without conversion
    usd_data = ExtractedInvoiceData(
        vendor_name="Global SaaS Inc",
        invoice_number="USD-001",
        currency="usd",
        subtotal=100.0,
        tax_amount=10.0,
        total_amount=110.0,
        line_items=[ExtractedLineItem(description="Seat License", quantity=1, unit_price=100.0, line_total=100.0)],
    )
    with patch("app.routers.invoices.extract_invoice_with_gemini", return_value=usd_data):
        pdf_bytes = b"%PDF-1.4\n%usd-invoice"
        r_usd = client.post(
            "/api/invoices/upload",
            files={"file": ("usd_invoice.pdf", pdf_bytes, "application/pdf")},
        )
    assert r_usd.status_code == 201
    created_usd = r_usd.json()
    assert created_usd["currency"] == "USD"
    assert created_usd["total_amount"] == 110.0
    assert created_usd["calculated_total"] == 110.0
    assert created_usd["math_verified"] is True

    # 3. Clearing currency via PATCH falls back to INR without converting amounts
    r_patch = client.patch(
        f"/api/invoices/{created_usd['id']}",
        json={"currency": None},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["currency"] == "INR"
    assert r_patch.json()["total_amount"] == 110.0


def test_gemini_extraction_defaults_blank_currency_to_inr(monkeypatch, tmp_path):
    import json
    from unittest.mock import MagicMock, patch

    from app.services.extraction import extract_invoice_with_gemini

    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    get_settings.cache_clear()

    dummy_file = tmp_path / "inv.pdf"
    dummy_file.write_bytes(b"%PDF-1.4\n%dummy")

    # Missing/empty currency defaults to INR
    mock_resp_empty = MagicMock()
    mock_resp_empty.text = json.dumps({"vendor_name": "Local Vendor", "currency": "", "total_amount": 100000.0})
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp_empty

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        res_default = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_default.currency == "INR"

    # Explicit EUR preserved uppercase
    mock_resp_eur = MagicMock()
    mock_resp_eur.text = json.dumps({"vendor_name": "Euro Vendor", "currency": "eur", "total_amount": 500.0})
    mock_client.models.generate_content.return_value = mock_resp_eur

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        res_eur = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_eur.currency == "EUR"
    assert res_eur.total_amount == 500.0
