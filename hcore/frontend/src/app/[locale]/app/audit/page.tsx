import { notFound } from "next/navigation";

import { isLocale } from "@/lib/i18n";
import { AuditScreen } from "@/views/audit";

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <AuditScreen locale={locale} />;
}
