import { Clock } from "lucide-react";
import type { AuditEvent } from "../../types/invoice";

interface AuditHistoryListProps {
  events: AuditEvent[];
  loading: boolean;
}

export function AuditHistoryList({ events, loading }: AuditHistoryListProps) {
  return (
    <div className="space-y-2">
      <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
        <Clock className="h-3.5 w-3.5" />
        Audit Trail ({events.length})
      </h3>

      {loading ? (
        <p className="text-xs text-slate-500">Loading audit events...</p>
      ) : events.length === 0 ? (
        <p className="text-xs text-slate-500">No audit events recorded yet.</p>
      ) : (
        <ul className="space-y-1.5">
          {events.map((ev) => (
            <li
              key={ev.id}
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
            >
              <div>
                <span className="font-semibold text-slate-900">{ev.event_type}</span>
                <span className="ml-2 text-slate-500">by {ev.actor}</span>
              </div>
              <span className="text-[11px] text-slate-400">
                {new Date(ev.created_at).toLocaleString()}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
