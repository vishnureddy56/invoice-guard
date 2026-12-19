"""SQLite database initialization and connection helpers."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import get_settings


def _get_db_path() -> Path:
    return get_settings().database_file_path


def init_db() -> None:
    """Initialize SQLite schema for invoices, line items, and audit events."""
    db_path = _get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id TEXT PRIMARY KEY,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                file_sha256 TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'uploaded',
                review_required INTEGER NOT NULL DEFAULT 1,
                review_flags_json TEXT NOT NULL DEFAULT '[]',

                vendor_name TEXT,
                vendor_name_normalized TEXT,
                vendor_abn_or_tax_id TEXT,
                vendor_address TEXT,

                invoice_number TEXT,
                invoice_number_normalized TEXT,
                invoice_date TEXT,
                due_date TEXT,
                currency TEXT,
                currency_symbol TEXT,
                currency_source TEXT NOT NULL DEFAULT 'unknown',

                subtotal REAL,
                tax_amount REAL,
                total_amount REAL,

                calculated_subtotal REAL,
                calculated_total REAL,
                math_verified INTEGER NOT NULL DEFAULT 0,
                math_discrepancy REAL,

                duplicate_status TEXT NOT NULL DEFAULT 'not_checked',
                duplicate_of_invoice_id TEXT,

                extracted_payload_json TEXT,
                confidence_scores_json TEXT,
                extraction_error TEXT,

                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_invoices_vendor_inv
                ON invoices (vendor_name_normalized, invoice_number_normalized);

            CREATE INDEX IF NOT EXISTS idx_invoices_sha256
                ON invoices (file_sha256);

            CREATE TABLE IF NOT EXISTS invoice_line_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id TEXT NOT NULL,
                line_order INTEGER NOT NULL,
                description TEXT,
                quantity REAL,
                unit_price REAL,
                tax_rate REAL,
                line_total REAL,
                calculated_line_total REAL,
                currency TEXT,
                confidence REAL,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS audit_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL DEFAULT 'system',
                details_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
            );
            """
        )
        # Lightweight migration for existing SQLite prototype databases
        invoice_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(invoices)").fetchall()
        }
        if "currency_symbol" not in invoice_cols:
            conn.execute("ALTER TABLE invoices ADD COLUMN currency_symbol TEXT")
        if "currency_source" not in invoice_cols:
            conn.execute(
                "ALTER TABLE invoices ADD COLUMN currency_source TEXT NOT NULL DEFAULT 'unknown'"
            )

        line_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(invoice_line_items)").fetchall()
        }
        if "currency" not in line_cols:
            conn.execute("ALTER TABLE invoice_line_items ADD COLUMN currency TEXT")

        conn.commit()


@contextmanager
def get_db_connection() -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with row_factory enabled."""
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
    finally:
        conn.close()
