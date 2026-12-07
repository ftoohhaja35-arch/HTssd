import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { Shell } from "@/components/Shell";
import { isLocale } from "@/lib/i18n";

export default async function AppLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <Shell locale={locale}>{children}</Shell>;
}
