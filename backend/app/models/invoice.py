"""Pydantic models for AI extraction, deterministic verification, and API contracts."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class ExtractedInvoiceData(BaseModel):
    """Structured JSON output expected from the AI extraction service."""

    vendor_name: Optional[str] = None
    vendor_abn_or_tax_id: Optional[str] = None
    vendor_address: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: str = "INR"
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    line_items: List[ExtractedLineItem] = Field(default_factory=list)
    field_confidences: Dict[str, float] = Field(default_factory=dict)
    uncertain_fields: List[str] = Field(default_factory=list)


class ReviewFlag(BaseModel):
    """Human-readable flag explaining why an invoice needs AP officer review."""

    code: str
    severity: ReviewFlagSeverity
    message: str
    field: Optional[str] = None


class VerificationResult(BaseModel):
    """Deterministic mathematical and completeness verification outcome."""

    math_verified: bool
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
    currency: str = "INR"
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
