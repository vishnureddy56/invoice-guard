import { AlertCircle, CheckCircle2, Cpu } from "lucide-react";
import type { HealthResponse } from "../../types/invoice";

interface TopBarProps {
  title: string;
  subtitle: string;
  health: HealthResponse | null;
  healthError: string | null;
}

export function TopBar({ title, subtitle, health, healthError }: TopBarProps) {
  return (
    <header className="flex flex-col gap-3 border-b border-slate-200 bg-white px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
        <p className="text-sm text-slate-500">{subtitle}</p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {healthError ? (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-3 py-1 text-xs font-medium text-rose-700">
            <AlertCircle className="h-3.5 w-3.5" />
            API Disconnected
          </span>
        ) : health ? (
          <>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              API Connected
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                health.gemini_configured
                  ? "border-indigo-200 bg-indigo-50 text-indigo-700"
                  : "border-amber-200 bg-amber-50 text-amber-700"
              }`}
            >
              <Cpu className="h-3.5 w-3.5" />
              {health.gemini_configured ? `Model: ${health.gemini_model}` : "Gemini Key Not Set"}
            </span>
          </>
        ) : (
          <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            Checking API...
          </span>
        )}
      </div>
    </header>
  );
}
