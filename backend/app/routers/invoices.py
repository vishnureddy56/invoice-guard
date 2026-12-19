"""Invoice upload, listing, preview, and verification endpoints."""

import json
import sqlite3
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.database import get_db_connection
from app.models.invoice import (
    AuditEvent,
    CurrencySource,
    DuplicateStatus,
    ExtractedInvoiceData,
    ExtractedLineItem,
    InvoiceDetail,
    InvoiceStatus,
    InvoiceSummary,
    InvoiceUpdateRequest,
    ReviewFlag,
)
from app.services.duplicate import (
    check_for_duplicates,
    normalize_invoice_number,
    normalize_vendor_name,
)
from app.services.extraction import ExtractionServiceError, extract_invoice_with_gemini
from app.services.storage import get_private_document_path, validate_and_store_upload
from app.services.verification import verify_invoice_data

router = APIRouter(prefix="/api/invoices", tags=["invoices"])


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _replace_line_items(
    conn: sqlite3.Connection, invoice_id: str, line_items: List[ExtractedLineItem]
) -> None:
    """Replace all stored line items for an invoice."""
    conn.execute("DELETE FROM invoice_line_items WHERE invoice_id = ?", (invoice_id,))
    for idx, item in enumerate(line_items):
        calc_line = (
            round(item.quantity * item.unit_price, 2)
            if item.quantity is not None and item.unit_price is not None
            else None
        )
        conn.execute(
            """
            INSERT INTO invoice_line_items (
                invoice_id, line_order, description, quantity, unit_price,
                tax_rate, line_total, calculated_line_total, currency, confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                idx,
                item.description,
                item.quantity,
                item.unit_price,
                item.tax_rate,
                item.line_total,
                calc_line,
                item.currency.upper() if item.currency else None,
                item.confidence,
            ),
        )


def _row_to_summary(row: sqlite3.Row) -> InvoiceSummary:
    flags = [ReviewFlag.model_validate(item) for item in json.loads(row["review_flags_json"] or "[]")]
    raw_source = row["currency_source"] if "currency_source" in row.keys() else "unknown"
    try:
        currency_source = CurrencySource(raw_source or "unknown")
    except ValueError:
        currency_source = CurrencySource.UNKNOWN

    return InvoiceSummary(
        id=row["id"],
        original_filename=row["original_filename"],
        mime_type=row["mime_type"],
        file_size_bytes=row["file_size_bytes"],
        status=InvoiceStatus(row["status"]),
        review_required=bool(row["review_required"]),
        review_flags=flags,
        vendor_name=row["vendor_name"],
        invoice_number=row["invoice_number"],
        invoice_date=row["invoice_date"],
        due_date=row["due_date"],
        currency=row["currency"],
        currency_symbol=row["currency_symbol"] if "currency_symbol" in row.keys() else None,
        currency_source=currency_source,
        total_amount=row["total_amount"],
        math_verified=bool(row["math_verified"]),
        duplicate_status=DuplicateStatus(row["duplicate_status"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _fetch_invoice_detail(conn: sqlite3.Connection, invoice_id: str) -> InvoiceDetail:
    row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    line_rows = conn.execute(
        "SELECT * FROM invoice_line_items WHERE invoice_id = ? ORDER BY line_order ASC",
        (invoice_id,),
    ).fetchall()
    line_items = [
        ExtractedLineItem(
            description=lr["description"],
            quantity=lr["quantity"],
            unit_price=lr["unit_price"],
            tax_rate=lr["tax_rate"],
            line_total=lr["line_total"],
            currency=lr["currency"] if "currency" in lr.keys() else None,
            confidence=lr["confidence"] if lr["confidence"] is not None else 0.0,
        )
        for lr in line_rows
    ]

    summary = _row_to_summary(row)
    confidence_scores = json.loads(row["confidence_scores_json"] or "{}")

    return InvoiceDetail(
        **summary.model_dump(),
        vendor_abn_or_tax_id=row["vendor_abn_or_tax_id"],
        vendor_address=row["vendor_address"],
        subtotal=row["subtotal"],
        tax_amount=row["tax_amount"],
        calculated_subtotal=row["calculated_subtotal"],
        calculated_total=row["calculated_total"],
        math_discrepancy=row["math_discrepancy"],
        duplicate_of_invoice_id=row["duplicate_of_invoice_id"],
        line_items=line_items,
        confidence_scores=confidence_scores,
        extraction_error=row["extraction_error"],
    )


@router.get("", response_model=List[InvoiceSummary])
def list_invoices() -> List[InvoiceSummary]:
    """List all invoices ordered by newest first."""
    with get_db_connection() as conn:
        rows = conn.execute("SELECT * FROM invoices ORDER BY created_at DESC").fetchall()
        return [_row_to_summary(row) for row in rows]


@router.post("/upload", response_model=InvoiceDetail, status_code=status.HTTP_201_CREATED)
async def upload_invoice(file: UploadFile = File(...)) -> InvoiceDetail:
    """
    Validate and store an invoice document privately, then attempt AI extraction
    followed by deterministic verification and duplicate checking.
    """
    invoice_id, stored_filename, mime_type, size_bytes, sha256_hex = (
        await validate_and_store_upload(file)
    )
    now = _utc_now_iso()
    stored_path = get_private_document_path(stored_filename)

    extracted = ExtractedInvoiceData(
        currency=None,
        currency_symbol=None,
        currency_source=CurrencySource.UNKNOWN,
    )
    extraction_error: str | None = None
    invoice_status = InvoiceStatus.UPLOADED

    try:
        extracted = extract_invoice_with_gemini(stored_path, mime_type)
        invoice_status = InvoiceStatus.EXTRACTED
    except ExtractionServiceError as exc:
        extraction_error = str(exc)
        invoice_status = InvoiceStatus.EXTRACTION_FAILED

    with get_db_connection() as conn:
        dup_result = check_for_duplicates(
            conn=conn,
            current_invoice_id=invoice_id,
            file_sha256=sha256_hex,
            vendor_name=extracted.vendor_name,
            invoice_number=extracted.invoice_number,
        )
        verification = verify_invoice_data(extracted, duplicate_result=dup_result)

        if extraction_error is None:
            invoice_status = (
                InvoiceStatus.NEEDS_REVIEW
                if verification.review_required
                else InvoiceStatus.VERIFIED
            )

        conn.execute(
            """
            INSERT INTO invoices (
                id, original_filename, stored_filename, mime_type, file_size_bytes, file_sha256,
                status, review_required, review_flags_json,
                vendor_name, vendor_name_normalized, vendor_abn_or_tax_id, vendor_address,
                invoice_number, invoice_number_normalized, invoice_date, due_date,
                currency, currency_symbol, currency_source,
                subtotal, tax_amount, total_amount,
                calculated_subtotal, calculated_total, math_verified, math_discrepancy,
                duplicate_status, duplicate_of_invoice_id,
                extracted_payload_json, confidence_scores_json, extraction_error,
                created_at, updated_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?,
                ?, ?, ?,
                ?, ?
            )
            """,
            (
                invoice_id,
                file.filename or stored_filename,
                stored_filename,
                mime_type,
                size_bytes,
                sha256_hex,
                invoice_status.value,
                1 if verification.review_required or extraction_error else 0,
                json.dumps([f.model_dump() for f in verification.flags]),
                extracted.vendor_name,
                normalize_vendor_name(extracted.vendor_name),
                extracted.vendor_abn_or_tax_id,
                extracted.vendor_address,
                extracted.invoice_number,
                normalize_invoice_number(extracted.invoice_number),
                extracted.invoice_date,
                extracted.due_date,
                extracted.currency,
                extracted.currency_symbol,
                extracted.currency_source.value,
                extracted.subtotal,
                extracted.tax_amount,
                extracted.total_amount,
                verification.calculated_subtotal,
                verification.calculated_total,
                1 if verification.math_verified else 0,
                verification.math_discrepancy,
                dup_result.duplicate_status.value,
                dup_result.duplicate_of_invoice_id,
                extracted.model_dump_json(),
                json.dumps(extracted.field_confidences),
                extraction_error,
                now,
                now,
            ),
        )

        _replace_line_items(conn, invoice_id, extracted.line_items)

        conn.execute(
            """
            INSERT INTO audit_events (invoice_id, event_type, actor, details_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                "invoice_uploaded",
                "system",
                json.dumps(
                    {
                        "filename": file.filename,
                        "status": invoice_status.value,
                        "extraction_error": extraction_error,
                    }
                ),
                now,
            ),
        )
        conn.commit()
        return _fetch_invoice_detail(conn, invoice_id)


@router.get("/{invoice_id}", response_model=InvoiceDetail)
def get_invoice(invoice_id: str) -> InvoiceDetail:
    """Retrieve full invoice detail by ID."""
    with get_db_connection() as conn:
        return _fetch_invoice_detail(conn, invoice_id)


@router.patch("/{invoice_id}", response_model=InvoiceDetail)
def update_invoice(invoice_id: str, payload: InvoiceUpdateRequest) -> InvoiceDetail:
    """Update editable invoice fields and re-run deterministic verification."""
    with get_db_connection() as conn:
        existing = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

        existing_detail = _fetch_invoice_detail(conn, invoice_id)
        fields_set = payload.model_fields_set

        def pick(name: str):
            return getattr(payload, name) if name in fields_set else getattr(existing_detail, name)

        if "currency" in fields_set:
            if payload.currency is None:
                next_currency = "INR"
                next_currency_source = CurrencySource.DEFAULT
            else:
                next_currency = payload.currency
                next_currency_source = (
                    existing_detail.currency_source
                    if payload.currency == existing_detail.currency
                    and existing_detail.currency_source != CurrencySource.UNKNOWN
                    else CurrencySource.MANUAL
                )
        else:
            next_currency = existing_detail.currency or "INR"
            next_currency_source = (
                existing_detail.currency_source
                if existing_detail.currency
                else CurrencySource.DEFAULT
            )

        updated_confidences = {
            k: v for k, v in existing_detail.confidence_scores.items() if k not in fields_set
        }

        updated_data = ExtractedInvoiceData(
            vendor_name=pick("vendor_name"),
            vendor_abn_or_tax_id=pick("vendor_abn_or_tax_id"),
            vendor_address=pick("vendor_address"),
            invoice_number=pick("invoice_number"),
            invoice_date=pick("invoice_date"),
            due_date=pick("due_date"),
            currency=next_currency,
            currency_symbol=existing_detail.currency_symbol,
            currency_source=next_currency_source,
            subtotal=pick("subtotal"),
            tax_amount=pick("tax_amount"),
            total_amount=pick("total_amount"),
            line_items=(
                pick("line_items")
                if "line_items" in fields_set and payload.line_items is not None
                else existing_detail.line_items
            ),
            field_confidences=updated_confidences,
        )

        dup_result = check_for_duplicates(
            conn=conn,
            current_invoice_id=invoice_id,
            file_sha256=existing["file_sha256"],
            vendor_name=updated_data.vendor_name,
            invoice_number=updated_data.invoice_number,
        )
        verification = verify_invoice_data(updated_data, duplicate_result=dup_result)

        # Never allow a mixed-currency invoice to be marked verified
        if verification.has_mixed_currency and payload.status == InvoiceStatus.VERIFIED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Mixed-currency invoices cannot be marked verified. "
                    "Resolve line-item currency mismatches first."
                ),
            )

        next_status = payload.status or (
            InvoiceStatus.NEEDS_REVIEW if verification.review_required else InvoiceStatus.VERIFIED
        )
        if verification.has_mixed_currency and next_status != InvoiceStatus.REJECTED:
            next_status = InvoiceStatus.NEEDS_REVIEW

        review_required = (
            False
            if next_status in (InvoiceStatus.VERIFIED, InvoiceStatus.REJECTED)
            else verification.review_required
        )
        now = _utc_now_iso()

        conn.execute(
            """
            UPDATE invoices SET
                status = ?,
                review_required = ?,
                review_flags_json = ?,
                vendor_name = ?,
                vendor_name_normalized = ?,
                vendor_abn_or_tax_id = ?,
                vendor_address = ?,
                invoice_number = ?,
                invoice_number_normalized = ?,
                invoice_date = ?,
                due_date = ?,
                currency = ?,
                currency_symbol = ?,
                currency_source = ?,
                subtotal = ?,
                tax_amount = ?,
                total_amount = ?,
                calculated_subtotal = ?,
                calculated_total = ?,
                math_verified = ?,
                math_discrepancy = ?,
                duplicate_status = ?,
                duplicate_of_invoice_id = ?,
                confidence_scores_json = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                next_status.value,
                1 if review_required else 0,
                json.dumps([f.model_dump() for f in verification.flags]),
                updated_data.vendor_name,
                normalize_vendor_name(updated_data.vendor_name),
                updated_data.vendor_abn_or_tax_id,
                updated_data.vendor_address,
                updated_data.invoice_number,
                normalize_invoice_number(updated_data.invoice_number),
                updated_data.invoice_date,
                updated_data.due_date,
                updated_data.currency,
                updated_data.currency_symbol,
                updated_data.currency_source.value,
                updated_data.subtotal,
                updated_data.tax_amount,
                updated_data.total_amount,
                verification.calculated_subtotal,
                verification.calculated_total,
                1 if verification.math_verified else 0,
                verification.math_discrepancy,
                dup_result.duplicate_status.value,
                dup_result.duplicate_of_invoice_id,
                json.dumps(updated_confidences),
                now,
                invoice_id,
            ),
        )

        if payload.line_items is not None:
            _replace_line_items(conn, invoice_id, payload.line_items)

        conn.execute(
            """
            INSERT INTO audit_events (invoice_id, event_type, actor, details_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                "invoice_updated",
                "ap_officer",
                json.dumps({"status": next_status.value}),
                now,
            ),
        )
        conn.commit()
        return _fetch_invoice_detail(conn, invoice_id)


@router.get("/{invoice_id}/document")
def preview_invoice_document(invoice_id: str) -> FileResponse:
    """Serve the privately stored invoice file for authenticated UI preview."""
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT stored_filename, mime_type, original_filename FROM invoices WHERE id = ?",
            (invoice_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

        file_path = get_private_document_path(row["stored_filename"])
        return FileResponse(
            path=file_path,
            media_type=row["mime_type"],
            filename=row["original_filename"],
            content_disposition_type="inline",
        )


@router.get("/{invoice_id}/audit", response_model=List[AuditEvent])
def get_invoice_audit_events(invoice_id: str) -> List[AuditEvent]:
    """Return audit trail events for an invoice, newest first."""
    with get_db_connection() as conn:
        exists = conn.execute("SELECT 1 FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

        rows = conn.execute(
            "SELECT * FROM audit_events WHERE invoice_id = ? ORDER BY id DESC",
            (invoice_id,),
        ).fetchall()
        return [
            AuditEvent(
                id=row["id"],
                invoice_id=row["invoice_id"],
                event_type=row["event_type"],
                actor=row["actor"],
                details=json.loads(row["details_json"] or "{}"),
                created_at=row["created_at"],
            )
            for row in rows
        ]


@router.post("/{invoice_id}/re-extract", response_model=InvoiceDetail)
def re_extract_invoice(invoice_id: str) -> InvoiceDetail:
    """Re-run Gemini extraction and deterministic verification on a stored invoice."""
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

        stored_path = get_private_document_path(row["stored_filename"])
        now = _utc_now_iso()

        try:
            extracted = extract_invoice_with_gemini(stored_path, row["mime_type"])
            extraction_error = None
        except ExtractionServiceError as exc:
            extracted = ExtractedInvoiceData(
                currency=None,
                currency_symbol=None,
                currency_source=CurrencySource.UNKNOWN,
            )
            extraction_error = str(exc)

        dup_result = check_for_duplicates(
            conn=conn,
            current_invoice_id=invoice_id,
            file_sha256=row["file_sha256"],
            vendor_name=extracted.vendor_name,
            invoice_number=extracted.invoice_number,
        )
        verification = verify_invoice_data(extracted, duplicate_result=dup_result)

        if extraction_error is not None:
            next_status = InvoiceStatus.EXTRACTION_FAILED
        elif verification.review_required:
            next_status = InvoiceStatus.NEEDS_REVIEW
        else:
            next_status = InvoiceStatus.VERIFIED

        conn.execute(
            """
            UPDATE invoices SET
                status = ?,
                review_required = ?,
                review_flags_json = ?,
                vendor_name = ?,
                vendor_name_normalized = ?,
                vendor_abn_or_tax_id = ?,
                vendor_address = ?,
                invoice_number = ?,
                invoice_number_normalized = ?,
                invoice_date = ?,
                due_date = ?,
                currency = ?,
                currency_symbol = ?,
                currency_source = ?,
                subtotal = ?,
                tax_amount = ?,
                total_amount = ?,
                calculated_subtotal = ?,
                calculated_total = ?,
                math_verified = ?,
                math_discrepancy = ?,
                duplicate_status = ?,
                duplicate_of_invoice_id = ?,
                extracted_payload_json = ?,
                confidence_scores_json = ?,
                extraction_error = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                next_status.value,
                1 if verification.review_required or extraction_error else 0,
                json.dumps([f.model_dump() for f in verification.flags]),
                extracted.vendor_name,
                normalize_vendor_name(extracted.vendor_name),
                extracted.vendor_abn_or_tax_id,
                extracted.vendor_address,
                extracted.invoice_number,
                normalize_invoice_number(extracted.invoice_number),
                extracted.invoice_date,
                extracted.due_date,
                extracted.currency,
                extracted.currency_symbol,
                extracted.currency_source.value,
                extracted.subtotal,
                extracted.tax_amount,
                extracted.total_amount,
                verification.calculated_subtotal,
                verification.calculated_total,
                1 if verification.math_verified else 0,
                verification.math_discrepancy,
                dup_result.duplicate_status.value,
                dup_result.duplicate_of_invoice_id,
                extracted.model_dump_json(),
                json.dumps(extracted.field_confidences),
                extraction_error,
                now,
                invoice_id,
            ),
        )

        _replace_line_items(conn, invoice_id, extracted.line_items)
        conn.execute(
            """
            INSERT INTO audit_events (invoice_id, event_type, actor, details_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                "invoice_re_extracted",
                "ap_officer",
                json.dumps({"status": next_status.value, "extraction_error": extraction_error}),
                now,
            ),
        )
        conn.commit()
        return _fetch_invoice_detail(conn, invoice_id)
