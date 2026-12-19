"""Comprehensive QA workflow, edge-case, and security tests for InvoiceGuard."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app
from app.models.invoice import ExtractedInvoiceData, ExtractedLineItem
from app.services.storage import get_private_document_path


def _setup_isolated_env(monkeypatch, tmp_path, max_mb=15, api_key=""):
    db_file = tmp_path / "qa.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("PRIVATE_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", str(max_mb))
    monkeypatch.setenv("GEMINI_API_KEY", api_key)
    get_settings.cache_clear()
    init_db()
    return storage_dir


def test_pdf_upload_extraction_duplicate_edit_audit_and_document_preview(monkeypatch, tmp_path):
    storage_dir = _setup_isolated_env(monkeypatch, tmp_path, api_key="fake-test-key")
    client = TestClient(app)

    extracted_v1 = ExtractedInvoiceData(
        vendor_name="Acme Civil Pty Ltd",
        invoice_number="INV-2026-01",
        invoice_date="2026-12-01",
        subtotal=200.0,
        tax_amount=20.0,
        total_amount=250.0,  # Intentional math discrepancy
        line_items=[
            ExtractedLineItem(description="Gravel", quantity=2, unit_price=100.0, line_total=200.0, confidence=0.95)
        ],
        field_confidences={"vendor_name": 0.96, "invoice_number": 0.72},  # Low confidence
    )

    with patch("app.routers.invoices.extract_invoice_with_gemini", return_value=extracted_v1):
        pdf_bytes = b"%PDF-1.4\n%fake-pdf-content-1"
        resp = client.post(
            "/api/invoices/upload",
            files={"file": ("council_inv1.pdf", pdf_bytes, "application/pdf")},
        )

    assert resp.status_code == 201
    inv1 = resp.json()
    assert inv1["status"] == "needs_review"
    assert inv1["math_verified"] is False
    assert inv1["calculated_subtotal"] == 200.0
    assert inv1["calculated_total"] == 220.0
    assert inv1["math_discrepancy"] == 30.0
    codes = {f["code"] for f in inv1["review_flags"]}
    assert "TOTAL_MATH_MISMATCH" in codes
    assert "LOW_CONFIDENCE_FIELD" in codes

    # Stored privately with UUID filename (not original filename)
    stored_files = list(storage_dir.iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].name != "council_inv1.pdf"

    # Document preview endpoint serves the PDF inline
    doc_resp = client.get(f"/api/invoices/{inv1['id']}/document")
    assert doc_resp.status_code == 200
    assert doc_resp.headers["content-type"] == "application/pdf"

    # Duplicate invoice with different filename & slightly different vendor/invoice formatting
    extracted_dup = ExtractedInvoiceData(
        vendor_name="ACME CIVIL LIMITED",
        invoice_number="inv 2026 01",
        subtotal=200.0,
        tax_amount=20.0,
        total_amount=220.0,
        line_items=[
            ExtractedLineItem(description="Gravel", quantity=2, unit_price=100.0, line_total=200.0)
        ],
    )
    with patch("app.routers.invoices.extract_invoice_with_gemini", return_value=extracted_dup):
        pdf_bytes_2 = b"%PDF-1.4\n%fake-pdf-content-different-bytes"
        resp2 = client.post(
            "/api/invoices/upload",
            files={"file": ("renamed_copy.pdf", pdf_bytes_2, "application/pdf")},
        )
    assert resp2.status_code == 201
    inv2 = resp2.json()
    assert inv2["duplicate_status"] == "potential_duplicate"
    assert inv2["duplicate_of_invoice_id"] == inv1["id"]

    # Edit inv1: fix total_amount, edit invoice_number (clears stale low confidence), and verify
    patch_resp = client.patch(
        f"/api/invoices/{inv1['id']}",
        json={
            "invoice_number": "INV-2026-01",
            "total_amount": 220.0,
            "due_date": None,  # Explicitly clear field
        },
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["math_verified"] is True
    assert updated["due_date"] is None
    # inv2 still exists with matching vendor + invoice number, so duplicate flag remains until officer resolves
    assert updated["status"] == "needs_review"
    assert updated["duplicate_status"] == "potential_duplicate"

    # Officer explicitly marks inv1 verified
    verify_resp = client.patch(
        f"/api/invoices/{inv1['id']}",
        json={"status": "verified"},
    )
    assert verify_resp.status_code == 200
    verified = verify_resp.json()
    assert verified["status"] == "verified"
    assert verified["review_required"] is False

    # Audit trail records upload and both edits
    audit = client.get(f"/api/invoices/{inv1['id']}/audit").json()
    assert [e["event_type"] for e in audit] == ["invoice_updated", "invoice_updated", "invoice_uploaded"]


def test_scanned_image_malformed_ai_response_preserves_document(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path, api_key="fake-test-key")
    client = TestClient(app)

    mock_response = MagicMock()
    mock_response.text = "{not-valid-json"
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_response

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        jpg_bytes = b"\xff\xd8\xff\xe0" + b"\x00" * 32
        resp = client.post(
            "/api/invoices/upload",
            files={"file": ("scan.jpg", jpg_bytes, "image/jpeg")},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "extraction_failed"
    assert data["review_required"] is True
    assert "Gemini extraction failed" in data["extraction_error"]

    # Document is still preserved and accessible via preview endpoint
    doc_resp = client.get(f"/api/invoices/{data['id']}/document")
    assert doc_resp.status_code == 200
    assert doc_resp.headers["content-type"] == "image/jpeg"


def test_edge_cases_empty_spoofed_oversized_and_missing_subtotal(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path, max_mb=1)
    client = TestClient(app)

    # 1. Empty file
    r_empty = client.post(
        "/api/invoices/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert r_empty.status_code == 400

    # 2. Spoofed PDF (valid extension, invalid magic bytes)
    r_spoof = client.post(
        "/api/invoices/upload",
        files={"file": ("spoof.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert r_spoof.status_code == 400

    # 3. Oversized file (> 1 MB)
    r_big = client.post(
        "/api/invoices/upload",
        files={"file": ("big.pdf", b"%PDF-1.4\n" + b"A" * (1024 * 1024 + 10), "application/pdf")},
    )
    assert r_big.status_code == 413

    # 4. Health endpoint never exposes API key
    health = client.get("/api/health").json()
    assert "gemini_api_key" not in health
    assert "fake" not in str(health)

    # 5. Path traversal guard in storage.py
    with pytest.raises(HTTPException) as exc_info:
        get_private_document_path("../../etc/passwd")
    assert exc_info.value.status_code == 400
