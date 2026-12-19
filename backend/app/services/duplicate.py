"""Deterministic normalization and duplicate invoice detection service."""

import re
import sqlite3
from typing import Optional

from app.models.invoice import DuplicateCheckResult, DuplicateStatus

_LEGAL_SUFFIXES = (
    "pty ltd",
    "proprietary limited",
    "limited",
    "ltd",
    "inc",
    "incorporated",
    "llc",
    "corp",
    "corporation",
    "co",
    "plc",
)


def normalize_vendor_name(vendor_name: Optional[str]) -> str:
    """Normalize vendor name for reliable duplicate matching across formatting variations."""
    if not vendor_name:
        return ""
    cleaned = vendor_name.lower().strip()
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    # Strip trailing common legal suffixes iteratively
    changed = True
    while changed and cleaned:
        changed = False
        for suffix in _LEGAL_SUFFIXES:
            pattern = rf"(?:^|\s){re.escape(suffix)}$"
            if re.search(pattern, cleaned):
                cleaned = re.sub(pattern, "", cleaned).strip()
                changed = True
                break
    return cleaned


def normalize_invoice_number(invoice_number: Optional[str]) -> str:
    """Normalize invoice number by uppercasing and stripping separators/whitespace."""
    if not invoice_number:
        return ""
    return re.sub(r"[^A-Z0-9]", "", invoice_number.upper().strip())


def check_for_duplicates(
    conn: sqlite3.Connection,
    current_invoice_id: str,
    file_sha256: str,
    vendor_name: Optional[str],
    invoice_number: Optional[str],
) -> DuplicateCheckResult:
    """Check for exact file hash duplicates or normalized vendor + invoice number matches."""
    exact_row = conn.execute(
        "SELECT id FROM invoices WHERE file_sha256 = ? AND id != ? LIMIT 1",
        (file_sha256, current_invoice_id),
    ).fetchone()
    if exact_row:
        return DuplicateCheckResult(
            duplicate_status=DuplicateStatus.EXACT_FILE_DUPLICATE,
            duplicate_of_invoice_id=exact_row["id"],
            reason="Identical file SHA-256 hash already exists in the system.",
        )

    norm_vendor = normalize_vendor_name(vendor_name)
    norm_inv = normalize_invoice_number(invoice_number)

    if norm_vendor and norm_inv:
        match_row = conn.execute(
            """
            SELECT id FROM invoices
            WHERE vendor_name_normalized = ?
              AND invoice_number_normalized = ?
              AND id != ?
            LIMIT 1
            """,
            (norm_vendor, norm_inv, current_invoice_id),
        ).fetchone()
        if match_row:
            return DuplicateCheckResult(
                duplicate_status=DuplicateStatus.POTENTIAL_DUPLICATE,
                duplicate_of_invoice_id=match_row["id"],
                reason=(
                    f"Normalized vendor '{norm_vendor}' and invoice number "
                    f"'{norm_inv}' match an existing record."
                ),
            )

    return DuplicateCheckResult(duplicate_status=DuplicateStatus.UNIQUE)
