import { useState } from "react";
import { AlertTriangle, CheckCircle2, FileWarning, Layers, Search } from "lucide-react";
import type { InvoiceSummary } from "../types/invoice";
import { InvoiceQueueTable } from "../components/invoices/InvoiceQueueTable";

interface QueuePageProps {
  invoices: InvoiceSummary[];
  loading: boolean;
  mode: "queue" | "history";
  onUploadClick: () => void;
  onSelectInvoice: (invoiceId: string) => void;
}

type FilterOption = "all" | "needs_review" | "duplicates" | "verified" | "failed_or_rejected";

export function QueuePage({
  invoices,
  loading,
  mode,
  onUploadClick,
  onSelectInvoice,
}: QueuePageProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [filter, setFilter] = useState<FilterOption>("all");

  const needsReviewCount = invoices.filter((i) => i.review_required).length;
  const verifiedCount = invoices.filter((i) => i.status === "verified").length;
  const duplicateCount = invoices.filter(
    (i) => i.duplicate_status === "potential_duplicate" || i.duplicate_status === "exact_file_duplicate"
  ).length;

  const baseInvoices =
    mode === "queue" ? invoices.filter((i) => i.status !== "verified") : invoices;

  const normalizedQuery = searchQuery.trim().toLowerCase();

  const displayedInvoices = baseInvoices.filter((inv) => {
    if (filter === "needs_review" && !inv.review_required) return false;
    if (
      filter === "duplicates" &&
      inv.duplicate_status !== "potential_duplicate" &&
      inv.duplicate_status !== "exact_file_duplicate"
    ) {
      return false;
    }
    if (filter === "verified" && inv.status !== "verified") return false;
    if (
      filter === "failed_or_rejected" &&
      inv.status !== "extraction_failed" &&
      inv.status !== "rejected"
    ) {
      return false;
    }

    if (!normalizedQuery) return true;
    const vendor = (inv.vendor_name ?? "").toLowerCase();
    const invNum = (inv.invoice_number ?? "").toLowerCase();
    const filename = inv.original_filename.toLowerCase();
    return (
      vendor.includes(normalizedQuery) ||
      invNum.includes(normalizedQuery) ||
      filename.includes(normalizedQuery)
    );
  });

  const filterButtons: { id: FilterOption; label: string }[] = [
    { id: "all", label: "All" },
    { id: "needs_review", label: "Needs Review" },
    { id: "duplicates", label: "Duplicates" },
    ...(mode === "history" ? [{ id: "verified" as const, label: "Verified" }] : []),
    { id: "failed_or_rejected", label: "Failed / Rejected" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Invoices</span>
            <Layers className="h-4 w-4 text-slate-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-slate-900">{invoices.length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Needs Human Review</span>
            <AlertTriangle className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-amber-700">{needsReviewCount}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Verified</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-emerald-700">{verifiedCount}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Duplicate Alerts</span>
            <FileWarning className="h-4 w-4 text-rose-500" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-rose-700">{duplicateCount}</div>
        </div>
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search vendor, invoice #, or file..."
            className="w-full rounded-lg border border-slate-200 py-1.5 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {filterButtons.map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => setFilter(btn.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                filter === btn.id
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
            >
              {btn.label}
            </button>
          ))}
        </div>
      </div>

      <InvoiceQueueTable
        invoices={displayedInvoices}
        loading={loading}
        hasActiveFilters={normalizedQuery.length > 0 || filter !== "all" || (mode === "queue" && invoices.length > 0)}
        onClearFilters={() => {
          setSearchQuery("");
          setFilter("all");
        }}
        onUploadClick={onUploadClick}
        onSelectInvoice={onSelectInvoice}
      />
    </div>
  );
}
