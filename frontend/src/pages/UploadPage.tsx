import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, FileText } from "lucide-react";
import { apiClient } from "../api/client";
import type { AuditEvent, InvoiceDetail, InvoiceUpdateRequest } from "../types/invoice";
import { InvoiceEditorPanel } from "../components/invoices/InvoiceEditorPanel";
import { UploadDropzone } from "../components/invoices/UploadDropzone";

interface UploadPageProps {
  selectedInvoice: InvoiceDetail | null;
  onInvoiceLoaded: (invoice: InvoiceDetail) => void;
  onSelectInvoice: (invoiceId: string) => void;
}

export function UploadPage({ selectedInvoice, onInvoiceLoaded, onSelectInvoice }: UploadPageProps) {
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reExtracting, setReExtracting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [loadingAudit, setLoadingAudit] = useState(false);

  const loadAudit = useCallback(async (invoiceId: string) => {
    setLoadingAudit(true);
    try {
      const events = await apiClient.getAuditEvents(invoiceId);
      setAuditEvents(events);
    } catch {
      setAuditEvents([]);
    } finally {
      setLoadingAudit(false);
    }
  }, []);

  useEffect(() => {
    if (selectedInvoice?.id) {
      void loadAudit(selectedInvoice.id);
    } else {
      setAuditEvents([]);
    }
  }, [selectedInvoice?.id, loadAudit]);

  const handleFile = async (file: File) => {
    setUploading(true);
    setError(null);
    setStatusMessage(null);
    try {
      const created = await apiClient.uploadInvoice(file);
      onInvoiceLoaded(created);
      await loadAudit(created.id);
      setStatusMessage("Invoice uploaded and verified.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (payload: InvoiceUpdateRequest) => {
    if (!selectedInvoice) return;
    setSaving(true);
    setError(null);
    setStatusMessage(null);
    try {
      const updated = await apiClient.updateInvoice(selectedInvoice.id, payload);
      onInvoiceLoaded(updated);
      await loadAudit(updated.id);
      setStatusMessage(`Changes saved — status is now "${updated.status.replace("_", " ")}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save invoice changes.");
    } finally {
      setSaving(false);
    }
  };

  const handleReExtract = async () => {
    if (!selectedInvoice) return;
    setReExtracting(true);
    setError(null);
    setStatusMessage(null);
    try {
      const updated = await apiClient.reExtractInvoice(selectedInvoice.id);
      onInvoiceLoaded(updated);
      await loadAudit(updated.id);
      setStatusMessage("AI re-extraction and deterministic verification completed.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-extraction failed.");
    } finally {
      setReExtracting(false);
    }
  };

  return (
    <div className="space-y-6">
      <UploadDropzone uploading={uploading} onFileSelected={handleFile} />

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {statusMessage ? (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      ) : null}

      {selectedInvoice ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <FileText className="h-4 w-4 text-slate-500" />
                Document Preview
              </div>
              <span className="text-xs text-slate-500">{selectedInvoice.original_filename}</span>
            </div>
            {selectedInvoice.mime_type === "application/pdf" ? (
              <iframe
                title="Invoice PDF Preview"
                src={apiClient.getDocumentUrl(selectedInvoice.id)}
                className="h-[640px] w-full rounded-lg border border-slate-200 bg-slate-50"
              />
            ) : (
              <img
                src={apiClient.getDocumentUrl(selectedInvoice.id)}
                alt={selectedInvoice.original_filename}
                className="max-h-[640px] w-full rounded-lg border border-slate-200 bg-slate-50 object-contain"
              />
            )}
          </div>

          <InvoiceEditorPanel
            invoice={selectedInvoice}
            auditEvents={auditEvents}
            loadingAudit={loadingAudit}
            saving={saving}
            reExtracting={reExtracting}
            onSave={handleSave}
            onReExtract={handleReExtract}
            onInspectDuplicate={onSelectInvoice}
          />
        </div>
      ) : null}
    </div>
  );
}
