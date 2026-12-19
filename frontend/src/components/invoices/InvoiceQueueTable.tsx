import { AlertTriangle, CheckCircle2, FileText } from "lucide-react";
import type { InvoiceSummary } from "../../types/invoice";
import { EmptyState } from "../common/EmptyState";
import { DuplicateStatusBadge, InvoiceStatusBadge } from "./StatusBadge";

interface InvoiceQueueTableProps {
  invoices: InvoiceSummary[];
  loading: boolean;
  hasActiveFilters?: boolean;
  onClearFilters?: () => void;
  onUploadClick: () => void;
  onSelectInvoice: (invoiceId: string) => void;
}

function formatMoney(amount: number | null, currency: string): string {
  if (amount === null || amount === undefined) return "—";
  return `${currency} ${amount.toFixed(2)}`;
}

export function InvoiceQueueTable({
  invoices,
  loading,
  hasActiveFilters = false,
  onClearFilters,
  onUploadClick,
  onSelectInvoice,
}: InvoiceQueueTableProps) {
  if (loading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
        Loading invoices...
      </div>
    );
  }

  if (invoices.length === 0) {
    if (hasActiveFilters) {
      return (
        <EmptyState
          icon={<FileText className="h-6 w-6" />}
          title="No invoices match your current filters"
          description="Try clearing your search query or switching to a different status filter."
          action={
            onClearFilters ? (
              <button
                type="button"
                onClick={onClearFilters}
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Clear Filters
              </button>
            ) : undefined
          }
        />
      );
    }

    return (
      <EmptyState
        icon={<FileText className="h-6 w-6" />}
        title="No invoices processed yet"
        description="Upload a PDF or scanned invoice image to extract vendor details, line items, mathematical checks, and duplicate flags."
        action={
          <button
            type="button"
            onClick={onUploadClick}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            Upload First Invoice
          </button>
        }
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
          <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-4 py-3">Document / Vendor</th>
              <th className="px-4 py-3">Invoice #</th>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3 text-right">Total</th>
              <th className="px-4 py-3">Math Check</th>
              <th className="px-4 py-3">Duplicate</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 bg-white">
            {invoices.map((inv) => (
              <tr
                key={inv.id}
                tabIndex={0}
                onClick={() => onSelectInvoice(inv.id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectInvoice(inv.id);
                  }
                }}
                className="cursor-pointer transition-colors hover:bg-slate-50 focus:outline-none focus-visible:bg-indigo-50/60"
              >
                <td className="px-4 py-3.5">
                  <div className="font-medium text-slate-900">
                    {inv.vendor_name || "Unidentified Vendor"}
                  </div>
                  <div className="text-xs text-slate-500">{inv.original_filename}</div>
                </td>
                <td className="px-4 py-3.5 font-mono text-xs text-slate-700">
                  {inv.invoice_number || "—"}
                </td>
                <td className="px-4 py-3.5 text-slate-600">{inv.invoice_date || "—"}</td>
                <td className="px-4 py-3.5 text-right font-medium tabular-nums text-slate-900">
                  {formatMoney(inv.total_amount, inv.currency)}
                </td>
                <td className="px-4 py-3.5">
                  {inv.math_verified ? (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Verified
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Check Required
                    </span>
                  )}
                </td>
                <td className="px-4 py-3.5">
                  <DuplicateStatusBadge status={inv.duplicate_status} />
                </td>
                <td className="px-4 py-3.5">
                  <InvoiceStatusBadge status={inv.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
