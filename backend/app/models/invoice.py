"""Pydantic models for AI extraction, deterministic verification, and API contracts."""

import re
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

# Active ISO-4217 currency codes commonly encountered in municipal/vendor invoicing.
VALID_ISO_4217_CODES = frozenset(
    {
        "AED", "ARS", "AUD", "BDT", "BHD", "BRL", "CAD", "CHF", "CLP", "CNY",
        "COP", "CZK", "DKK", "EGP", "EUR", "GBP", "HKD", "HUF", "IDR", "ILS",
        "INR", "JPY", "KES", "KRW", "KWD", "LKR", "MXN", "MYR", "NGN", "NOK",
        "NPR", "NZD", "OMR", "PEN", "PHP", "PKR", "PLN", "QAR", "RON", "RUB",
        "SAR", "SEK", "SGD", "THB", "TRY", "TWD", "TZS", "UAH", "UGX", "USD",
        "VND", "ZAR",
    }
)


def validate_iso_4217_currency(value: Optional[str]) -> Optional[str]:
    """Validate and uppercase an ISO-4217 3-letter currency code."""
    if value is None:
        return None
    code = value.strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", code) or code not in VALID_ISO_4217_CODES:
        raise ValueError(
            f"Invalid currency code '{value}'. Must be a valid 3-letter ISO-4217 code "
            "(for example INR, USD, EUR, GBP)."
        )
    return code


class InvoiceStatus(str, Enum):
    UPLOADED = "uploaded"
    EXTRACTED = "extracted"
    NEEDS_REVIEW = "needs_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    EXTRACTION_FAILED = "extraction_failed"


class DuplicateStatus(str, Enum):
    NOT_CHECKED = "not_checked"
    UNIQUE = "unique"
    POTENTIAL_DUPLICATE = "potential_duplicate"
    EXACT_FILE_DUPLICATE = "exact_file_duplicate"


class CurrencySource(str, Enum):
    DETECTED = "detected"
    DEFAULT = "default"
    MANUAL = "manual"
    UNKNOWN = "unknown"


class ReviewFlagSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ExtractedField(BaseModel):
    """Represents a single extracted field with explicit uncertainty metadata."""

    value: Optional[Any] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    uncertain: bool = False
    source_note: Optional[str] = None


class ExtractedLineItem(BaseModel):
    """Structured line item extracted from an invoice."""

    description: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    tax_rate: Optional[float] = None
    line_total: Optional[float] = None
    currency: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_line_currency(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, str) and value.strip() == "":
            return None
        return validate_iso_4217_currency(value)


class ExtractedInvoiceData(BaseModel):
    """Structured JSON output expected from the AI extraction service."""

    vendor_name: Optional[str] = None
    vendor_abn_or_tax_id: Optional[str] = None
    vendor_address: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: Optional[str] = "INR"
    currency_symbol: Optional[str] = None
    currency_source: CurrencySource = CurrencySource.DEFAULT
    currency_ambiguous: bool = False
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    line_items: List[ExtractedLineItem] = Field(default_factory=list)
    field_confidences: Dict[str, float] = Field(default_factory=dict)
    uncertain_fields: List[str] = Field(default_factory=list)

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_currency(cls, value: Optional[str]) -> Optional[str]:
        return validate_iso_4217_currency(value)


class ReviewFlag(BaseModel):
    """Human-readable flag explaining why an invoice needs AP officer review."""

    code: str
    severity: ReviewFlagSeverity
    message: str
    field: Optional[str] = None


class VerificationResult(BaseModel):
    """Deterministic mathematical and completeness verification outcome."""

    math_verified: bool
    has_mixed_currency: bool = False
    calculated_subtotal: Optional[float] = None
    calculated_total: Optional[float] = None
    math_discrepancy: Optional[float] = None
    flags: List[ReviewFlag] = Field(default_factory=list)
    review_required: bool = True


class DuplicateCheckResult(BaseModel):
    """Outcome of normalized vendor + invoice number & file hash duplicate checks."""

    duplicate_status: DuplicateStatus = DuplicateStatus.NOT_CHECKED
    duplicate_of_invoice_id: Optional[str] = None
    reason: Optional[str] = None


class InvoiceSummary(BaseModel):
    """Summary representation for the accounts payable queue and history table."""

    id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    status: InvoiceStatus
    review_required: bool
    review_flags: List[ReviewFlag] = Field(default_factory=list)
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: Optional[str] = None
    currency_symbol: Optional[str] = None
    currency_source: CurrencySource = CurrencySource.UNKNOWN
    total_amount: Optional[float] = None
    math_verified: bool = False
    duplicate_status: DuplicateStatus = DuplicateStatus.NOT_CHECKED
    created_at: str
    updated_at: str


class InvoiceDetail(InvoiceSummary):
    """Full invoice detail including line items, verification math, and confidence scores."""

    vendor_abn_or_tax_id: Optional[str] = None
    vendor_address: Optional[str] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    calculated_subtotal: Optional[float] = None
    calculated_total: Optional[float] = None
    math_discrepancy: Optional[float] = None
    duplicate_of_invoice_id: Optional[str] = None
    line_items: List[ExtractedLineItem] = Field(default_factory=list)
    confidence_scores: Dict[str, float] = Field(default_factory=dict)
    extraction_error: Optional[str] = None


class InvoiceUpdateRequest(BaseModel):
    """Editable fields that an AP officer can correct during human review."""

    vendor_name: Optional[str] = None
    vendor_abn_or_tax_id: Optional[str] = None
    vendor_address: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: Optional[str] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    line_items: Optional[List[ExtractedLineItem]] = None
    status: Optional[InvoiceStatus] = None

    @field_validator("currency", mode="before")
    @classmethod
    def _validate_patch_currency(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_iso_4217_currency(value)


class AuditEvent(BaseModel):
    """Audit trail entry for an invoice's upload, extraction, or AP officer review."""

    id: int
    invoice_id: str
    event_type: str
    actor: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: str


class HealthResponse(BaseModel):
    """Health check response for frontend connectivity and diagnostics."""

    status: str
    app_name: str
    version: str
    gemini_configured: bool
    gemini_model: str
