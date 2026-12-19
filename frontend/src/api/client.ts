import type {
  AuditEvent,
  HealthResponse,
  InvoiceDetail,
  InvoiceSummary,
  InvoiceUpdateRequest,
} from "../types/invoice";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // keep fallback message
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>("/api/health");
  },

  listInvoices(): Promise<InvoiceSummary[]> {
    return requestJson<InvoiceSummary[]>("/api/invoices");
  },

  getInvoice(invoiceId: string): Promise<InvoiceDetail> {
    return requestJson<InvoiceDetail>(`/api/invoices/${encodeURIComponent(invoiceId)}`);
  },

  uploadInvoice(file: File): Promise<InvoiceDetail> {
    const formData = new FormData();
    formData.append("file", file);
    return requestJson<InvoiceDetail>("/api/invoices/upload", {
      method: "POST",
      body: formData,
    });
  },

  updateInvoice(invoiceId: string, payload: InvoiceUpdateRequest): Promise<InvoiceDetail> {
    return requestJson<InvoiceDetail>(`/api/invoices/${encodeURIComponent(invoiceId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  reExtractInvoice(invoiceId: string): Promise<InvoiceDetail> {
    return requestJson<InvoiceDetail>(`/api/invoices/${encodeURIComponent(invoiceId)}/re-extract`, {
      method: "POST",
    });
  },

  getAuditEvents(invoiceId: string): Promise<AuditEvent[]> {
    return requestJson<AuditEvent[]>(`/api/invoices/${encodeURIComponent(invoiceId)}/audit`);
  },

  getDocumentUrl(invoiceId: string): string {
    return `${API_BASE}/api/invoices/${encodeURIComponent(invoiceId)}/document`;
  },
};
