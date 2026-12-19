import type { DuplicateStatus, InvoiceStatus } from "../../types/invoice";

const STATUS_STYLES: Record<InvoiceStatus, { label: string; className: string }> = {
  uploaded: { label: "Uploaded", className: "bg-slate-100 text-slate-700 border-slate-200" },
  extracted: { label: "Extracted", className: "bg-sky-50 text-sky-700 border-sky-200" },
  needs_review: { label: "Needs Review", className: "bg-amber-50 text-amber-800 border-amber-200" },
  verified: { label: "Verified", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  rejected: { label: "Rejected", className: "bg-rose-50 text-rose-700 border-rose-200" },
  extraction_failed: { label: "Extraction Failed", className: "bg-rose-50 text-rose-700 border-rose-200" },
};

const DUPLICATE_STYLES: Record<DuplicateStatus, { label: string; className: string }> = {
  not_checked: { label: "Unchecked", className: "bg-slate-100 text-slate-600 border-slate-200" },
  unique: { label: "Unique", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  potential_duplicate: { label: "Potential Duplicate", className: "bg-rose-50 text-rose-700 border-rose-200" },
  exact_file_duplicate: { label: "Exact File Duplicate", className: "bg-rose-50 text-rose-700 border-rose-200" },
};

export function InvoiceStatusBadge({ status }: { status: InvoiceStatus }) {
  const cfg = STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.className}`}>
      {cfg.label}
    </span>
  );
}

export function DuplicateStatusBadge({ status }: { status: DuplicateStatus }) {
  const cfg = DUPLICATE_STYLES[status];
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.className}`}>
      {cfg.label}
    </span>
  );
}
