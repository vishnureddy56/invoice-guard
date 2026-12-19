"""Unit tests for deterministic mathematical and policy verification."""

from app.models.invoice import (
    DuplicateCheckResult,
    DuplicateStatus,
    ExtractedInvoiceData,
    ExtractedLineItem,
)
from app.services.verification import verify_invoice_data


def test_valid_invoice_passes_verification():
    data = ExtractedInvoiceData(
        vendor_name="Metro Civil Works Pty Ltd",
        invoice_number="INV-1001",
        subtotal=200.00,
        tax_amount=20.00,
        total_amount=220.00,
        line_items=[
            ExtractedLineItem(description="Road Patch", quantity=2, unit_price=100.00, line_total=200.00)
        ],
        field_confidences={"vendor_name": 0.98, "invoice_number": 0.95, "total_amount": 0.99},
    )
    result = verify_invoice_data(data, DuplicateCheckResult(duplicate_status=DuplicateStatus.UNIQUE))
    assert result.math_verified is True
    assert result.calculated_subtotal == 200.00
    assert result.calculated_total == 220.00
    assert result.review_required is False
    assert result.flags == []


def test_total_math_mismatch_flags_review():
    data = ExtractedInvoiceData(
        vendor_name="Metro Civil Works Pty Ltd",
        invoice_number="INV-1002",
        subtotal=200.00,
        tax_amount=20.00,
        total_amount=250.00,  # Wrong total
        line_items=[
            ExtractedLineItem(description="Road Patch", quantity=2, unit_price=100.00, line_total=200.00)
        ],
    )
    result = verify_invoice_data(data)
    assert result.math_verified is False
    assert result.calculated_total == 220.00
    assert result.math_discrepancy == 30.00
    assert result.review_required is True
    assert any(flag.code == "TOTAL_MATH_MISMATCH" for flag in result.flags)


def test_low_confidence_and_uncertain_fields_require_review():
    data = ExtractedInvoiceData(
        vendor_name="Acme Supplies",
        invoice_number="INV-1003",
        subtotal=100.00,
        tax_amount=10.00,
        total_amount=110.00,
        field_confidences={"invoice_number": 0.65},
        uncertain_fields=["due_date"],
    )
    result = verify_invoice_data(data)
    assert result.math_verified is True
    assert result.review_required is True
    codes = {f.code for f in result.flags}
    assert "LOW_CONFIDENCE_FIELD" in codes
    assert "UNCERTAIN_FIELD" in codes
