import { FileCheck2, History, ShieldCheck, UploadCloud } from "lucide-react";

export type NavTab = "queue" | "upload" | "history";

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  reviewCount: number;
}

export function Sidebar({ activeTab, onSelectTab, reviewCount }: SidebarProps) {
  const navItems: { id: NavTab; label: string; icon: typeof FileCheck2; badge?: number }[] = [
    { id: "queue", label: "Review Queue", icon: FileCheck2, badge: reviewCount > 0 ? reviewCount : undefined },
    { id: "upload", label: "Upload Invoice", icon: UploadCloud },
    { id: "history", label: "Invoice History", icon: History },
  ];

  return (
    <aside className="flex w-full flex-col border-b border-slate-200 bg-slate-900 text-slate-100 lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r">
      <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/20 text-indigo-400 ring-1 ring-indigo-400/30">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm font-semibold tracking-tight text-white">InvoiceGuard</div>
          <div className="text-xs text-slate-400">City Council AP Ops</div>
        </div>
      </div>

      <nav className="flex flex-row gap-1 overflow-x-auto p-3 lg:flex-col">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activeTab === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectTab(item.id)}
              className={`flex items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors whitespace-nowrap ${
                isActive
                  ? "bg-slate-800 text-white"
                  : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                {item.label}
              </span>
              {item.badge !== undefined ? (
                <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-xs font-semibold text-amber-300">
                  {item.badge}
                </span>
              ) : null}
            </button>
          );
        })}
      </nav>

      <div className="mt-auto hidden border-t border-slate-800 p-4 text-xs text-slate-400 lg:block">
        <div className="font-medium text-slate-300">Human-in-the-Loop Policy</div>
        <p className="mt-1 leading-relaxed">
          AI extraction is advisory only. Payments are never auto-authorized.
        </p>
      </div>
    </aside>
  );
}
