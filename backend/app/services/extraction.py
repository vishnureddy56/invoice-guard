"""Google Gemini AI extraction service using the official Google Gen AI SDK."""

import json
from pathlib import Path
from typing import List, Optional

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.invoice import ExtractedInvoiceData, ExtractedLineItem

EXTRACTION_SYSTEM_PROMPT = """
You are an accounts payable document extraction assistant for a city council.
Extract structured invoice fields from the attached PDF or image document.

Rules:
- Never fabricate or guess missing values. If a field is not present or illegible, return null.
- List any ambiguous, partially obscured, or low-clarity field names in `uncertain_fields`.
- Provide a confidence score between 0.0 and 1.0 for each key field in `field_confidences`.
- Use ISO-8601 dates (YYYY-MM-DD) when dates are present and unambiguous.
- If a currency is explicitly stated on the invoice (for example USD, EUR, GBP, AUD, or INR / ₹), return its 3-letter ISO-4217 currency code without converting any amounts. If no currency is stated, default to "INR".
- Return valid JSON matching the requested schema.
""".strip()


class ExtractionServiceError(Exception):
    """Raised when AI extraction cannot be completed cleanly."""


class _GeminiFieldConfidence(BaseModel):
    field_name: str
    confidence: float = Field(ge=0.0, le=1.0)


class _GeminiInvoiceSchema(BaseModel):
    """Gemini-compatible schema without Dict/additionalProperties."""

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
    field_confidences: List[_GeminiFieldConfidence] = Field(default_factory=list)
    uncertain_fields: List[str] = Field(default_factory=list)


def extract_invoice_with_gemini(file_path: Path, mime_type: str) -> ExtractedInvoiceData:
    """
    Send an invoice PDF or image to the configured Gemini model for structured extraction.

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

        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=document_bytes, mime_type=mime_type),
                "Extract all invoice fields, line items, and confidence metadata.",
            ],
            config=types.GenerateContentConfig(
                system_instruction=EXTRACTION_SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=_GeminiInvoiceSchema,
                temperature=0.0,
            ),
        )

        if not response.text:
            raise ExtractionServiceError("Gemini returned an empty extraction response.")

        raw_data = json.loads(response.text)
        parsed = _GeminiInvoiceSchema.model_validate(raw_data)
        return ExtractedInvoiceData(
            vendor_name=parsed.vendor_name,
            vendor_abn_or_tax_id=parsed.vendor_abn_or_tax_id,
            vendor_address=parsed.vendor_address,
            invoice_number=parsed.invoice_number,
            invoice_date=parsed.invoice_date,
            due_date=parsed.due_date,
            currency=(parsed.currency or "INR").strip().upper(),
            subtotal=parsed.subtotal,
            tax_amount=parsed.tax_amount,
            total_amount=parsed.total_amount,
            line_items=parsed.line_items,
            field_confidences={
                item.field_name: item.confidence for item in parsed.field_confidences
            },
            uncertain_fields=parsed.uncertain_fields,
        )
    except ExtractionServiceError:
        raise
    except Exception as exc:
        raise ExtractionServiceError(f"Gemini extraction failed: {exc}") from exc
