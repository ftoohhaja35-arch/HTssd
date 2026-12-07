import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { RegisterSW } from "@/components/RegisterSW";
import { isLocale } from "@/lib/i18n";

export function generateStaticParams() {
  return [{ locale: "ar" }, { locale: "en" }];
}

export default async function LocaleLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <>
      <RegisterSW />
      {children}
    </>
  );
}
