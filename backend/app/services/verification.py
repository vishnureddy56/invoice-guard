"""Deterministic mathematical and policy verification service.

Strictly separated from AI extraction: never trusts AI-generated totals without
independent recalculation.
"""

from typing import List, Optional

from app.config import get_settings
from app.models.invoice import (
    DuplicateCheckResult,
    DuplicateStatus,
    ExtractedInvoiceData,
    ReviewFlag,
    ReviewFlagSeverity,
    VerificationResult,
)


def verify_invoice_data(
    data: ExtractedInvoiceData,
    duplicate_result: Optional[DuplicateCheckResult] = None,
) -> VerificationResult:
    """Independently recalculate line items, subtotal, and total, and emit review flags."""
    settings = get_settings()
    tolerance = settings.math_tolerance
    conf_threshold = settings.confidence_review_threshold

    flags: List[ReviewFlag] = []
    math_verified = True
    calculated_subtotal: Optional[float] = None
    calculated_total: Optional[float] = None
    math_discrepancy: Optional[float] = None

    # 1. Required metadata checks (missing data must never be fabricated)
    if not data.vendor_name:
        flags.append(
            ReviewFlag(
                code="MISSING_VENDOR_NAME",
                severity=ReviewFlagSeverity.CRITICAL,
                field="vendor_name",
                message="Vendor name could not be extracted and requires manual entry.",
            )
        )
    if not data.invoice_number:
        flags.append(
            ReviewFlag(
                code="MISSING_INVOICE_NUMBER",
                severity=ReviewFlagSeverity.CRITICAL,
                field="invoice_number",
                message="Invoice number is missing; duplicate detection cannot be completed reliably.",
            )
        )
    if data.total_amount is None:
        math_verified = False
        flags.append(
            ReviewFlag(
                code="MISSING_TOTAL_AMOUNT",
                severity=ReviewFlagSeverity.CRITICAL,
                field="total_amount",
                message="Invoice total amount is missing.",
            )
        )

    # 2. Recalculate line items and subtotal deterministically
    if data.line_items:
        line_sum = 0.0
        has_valid_lines = False
        for idx, item in enumerate(data.line_items, start=1):
            if item.quantity is not None and item.unit_price is not None:
                expected_line = round(item.quantity * item.unit_price, 2)
                if item.line_total is not None:
                    diff = abs(expected_line - item.line_total)
                    if diff > tolerance:
                        math_verified = False
                        flags.append(
                            ReviewFlag(
                                code="LINE_ITEM_MATH_MISMATCH",
                                severity=ReviewFlagSeverity.WARNING,
                                field=f"line_items[{idx - 1}]",
                                message=(
                                    f"Line {idx} total ({item.line_total:.2f}) does not match "
                                    f"qty * unit price ({expected_line:.2f})."
                                ),
                            )
                        )
                    line_sum += item.line_total
                    has_valid_lines = True
                else:
                    line_sum += expected_line
                    has_valid_lines = True
            elif item.line_total is not None:
                line_sum += item.line_total
                has_valid_lines = True

        if has_valid_lines:
            calculated_subtotal = round(line_sum, 2)
            if data.subtotal is not None and abs(calculated_subtotal - data.subtotal) > tolerance:
                math_verified = False
                flags.append(
                    ReviewFlag(
                        code="SUBTOTAL_MISMATCH",
                        severity=ReviewFlagSeverity.WARNING,
                        field="subtotal",
                        message=(
                            f"Extracted subtotal ({data.subtotal:.2f}) differs from sum of "
                            f"line items ({calculated_subtotal:.2f})."
                        ),
                    )
                )

    # 3. Verify subtotal + tax == total
    effective_subtotal = calculated_subtotal if calculated_subtotal is not None else data.subtotal
    if effective_subtotal is not None:
        tax = data.tax_amount or 0.0
        calculated_total = round(effective_subtotal + tax, 2)
        if data.total_amount is not None:
            math_discrepancy = round(data.total_amount - calculated_total, 2)
            if abs(math_discrepancy) > tolerance:
                math_verified = False
                flags.append(
                    ReviewFlag(
                        code="TOTAL_MATH_MISMATCH",
                        severity=ReviewFlagSeverity.CRITICAL,
                        field="total_amount",
                        message=(
                            f"Extracted total ({data.total_amount:.2f}) does not match "
                            f"recalculated total ({calculated_total:.2f})."
                        ),
                    )
                )
    else:
        math_verified = False
        if data.total_amount is not None:
            flags.append(
                ReviewFlag(
                    code="MISSING_SUBTOTAL_OR_LINE_ITEMS",
                    severity=ReviewFlagSeverity.WARNING,
                    field="subtotal",
                    message="Neither subtotal nor line items were provided; total cannot be independently recalculated.",
                )
            )

    # 4. Confidence threshold checks
    for field_name, score in data.field_confidences.items():
        if score < conf_threshold:
            flags.append(
                ReviewFlag(
                    code="LOW_CONFIDENCE_FIELD",
                    severity=ReviewFlagSeverity.WARNING,
                    field=field_name,
                    message=f"Field '{field_name}' has low extraction confidence ({score:.0%}).",
                )
            )

    for uncertain_field in data.uncertain_fields:
        flags.append(
            ReviewFlag(
                code="UNCERTAIN_FIELD",
                severity=ReviewFlagSeverity.WARNING,
                field=uncertain_field,
                message=f"AI marked '{uncertain_field}' as uncertain or illegible.",
            )
        )

    # 5. Duplicate check integration
    if duplicate_result and duplicate_result.duplicate_status in (
        DuplicateStatus.POTENTIAL_DUPLICATE,
        DuplicateStatus.EXACT_FILE_DUPLICATE,
    ):
        flags.append(
            ReviewFlag(
                code="POTENTIAL_DUPLICATE",
                severity=ReviewFlagSeverity.CRITICAL,
                field="invoice_number",
                message=duplicate_result.reason or "Potential duplicate invoice detected.",
            )
        )

    review_required = (not math_verified) or len(flags) > 0

    return VerificationResult(
        math_verified=math_verified,
        calculated_subtotal=calculated_subtotal,
        calculated_total=calculated_total,
        math_discrepancy=math_discrepancy,
        flags=flags,
        review_required=review_required,
    )
