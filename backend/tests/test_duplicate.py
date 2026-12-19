"""Unit tests for vendor/invoice normalization and duplicate detection."""

import sqlite3

from app.models.invoice import DuplicateStatus
from app.services.duplicate import (
    check_for_duplicates,
    normalize_invoice_number,
    normalize_vendor_name,
)


def test_normalize_vendor_name_strips_legal_suffixes_and_punctuation():
    assert normalize_vendor_name("Metro Civil Works Pty. Ltd.") == "metro civil works"
    assert normalize_vendor_name("Metro Civil Works Limited") == "metro civil works"
    assert normalize_vendor_name("Acme, Inc.") == "acme"


def test_normalize_invoice_number_strips_separators():
    assert normalize_invoice_number("inv-2026/0042") == "INV20260042"
    assert normalize_invoice_number(" INV 2026 0042 ") == "INV20260042"


def test_check_for_duplicates_detects_normalized_match():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE invoices (
            id TEXT PRIMARY KEY,
            file_sha256 TEXT NOT NULL,
            vendor_name_normalized TEXT,
            invoice_number_normalized TEXT
        )
        """
    )
    conn.execute(
        "INSERT INTO invoices (id, file_sha256, vendor_name_normalized, invoice_number_normalized) VALUES (?, ?, ?, ?)",
        ("inv-existing", "hash-1", "metro civil works", "INV20260042"),
    )

    result = check_for_duplicates(
        conn=conn,
        current_invoice_id="inv-new",
        file_sha256="hash-2",
        vendor_name="Metro Civil Works Pty Ltd",
        invoice_number="inv-2026-0042",
    )
    assert result.duplicate_status == DuplicateStatus.POTENTIAL_DUPLICATE
    assert result.duplicate_of_invoice_id == "inv-existing"
