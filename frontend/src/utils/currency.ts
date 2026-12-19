export const DEFAULT_CURRENCY = "INR";

/**
 * Format a monetary value without converting currencies.
 * INR values use Indian digit grouping (e.g. ₹1,00,000.00).
 */
export function formatMoney(
  amount: number | null | undefined,
  currency: string | null | undefined = DEFAULT_CURRENCY
): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return "—";
  }

  const code = (currency || DEFAULT_CURRENCY).trim().toUpperCase();
  const locale = code === "INR" ? "en-IN" : "en-US";

  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency: code,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `${code} ${amount.toFixed(2)}`;
  }
}
