import { notFound } from "next/navigation";

import { isLocale } from "@/lib/i18n";
import { MembersScreen } from "@/views/members";

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <MembersScreen locale={locale} />;
}
