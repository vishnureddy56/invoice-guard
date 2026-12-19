export const DEFAULT_CURRENCY = "INR";

export const COMMON_CURRENCIES = [
  "INR",
  "USD",
  "EUR",
  "GBP",
  "AUD",
  "CAD",
  "SGD",
  "JPY",
  "AED",
  "CHF",
  "NZD",
  "CNY",
  "SAR",
  "HKD",
  "ZAR",
] as const;

/**
 * Format a monetary value without converting currencies.
 * INR values use Indian digit grouping (e.g. ₹1,00,000.00).
 * When currency is null/unknown, show the plain numeric value without implying INR.
 */
export function formatMoney(
  amount: number | null | undefined,
  currency: string | null | undefined
): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return "—";
  }

  const trimmed = (currency ?? "").trim().toUpperCase();
  if (!trimmed) {
    return amount.toFixed(2);
  }

  const locale = trimmed === "INR" ? "en-IN" : "en-US";
  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency: trimmed,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `${trimmed} ${amount.toFixed(2)}`;
  }
}
