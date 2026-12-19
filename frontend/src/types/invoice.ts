export type InvoiceStatus =
  | "uploaded"
  | "extracted"
  | "needs_review"
  | "verified"
  | "rejected"
  | "extraction_failed";

export type DuplicateStatus =
  | "not_checked"
  | "unique"
  | "potential_duplicate"
  | "exact_file_duplicate";

export type CurrencySource = "detected" | "default" | "manual" | "unknown";

export type ReviewFlagSeverity = "info" | "warning" | "critical";

export interface ReviewFlag {
  code: string;
  severity: ReviewFlagSeverity;
  message: string;
  field?: string | null;
}

export interface ExtractedLineItem {
  description: string | null;
  quantity: number | null;
  unit_price: number | null;
  tax_rate: number | null;
  line_total: number | null;
  currency?: string | null;
  confidence: number;
}

export interface InvoiceSummary {
  id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  status: InvoiceStatus;
  review_required: boolean;
  review_flags: ReviewFlag[];
  vendor_name: string | null;
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  currency: string | null;
  currency_symbol: string | null;
  currency_source: CurrencySource;
  total_amount: number | null;
  math_verified: boolean;
  duplicate_status: DuplicateStatus;
  created_at: string;
  updated_at: string;
}

export interface InvoiceDetail extends InvoiceSummary {
  vendor_abn_or_tax_id: string | null;
  vendor_address: string | null;
  subtotal: number | null;
  tax_amount: number | null;
  calculated_subtotal: number | null;
  calculated_total: number | null;
  math_discrepancy: number | null;
  duplicate_of_invoice_id: string | null;
  line_items: ExtractedLineItem[];
  confidence_scores: Record<string, number>;
  extraction_error: string | null;
}

export interface AuditEvent {
  id: number;
  invoice_id: string;
  event_type: string;
  actor: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface InvoiceUpdateRequest {
  vendor_name?: string | null;
  vendor_abn_or_tax_id?: string | null;
  vendor_address?: string | null;
  invoice_number?: string | null;
  invoice_date?: string | null;
  due_date?: string | null;
  currency?: string | null;
  subtotal?: number | null;
  tax_amount?: number | null;
  total_amount?: number | null;
  line_items?: ExtractedLineItem[];
  status?: InvoiceStatus;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  gemini_configured: boolean;
  gemini_model: string;
}
