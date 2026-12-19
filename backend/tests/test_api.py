"""Integration tests for FastAPI invoice endpoints using an isolated temp database."""

import json
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import init_db
from app.main import app
from app.models.invoice import CurrencySource, ExtractedInvoiceData, ExtractedLineItem
from app.services.extraction import extract_invoice_with_gemini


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
    # Extraction failure must NOT imply INR was detected
    assert created["currency"] is None
    assert created["currency_source"] == "unknown"

    patch_resp = client.patch(
        f"/api/invoices/{invoice_id}",
        json={
            "vendor_name": "City Parks Maintenance Pty Ltd",
            "invoice_number": "CPM-9001",
            "subtotal": 100.0,
            "tax_amount": 10.0,
            "total_amount": 110.0,
        },
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["math_verified"] is True
    assert updated["status"] == "verified"
    assert updated["review_required"] is False
    assert updated["currency"] == "INR"
    assert updated["currency_source"] == "default"

    audit = client.get(f"/api/invoices/{invoice_id}/audit")
    assert audit.status_code == 200
    events = audit.json()
    assert len(events) == 2
    assert events[0]["event_type"] == "invoice_updated"
    assert events[1]["event_type"] == "invoice_uploaded"


def test_inr_usd_eur_gbp_preserved_and_invalid_currency_rejected(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    symbols = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}
    for idx, code in enumerate(["INR", "USD", "EUR", "GBP"], start=1):
        extracted = ExtractedInvoiceData(
            vendor_name=f"Vendor {code}",
            invoice_number=f"{code}-10{idx}",
            currency=code.lower(),
            currency_symbol=symbols[code],
            currency_source=CurrencySource.DETECTED,
            subtotal=100.0,
            tax_amount=10.0,
            total_amount=110.0,
            line_items=[
                ExtractedLineItem(
                    description=f"Service {code}",
                    quantity=1,
                    unit_price=100.0,
                    line_total=100.0,
                    currency=code,
                )
            ],
        )
        with patch("app.routers.invoices.extract_invoice_with_gemini", return_value=extracted):
            pdf_bytes = f"%PDF-1.4\n%inv-{code}-{idx}".encode()
            r = client.post(
                "/api/invoices/upload",
                files={"file": (f"{code.lower()}.pdf", pdf_bytes, "application/pdf")},
            )
        assert r.status_code == 201
        inv = r.json()
        assert inv["currency"] == code
        assert inv["currency_symbol"] == symbols[code]
        assert inv["currency_source"] == "detected"
        assert inv["total_amount"] == 110.0
        assert inv["math_verified"] is True
        assert inv["status"] == "verified"

        # Invalid ISO-4217 codes must be rejected with HTTP 422
        for bad_code in ("RS.", "123", "", "ZZZ"):
            bad = client.patch(f"/api/invoices/{inv['id']}", json={"currency": bad_code})
            assert bad.status_code == 422, f"Expected 422 for {bad_code!r}, got {bad.status_code}"

    # Clearing currency to null defaults to INR with currency_source == "default"
    usd_id = [i["id"] for i in client.get("/api/invoices").json() if i["currency"] == "USD"][0]
    r_null = client.patch(f"/api/invoices/{usd_id}", json={"currency": None})
    assert r_null.status_code == 200
    assert r_null.json()["currency"] == "INR"
    assert r_null.json()["currency_source"] == "default"
    assert r_null.json()["total_amount"] == 110.0


def test_mixed_currency_invoice_blocked_from_verification(monkeypatch, tmp_path):
    _setup_isolated_env(monkeypatch, tmp_path)
    client = TestClient(app)

    mixed = ExtractedInvoiceData(
        vendor_name="CrossBorder Services Ltd",
        invoice_number="MIX-500",
        currency="INR",
        currency_symbol="₹",
        currency_source=CurrencySource.DETECTED,
        subtotal=5100.0,
        tax_amount=0.0,
        total_amount=5100.0,
        line_items=[
            ExtractedLineItem(description="License", quantity=1, unit_price=100.0, line_total=100.0, currency="USD"),
            ExtractedLineItem(description="Setup", quantity=1, unit_price=5000.0, line_total=5000.0, currency="INR"),
        ],
    )
    with patch("app.routers.invoices.extract_invoice_with_gemini", return_value=mixed):
        pdf_bytes = b"%PDF-1.4\n%mixed-currency"
        resp = client.post(
            "/api/invoices/upload",
            files={"file": ("mixed.pdf", pdf_bytes, "application/pdf")},
        )
    assert resp.status_code == 201
    inv = resp.json()
    assert inv["status"] == "needs_review"
    assert inv["math_verified"] is False
    assert inv["review_required"] is True
    assert inv["calculated_subtotal"] is None
    assert inv["calculated_total"] is None
    assert any(f["code"] == "MIXED_CURRENCY_DETECTED" and f["severity"] == "critical" for f in inv["review_flags"])

    # Attempting to force status="verified" on mixed-currency invoice MUST fail with 400
    r_force = client.patch(f"/api/invoices/{inv['id']}", json={"status": "verified"})
    assert r_force.status_code == 400

    # Correcting line-item currencies to INR resolves the mismatch and allows verification
    r_fix = client.patch(
        f"/api/invoices/{inv['id']}",
        json={
            "line_items": [
                {"description": "License", "quantity": 1, "unit_price": 100.0, "line_total": 100.0, "currency": "INR"},
                {"description": "Setup", "quantity": 1, "unit_price": 5000.0, "line_total": 5000.0, "currency": "INR"},
            ]
        },
    )
    assert r_fix.status_code == 200
    fixed = r_fix.json()
    assert fixed["math_verified"] is True
    assert fixed["status"] == "verified"


def test_gemini_extraction_currency_source_and_503_retry(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    get_settings.cache_clear()

    dummy_file = tmp_path / "inv.pdf"
    dummy_file.write_bytes(b"%PDF-1.4\n%dummy")

    # 1. Missing currency defaults to INR with currency_source == DEFAULT
    mock_resp_missing = MagicMock()
    mock_resp_missing.text = json.dumps(
        {"vendor_name": "Local Vendor", "currency": None, "currency_explicit": False, "total_amount": 100000.0}
    )
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp_missing

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        res_default = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_default.currency == "INR"
    assert res_default.currency_source == CurrencySource.DEFAULT

    # 2. Explicit EUR preserved with currency_source == DETECTED
    mock_resp_eur = MagicMock()
    mock_resp_eur.text = json.dumps(
        {
            "vendor_name": "Euro Vendor",
            "currency": "eur",
            "currency_symbol": "€",
            "currency_explicit": True,
            "total_amount": 500.0,
        }
    )
    mock_client.models.generate_content.return_value = mock_resp_eur

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        res_eur = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_eur.currency == "EUR"
    assert res_eur.currency_source == CurrencySource.DETECTED

    # 3. Bare "$" with < 0.90 confidence flagged as ambiguous
    mock_resp_dollar = MagicMock()
    mock_resp_dollar.text = json.dumps(
        {
            "vendor_name": "Dollar Vendor",
            "currency": "USD",
            "currency_symbol": "$",
            "currency_explicit": True,
            "currency_ambiguous": False,
            "field_confidences": [{"field_name": "currency", "confidence": 0.75}],
        }
    )
    mock_client.models.generate_content.return_value = mock_resp_dollar

    with patch("app.services.extraction.genai.Client", return_value=mock_client):
        res_dollar = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_dollar.currency_ambiguous is True
    assert "currency" in res_dollar.uncertain_fields

    # 4. Transient 503 UNAVAILABLE retries and succeeds on second attempt
    mock_client.models.generate_content.side_effect = [
        Exception("503 UNAVAILABLE: temporary spike"),
        mock_resp_eur,
    ]
    with (
        patch("app.services.extraction.genai.Client", return_value=mock_client),
        patch("app.services.extraction.time.sleep") as mock_sleep,
    ):
        res_retry = extract_invoice_with_gemini(dummy_file, "application/pdf")
    assert res_retry.currency == "EUR"
    assert mock_sleep.call_count == 1
