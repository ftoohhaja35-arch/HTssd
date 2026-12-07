import { notFound } from "next/navigation";

import { isLocale } from "@/lib/i18n";
import { PlatformScreen } from "@/views/platform";

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <PlatformScreen locale={locale} />;
}