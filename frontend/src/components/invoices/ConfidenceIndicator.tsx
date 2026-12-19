interface ConfidenceIndicatorProps {
  score?: number;
}

export function ConfidenceIndicator({ score }: ConfidenceIndicatorProps) {
  if (score === undefined || score === null) {
    return null;
  }

  const pct = Math.round(score * 100);
  let style = "border-emerald-200 bg-emerald-50 text-emerald-700";
  if (pct < 80) {
    style = "border-amber-200 bg-amber-50 text-amber-800";
  }
  if (pct < 50) {
    style = "border-rose-200 bg-rose-50 text-rose-700";
  }

  return (
    <span className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium ${style}`}>
      {pct}% conf
    </span>
  );
}
