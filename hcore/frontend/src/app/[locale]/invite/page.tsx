import { notFound } from "next/navigation";
import { Suspense } from "react";

import { isLocale } from "@/lib/i18n";
import { InviteScreen } from "@/views/invite";

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <Suspense>
      <InviteScreen locale={locale} />
    </Suspense>
  );
}
