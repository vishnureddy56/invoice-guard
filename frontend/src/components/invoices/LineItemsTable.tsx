import { Plus, Trash2 } from "lucide-react";
import type { ExtractedLineItem } from "../../types/invoice";
import { COMMON_CURRENCIES, DEFAULT_CURRENCY, formatMoney } from "../../utils/currency";
import { ConfidenceIndicator } from "./ConfidenceIndicator";

interface LineItemsTableProps {
  items: ExtractedLineItem[];
  currency?: string | null;
  onChange: (items: ExtractedLineItem[]) => void;
}

function toNumberOrNull(raw: string): number | null {
  if (raw.trim() === "") return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

export function LineItemsTable({
  items,
  currency = DEFAULT_CURRENCY,
  onChange,
}: LineItemsTableProps) {
  const headerCurrency = (currency ?? "").trim().toUpperCase();

  const updateRow = (index: number, patch: Partial<ExtractedLineItem>) => {
    const next = items.map((item, idx) => (idx === index ? { ...item, ...patch } : item));
    onChange(next);
  };

  const addRow = () => {
    onChange([
      ...items,
      {
        description: "",
        quantity: 1,
        unit_price: 0,
        tax_rate: null,
        line_total: 0,
        currency: null,
        confidence: 1,
      },
    ]);
  };

  const removeRow = (index: number) => {
    onChange(items.filter((_, idx) => idx !== index));
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Line Items ({items.length})
        </h3>
        <button
          type="button"
          onClick={addRow}
          className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Plus className="h-3.5 w-3.5" />
          Add Line
        </button>
      </div>

      {items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-4 text-center text-xs text-slate-500">
          No line items extracted. Click "Add Line" to enter line items manually.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold text-slate-500">
              <tr>
                <th className="px-2.5 py-2">Description</th>
                <th className="w-20 px-2 py-2">Curr</th>
                <th className="w-16 px-2 py-2 text-right">Qty</th>
                <th className="w-24 px-2 py-2 text-right">Unit Price</th>
                <th className="w-28 px-2 py-2 text-right">Line Total</th>
                <th className="w-9 px-2 py-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 bg-white">
              {items.map((item, idx) => {
                const lineCurr = (item.currency ?? "").trim().toUpperCase();
                const displayCurr = lineCurr || headerCurrency || null;
                const currencyMismatch = Boolean(lineCurr && headerCurrency && lineCurr !== headerCurrency);

                const expectedTotal =
                  item.quantity !== null && item.unit_price !== null
                    ? Number((item.quantity * item.unit_price).toFixed(2))
                    : null;
                const hasMismatch =
                  expectedTotal !== null &&
                  item.line_total !== null &&
                  Math.abs(expectedTotal - item.line_total) > 0.02;

                const rowOptions: string[] = [...COMMON_CURRENCIES];
                if (lineCurr && !rowOptions.includes(lineCurr)) {
                  rowOptions.push(lineCurr);
                }

                return (
                  <tr
                    key={idx}
                    className={
                      currencyMismatch
                        ? "bg-rose-50/60"
                        : hasMismatch
                          ? "bg-amber-50/60"
                          : undefined
                    }
                  >
                    <td className="px-2 py-1.5 align-top">
                      <input
                        type="text"
                        aria-label={`Line ${idx + 1} description`}
                        value={item.description ?? ""}
                        onChange={(e) => updateRow(idx, { description: e.target.value })}
                        placeholder="Item description"
                        className="w-full rounded border border-slate-200 px-2 py-1 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
                      />
                      {item.confidence > 0 && item.confidence < 1 ? (
                        <div className="mt-1">
                          <ConfidenceIndicator score={item.confidence} />
                        </div>
                      ) : null}
                    </td>
                    <td className="px-2 py-1.5 align-top">
                      <select
                        aria-label={`Line ${idx + 1} currency`}
                        value={lineCurr}
                        onChange={(e) => updateRow(idx, { currency: e.target.value || null })}
                        className={`w-full rounded border px-1.5 py-1 text-[11px] font-medium focus:border-indigo-500 focus:outline-none ${
                          currencyMismatch
                            ? "border-rose-400 bg-white text-rose-700"
                            : "border-slate-200 bg-white text-slate-700"
                        }`}
                      >
                        <option value="">{headerCurrency || "—"}</option>
                        {rowOptions.map((code) => (
                          <option key={code} value={code}>
                            {code}
                          </option>
                        ))}
                      </select>
                      {currencyMismatch ? (
                        <div className="mt-1 text-[10px] font-semibold text-rose-700">
                          Differs
                        </div>
                      ) : null}
                    </td>
                    <td className="px-2 py-1.5 align-top">
                      <input
                        type="number"
                        aria-label={`Line ${idx + 1} quantity`}
                        step="any"
                        value={item.quantity ?? ""}
                        onChange={(e) => updateRow(idx, { quantity: toNumberOrNull(e.target.value) })}
                        className="w-full rounded border border-slate-200 px-2 py-1 text-right text-xs tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none"
                      />
                    </td>
                    <td className="px-2 py-1.5 align-top">
                      <input
                        type="number"
                        aria-label={`Line ${idx + 1} unit price`}
                        step="0.01"
                        value={item.unit_price ?? ""}
                        onChange={(e) => updateRow(idx, { unit_price: toNumberOrNull(e.target.value) })}
                        className="w-full rounded border border-slate-200 px-2 py-1 text-right text-xs tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none"
                      />
                    </td>
                    <td className="px-2 py-1.5 align-top">
                      <input
                        type="number"
                        aria-label={`Line ${idx + 1} line total`}
                        step="0.01"
                        value={item.line_total ?? ""}
                        onChange={(e) => updateRow(idx, { line_total: toNumberOrNull(e.target.value) })}
                        className={`w-full rounded border px-2 py-1 text-right text-xs tabular-nums text-slate-900 focus:border-indigo-500 focus:outline-none ${
                          hasMismatch ? "border-amber-400 bg-white" : "border-slate-200"
                        }`}
                      />
                      {hasMismatch && expectedTotal !== null ? (
                        <div className="mt-1 text-right text-[10px] font-medium tabular-nums text-amber-800">
                          Calc: {formatMoney(expectedTotal, displayCurr)}
                        </div>
                      ) : item.line_total !== null ? (
                        <div className="mt-1 text-right text-[10px] tabular-nums text-slate-500">
                          {formatMoney(item.line_total, displayCurr)}
                        </div>
                      ) : null}
                    </td>
                    <td className="px-2 py-1.5 text-center align-top">
                      <button
                        type="button"
                        aria-label={`Remove line ${idx + 1}`}
                        onClick={() => removeRow(idx)}
                        title="Remove line item"
                        className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
