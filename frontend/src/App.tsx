import { useCallback, useEffect, useState } from "react";
import { apiClient } from "./api/client";
import { Sidebar, type NavTab } from "./components/layout/Sidebar";
import { TopBar } from "./components/layout/TopBar";
import { QueuePage } from "./pages/QueuePage";
import { UploadPage } from "./pages/UploadPage";
import type { HealthResponse, InvoiceDetail, InvoiceSummary } from "./types/invoice";

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("queue");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [invoices, setInvoices] = useState<InvoiceSummary[]>([]);
  const [loadingInvoices, setLoadingInvoices] = useState(true);
  const [selectedInvoice, setSelectedInvoice] = useState<InvoiceDetail | null>(null);

  const loadData = useCallback(async () => {
    setLoadingInvoices(true);
    try {
      const [h, list] = await Promise.all([apiClient.getHealth(), apiClient.listInvoices()]);
      setHealth(h);
      setHealthError(null);
      setInvoices(list);
    } catch (err) {
      setHealthError(err instanceof Error ? err.message : "Backend unavailable");
    } finally {
      setLoadingInvoices(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSelectInvoice = async (invoiceId: string) => {
    try {
      const detail = await apiClient.getInvoice(invoiceId);
      setSelectedInvoice(detail);
      setActiveTab("upload");
    } catch {
      // keep current state if detail fetch fails
    }
  };

  const handleInvoiceLoaded = (invoice: InvoiceDetail) => {
    setSelectedInvoice(invoice);
    void loadData();
  };

  const reviewCount = invoices.filter((i) => i.review_required).length;

  const headerMeta: Record<NavTab, { title: string; subtitle: string }> = {
    queue: {
      title: "Accounts Payable Review Queue",
      subtitle: "Invoices awaiting verification, math reconciliation, or duplicate resolution.",
    },
    upload: {
      title: "Upload & Verify Invoice",
      subtitle: "Submit PDF or scanned image invoices for AI extraction and deterministic checks.",
    },
    history: {
      title: "Invoice Processing History",
      subtitle: "Complete audit log of uploaded, reviewed, and verified municipal invoices.",
    },
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 lg:flex-row">
      <Sidebar activeTab={activeTab} onSelectTab={setActiveTab} reviewCount={reviewCount} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title={headerMeta[activeTab].title}
          subtitle={headerMeta[activeTab].subtitle}
          health={health}
          healthError={healthError}
        />
        <main className="mx-auto w-full max-w-7xl flex-1 p-6">
          {activeTab === "upload" ? (
            <UploadPage
              selectedInvoice={selectedInvoice}
              onInvoiceLoaded={handleInvoiceLoaded}
              onSelectInvoice={handleSelectInvoice}
            />
          ) : (
            <QueuePage
              invoices={invoices}
              loading={loadingInvoices}
              mode={activeTab}
              onUploadClick={() => setActiveTab("upload")}
              onSelectInvoice={handleSelectInvoice}
            />
          )}
        </main>
      </div>
    </div>
  );
}
