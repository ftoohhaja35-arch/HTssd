import type { Locale } from "@/lib/i18n";

const tag = (locale: Locale) => (locale === "ar" ? "ar-SD-u-nu-latn" : "en");

function asNumber(value: string | number): number {
  if (typeof value === "number") return value;
  return Number(String(value).replace(/,/g, "").trim());
}

export function formatCount(value: number, locale: Locale): string {
  return new Intl.NumberFormat(tag(locale), { maximumFractionDigits: 0 }).format(value);
}

export function formatMoney(value: string | number, locale: Locale): string {
  const amount = asNumber(value);
  if (!Number.isFinite(amount)) return String(value);
  return new Intl.NumberFormat(tag(locale), {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount);
}
