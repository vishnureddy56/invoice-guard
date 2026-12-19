import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, RefreshCw, Save, XCircle } from "lucide-react";
import type {
  AuditEvent,
  ExtractedLineItem,
  InvoiceDetail,
  InvoiceStatus,
  InvoiceUpdateRequest,
} from "../../types/invoice";
import { COMMON_CURRENCIES, DEFAULT_CURRENCY, formatMoney } from "../../utils/currency";
import { AuditHistoryList } from "./AuditHistoryList";
import { ConfidenceIndicator } from "./ConfidenceIndicator";
import { LineItemsTable } from "./LineItemsTable";
import { DuplicateStatusBadge, InvoiceStatusBadge } from "./StatusBadge";

interface InvoiceEditorPanelProps {
  invoice: InvoiceDetail;
  auditEvents: AuditEvent[];
  loadingAudit: boolean;
  saving: boolean;
  reExtracting: boolean;
  onSave: (payload: InvoiceUpdateRequest) => Promise<void>;
  onReExtract: () => Promise<void>;
  onInspectDuplicate?: (invoiceId: string) => void;
}

function toNumberOrNull(raw: string): number | null {
  if (raw.trim() === "") return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function InvoiceEditorPanel({
  invoice,
  auditEvents,
  loadingAudit,
  saving,
  reExtracting,
  onSave,
  onReExtract,
  onInspectDuplicate,
}: InvoiceEditorPanelProps) {
  const [vendorName, setVendorName] = useState(invoice.vendor_name ?? "");
  const [vendorAbn, setVendorAbn] = useState(invoice.vendor_abn_or_tax_id ?? "");
  const [vendorAddress, setVendorAddress] = useState(invoice.vendor_address ?? "");
  const [invoiceNumber, setInvoiceNumber] = useState(invoice.invoice_number ?? "");
  const [invoiceDate, setInvoiceDate] = useState(invoice.invoice_date ?? "");
  const [dueDate, setDueDate] = useState(invoice.due_date ?? "");
  const [currency, setCurrency] = useState(invoice.currency ?? "");
  const [subtotal, setSubtotal] = useState(invoice.subtotal !== null ? String(invoice.subtotal) : "");
  const [taxAmount, setTaxAmount] = useState(
    invoice.tax_amount !== null ? String(invoice.tax_amount) : ""
  );
  const [totalAmount, setTotalAmount] = useState(
    invoice.total_amount !== null ? String(invoice.total_amount) : ""
  );
  const [lineItems, setLineItems] = useState<ExtractedLineItem[]>(invoice.line_items);

  useEffect(() => {
    setVendorName(invoice.vendor_name ?? "");
    setVendorAbn(invoice.vendor_abn_or_tax_id ?? "");
    setVendorAddress(invoice.vendor_address ?? "");
    setInvoiceNumber(invoice.invoice_number ?? "");
    setInvoiceDate(invoice.invoice_date ?? "");
    setDueDate(invoice.due_date ?? "");
    setCurrency(invoice.currency ?? "");
    setSubtotal(invoice.subtotal !== null ? String(invoice.subtotal) : "");
    setTaxAmount(invoice.tax_amount !== null ? String(invoice.tax_amount) : "");
    setTotalAmount(invoice.total_amount !== null ? String(invoice.total_amount) : "");
    setLineItems(invoice.line_items);
  }, [invoice]);

  const buildPayload = (statusOverride?: InvoiceStatus): InvoiceUpdateRequest => ({
    vendor_name: vendorName.trim() || null,
    vendor_abn_or_tax_id: vendorAbn.trim() || null,
    vendor_address: vendorAddress.trim() || null,
    invoice_number: invoiceNumber.trim() || null,
    invoice_date: invoiceDate.trim() || null,
    due_date: dueDate.trim() || null,
    currency: currency.trim().toUpperCase() || null,
    subtotal: toNumberOrNull(subtotal),
    tax_amount: toNumberOrNull(taxAmount),
    total_amount: toNumberOrNull(totalAmount),
    line_items: lineItems,
    status: statusOverride,
  });

  const conf = invoice.confidence_scores || {};
  const hasMixedCurrency = invoice.review_flags.some((f) => f.code === "MIXED_CURRENCY_DETECTED");
  const currencyOptions: string[] = [...COMMON_CURRENCIES];
  if (currency && !currencyOptions.includes(currency.toUpperCase())) {
    currencyOptions.push(currency.toUpperCase());
  }

  const currencySourceLabel: Record<string, string> = {
    detected: invoice.currency_symbol ? `Detected (${invoice.currency_symbol})` : "Detected from invoice",
    default: "Defaulted to INR (not printed)",
    manual: "Manually selected",
    unknown: "Unknown (extraction incomplete)",
  };

  return (
    <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div>
          <h2 className="text-sm font-semibold text-slate-900">Extracted Data & Verification</h2>
          <p className="text-xs text-slate-500">
            Edit any field below and save to re-run deterministic math and duplicate checks.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <DuplicateStatusBadge status={invoice.duplicate_status} />
          <InvoiceStatusBadge status={invoice.status} />
        </div>
      </div>

      {invoice.extraction_error ? (
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <span className="font-semibold">AI Extraction Notice:</span> {invoice.extraction_error}
          </div>
        </div>
      ) : null}

      {invoice.duplicate_of_invoice_id ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
          <div>
            <span className="font-semibold">Duplicate Alert:</span> Matches existing invoice{" "}
            <span className="font-mono font-semibold">{invoice.duplicate_of_invoice_id.slice(0, 8)}</span>.
          </div>
          {onInspectDuplicate ? (
            <button
              type="button"
              onClick={() => onInspectDuplicate(invoice.duplicate_of_invoice_id!)}
              className="rounded-md border border-rose-300 bg-white px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100"
            >
              View Original
            </button>
          ) : null}
        </div>
      ) : null}

      {hasMixedCurrency ? (
        <div className="flex items-start gap-2 rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <div>
            <span className="font-semibold">Mixed Currency Warning:</span> Line items use different
            currencies than the invoice header. Totals cannot be automatically summed or marked
            verified until resolved.
          </div>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Vendor Name</label>
            <ConfidenceIndicator score={conf.vendor_name} />
          </div>
          <input
            type="text"
            value={vendorName}
            onChange={(e) => setVendorName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Vendor ABN / Tax ID</label>
            <ConfidenceIndicator score={conf.vendor_abn_or_tax_id} />
          </div>
          <input
            type="text"
            value={vendorAbn}
            onChange={(e) => setVendorAbn(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div className="sm:col-span-2">
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Vendor Address</label>
            <ConfidenceIndicator score={conf.vendor_address} />
          </div>
          <input
            type="text"
            value={vendorAddress}
            onChange={(e) => setVendorAddress(e.target.value)}
            placeholder="Not extracted"
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Invoice Number</label>
            <ConfidenceIndicator score={conf.invoice_number} />
          </div>
          <input
            type="text"
            value={invoiceNumber}
            onChange={(e) => setInvoiceNumber(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label htmlFor="invoice-currency-select" className="text-xs font-medium text-slate-600">
              Currency
            </label>
            <ConfidenceIndicator score={conf.currency} />
          </div>
          <select
            id="invoice-currency-select"
            value={currency ? currency.toUpperCase() : ""}
            onChange={(e) => setCurrency(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">Unspecified (default {DEFAULT_CURRENCY})</option>
            {currencyOptions.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
          <div className="mt-1 text-[11px] text-slate-500">
            {currencySourceLabel[invoice.currency_source] ?? currencySourceLabel.unknown}
          </div>
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Invoice Date</label>
            <ConfidenceIndicator score={conf.invoice_date} />
          </div>
          <input
            type="text"
            placeholder="YYYY-MM-DD"
            value={invoiceDate}
            onChange={(e) => setInvoiceDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Due Date</label>
            <ConfidenceIndicator score={conf.due_date} />
          </div>
          <input
            type="text"
            placeholder="YYYY-MM-DD"
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Subtotal</label>
            <ConfidenceIndicator score={conf.subtotal} />
          </div>
          <input
            type="number"
            step="0.01"
            value={subtotal}
            onChange={(e) => setSubtotal(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
          <div className="mt-1 text-[11px] tabular-nums text-slate-500">
            {formatMoney(toNumberOrNull(subtotal), currency)}
          </div>
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Tax</label>
            <ConfidenceIndicator score={conf.tax_amount} />
          </div>
          <input
            type="number"
            step="0.01"
            value={taxAmount}
            onChange={(e) => setTaxAmount(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
          <div className="mt-1 text-[11px] tabular-nums text-slate-500">
            {formatMoney(toNumberOrNull(taxAmount), currency)}
          </div>
        </div>

        <div>
          <div className="mb-1 flex items-center justify-between">
            <label className="text-xs font-medium text-slate-600">Total Amount</label>
            <ConfidenceIndicator score={conf.total_amount} />
          </div>
          <input
            type="number"
            step="0.01"
            value={totalAmount}
            onChange={(e) => setTotalAmount(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-semibold tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none"
          />
          <div className="mt-1 text-[11px] font-medium tabular-nums text-slate-700">
            {formatMoney(toNumberOrNull(totalAmount), currency)}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
        <div>
          <span className="text-slate-500">Recalculated Subtotal:</span>{" "}
          <span className="font-semibold tabular-nums text-slate-900">
            {formatMoney(invoice.calculated_subtotal, currency)}
          </span>
        </div>
        <div>
          <span className="text-slate-500">Recalculated Total:</span>{" "}
          <span className="font-semibold tabular-nums text-slate-900">
            {formatMoney(invoice.calculated_total, currency)}
          </span>
        </div>
      </div>

      <LineItemsTable items={lineItems} currency={currency} onChange={setLineItems} />

      <div>
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Review Flags ({invoice.review_flags.length})
        </h3>
        {invoice.review_flags.length === 0 ? (
          <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-emerald-700">
            <CheckCircle2 className="h-4 w-4" />
            All deterministic math and required-field checks passed.
          </p>
        ) : (
          <ul className="mt-2 space-y-1.5">
            {invoice.review_flags.map((flag, idx) => (
              <li
                key={`${flag.code}-${idx}`}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700"
              >
                <span className="font-semibold text-slate-900">[{flag.severity.toUpperCase()}]</span>{" "}
                {flag.message}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
        <button
          type="button"
          disabled={saving}
          onClick={() => void onSave(buildPayload())}
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
        >
          <Save className="h-3.5 w-3.5" />
          {saving ? "Saving..." : "Save & Re-Verify"}
        </button>

        <button
          type="button"
          disabled={saving || hasMixedCurrency}
          title={hasMixedCurrency ? "Resolve mixed line-item currencies before verifying" : undefined}
          onClick={() => void onSave(buildPayload("verified"))}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <CheckCircle2 className="h-3.5 w-3.5" />
          Mark Verified
        </button>

        <button
          type="button"
          disabled={saving}
          onClick={() => void onSave(buildPayload("rejected"))}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3.5 py-2 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-60"
        >
          <XCircle className="h-3.5 w-3.5" />
          Reject
        </button>

        <button
          type="button"
          disabled={reExtracting}
          onClick={() => void onReExtract()}
          className="ml-auto inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${reExtracting ? "animate-spin" : ""}`} />
          {reExtracting ? "Extracting..." : "Re-Extract with AI"}
        </button>
      </div>

      <AuditHistoryList events={auditEvents} loading={loadingAudit} />
    </div>
  );
}
