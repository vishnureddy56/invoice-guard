"""Google Gemini AI extraction service using the official Google Gen AI SDK."""

import json
import time
from pathlib import Path
from typing import List, Optional

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.invoice import (
    CurrencySource,
    ExtractedInvoiceData,
    ExtractedLineItem,
    validate_iso_4217_currency,
)

EXTRACTION_SYSTEM_PROMPT = """
You are an accounts payable document extraction assistant for a city council.
Extract structured invoice fields from the attached PDF or image document.

Rules:
- Never fabricate or guess missing values. If a field is not present or illegible, return null.
- List any ambiguous, partially obscured, or low-clarity field names in `uncertain_fields`.
- Provide a confidence score between 0.0 and 1.0 for each key field in `field_confidences`.
- Use ISO-8601 dates (YYYY-MM-DD) when dates are present and unambiguous.
- Currency rules:
  - Record the exact currency symbol/token printed on the document in `currency_symbol` (for example "₹", "Rs.", "$", "€", "£", "USD", "INR"), or null if no currency indicator appears.
  - Set `currency_explicit` to true ONLY if a currency symbol or ISO code is visibly printed on the invoice; otherwise set it to false and leave `currency` as null (do NOT convert amounts).
  - For every line item that visibly shows a currency symbol or code (for example "$" -> "USD", "₹" -> "INR", "€" -> "EUR", "£" -> "GBP"), always populate `line_items[].currency` with that 3-letter ISO-4217 code (even if ambiguous). This is required to detect mixed-currency invoices.
  - If only a bare "$" symbol appears without "USD", "US$", "AUD", "CAD", "SGD", or a country/address clue, set `currency_ambiguous` to true, add "currency" to `uncertain_fields`, and leave header `currency` as null rather than guessing INR.
- Return valid JSON matching the requested schema.
""".strip()

_MAX_TRANSIENT_RETRIES = 2
_RETRY_BACKOFF_SECONDS = (1.0, 2.0)


class ExtractionServiceError(Exception):
    """Raised when AI extraction cannot be completed cleanly."""


class _GeminiFieldConfidence(BaseModel):
    field_name: str
    confidence: float = Field(ge=0.0, le=1.0)


class _GeminiLineItem(BaseModel):
    description: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    tax_rate: Optional[float] = None
    line_total: Optional[float] = None
    currency: Optional[str] = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class _GeminiInvoiceSchema(BaseModel):
    """Gemini-compatible schema without Dict/additionalProperties."""

    vendor_name: Optional[str] = None
    vendor_abn_or_tax_id: Optional[str] = None
    vendor_address: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: Optional[str] = None
    currency_symbol: Optional[str] = None
    currency_explicit: bool = False
    currency_ambiguous: bool = False
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    line_items: List[_GeminiLineItem] = Field(default_factory=list)
    field_confidences: List[_GeminiFieldConfidence] = Field(default_factory=list)
    uncertain_fields: List[str] = Field(default_factory=list)


def _is_transient_gemini_error(exc: Exception) -> bool:
    """Detect transient 503/UNAVAILABLE errors suitable for short retry."""
    msg = str(exc).upper()
    return "503" in msg or "UNAVAILABLE" in msg


def _normalize_optional_iso(raw: Optional[str]) -> Optional[str]:
    """Validate an extracted ISO code, returning None if blank or unrecognizable."""
    if not raw or not raw.strip():
        return None
    try:
        return validate_iso_4217_currency(raw)
    except ValueError:
        return None


def extract_invoice_with_gemini(file_path: Path, mime_type: str) -> ExtractedInvoiceData:
    """
    Send an invoice PDF or image to the configured Gemini model for structured extraction.

    Retries briefly on transient 503 UNAVAILABLE errors.
    Raises ExtractionServiceError if the API key is unconfigured or the model call fails.
    """
    settings = get_settings()
    if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
        raise ExtractionServiceError(
            "GEMINI_API_KEY is not configured. Set it in backend/.env to enable AI extraction."
        )

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        document_bytes = file_path.read_bytes()

        response = None
        last_exc: Optional[Exception] = None
        for attempt in range(_MAX_TRANSIENT_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=[
                        types.Part.from_bytes(data=document_bytes, mime_type=mime_type),
                        "Extract all invoice fields, line items (with per-line currency if shown), and confidence metadata.",
                    ],
                    config=types.GenerateContentConfig(
                        system_instruction=EXTRACTION_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=_GeminiInvoiceSchema,
                        temperature=0.0,
                    ),
                )
                break
            except Exception as exc:
                last_exc = exc
                if attempt < _MAX_TRANSIENT_RETRIES and _is_transient_gemini_error(exc):
                    time.sleep(_RETRY_BACKOFF_SECONDS[attempt])
                    continue
                raise

        if response is None or not response.text:
            if last_exc is not None:
                raise ExtractionServiceError(f"Gemini extraction failed: {last_exc}") from last_exc
            raise ExtractionServiceError("Gemini returned an empty extraction response.")

        raw_data = json.loads(response.text)
        parsed = _GeminiInvoiceSchema.model_validate(raw_data)

        uncertain_fields = list(parsed.uncertain_fields)
        detected_currency = _normalize_optional_iso(parsed.currency)
        currency_ambiguous = parsed.currency_ambiguous

        # Cautious handling for bare "$" symbol without country/code disambiguation
        if (
            parsed.currency_symbol
            and parsed.currency_symbol.strip() == "$"
            and not currency_ambiguous
            and detected_currency == "USD"
        ):
            # Only keep non-ambiguous if model explicitly reported high confidence (>= 0.90)
            conf_map = {item.field_name: item.confidence for item in parsed.field_confidences}
            if conf_map.get("currency", 0.0) < 0.90:
                currency_ambiguous = True

        if currency_ambiguous and "currency" not in uncertain_fields:
            uncertain_fields.append("currency")

        if parsed.currency_explicit and detected_currency:
            final_currency = detected_currency
            currency_source = CurrencySource.DETECTED
        elif currency_ambiguous or parsed.currency_symbol:
            # A currency indicator IS present but ambiguous/unmapped — do NOT silently default to INR
            final_currency = detected_currency
            currency_source = CurrencySource.DETECTED if detected_currency else CurrencySource.UNKNOWN
        else:
            # Default to INR only when the invoice has no currency indicator at all
            final_currency = detected_currency or "INR"
            currency_source = CurrencySource.DETECTED if detected_currency else CurrencySource.DEFAULT

        line_items: List[ExtractedLineItem] = []
        for item in parsed.line_items:
            raw_line_curr = item.currency.strip() if item.currency else ""
            norm_line_curr = _normalize_optional_iso(raw_line_curr)
            if raw_line_curr and not norm_line_curr:
                uncertain_fields.append("line_items")
            line_items.append(
                ExtractedLineItem(
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    tax_rate=item.tax_rate,
                    line_total=item.line_total,
                    currency=norm_line_curr,
                    confidence=item.confidence,
                )
            )

        return ExtractedInvoiceData(
            vendor_name=parsed.vendor_name,
            vendor_abn_or_tax_id=parsed.vendor_abn_or_tax_id,
            vendor_address=parsed.vendor_address,
            invoice_number=parsed.invoice_number,
            invoice_date=parsed.invoice_date,
            due_date=parsed.due_date,
            currency=final_currency,
            currency_symbol=parsed.currency_symbol,
            currency_source=currency_source,
            currency_ambiguous=currency_ambiguous,
            subtotal=parsed.subtotal,
            tax_amount=parsed.tax_amount,
            total_amount=parsed.total_amount,
            line_items=line_items,
            field_confidences={
                item.field_name: item.confidence for item in parsed.field_confidences
            },
            uncertain_fields=uncertain_fields,
        )
    except ExtractionServiceError:
        raise
    except Exception as exc:
        raise ExtractionServiceError(f"Gemini extraction failed: {exc}") from exc
