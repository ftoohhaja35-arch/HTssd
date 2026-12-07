"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Org = {
  name: string;
  name_en: string | null;
  country_code: string;
  default_locale: string;
  timezone: string;
  base_currency: string;
  brand_accent_color: string | null;
  status: string;
  slug: string;
};

export function SettingsScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [org, setOrg] = useState<Org | null>(null);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!tenant) return;
    api<Org>("/api/v1/core/organization/", { tenant, locale })
      .then(setOrg)
      .catch((err: Error) => setError(err.message));
  }, [tenant, locale]);

  async function uploadLogo(file: File | undefined) {
    if (!file || !tenant) return;
    const form = new FormData();
    form.set("file", file);
    form.set("category", "logo");
    setError("");
    try {
      await api("/api/v1/core/files/", { method: "POST", form, tenant, locale });
      const next = await api<Org>("/api/v1/core/organization/", { tenant, locale });
      setOrg(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant || !org) return;
    setError("");
    setSaved(false);
    try {
      const next = await api<Org>("/api/v1/core/organization/", {
        method: "PATCH",
        tenant,
        locale,
        body: {
          name: org.name,
          name_en: org.name_en,
          country_code: org.country_code,
          default_locale: org.default_locale,
          timezone: org.timezone,
          base_currency: org.base_currency,
          brand_accent_color: org.brand_accent_color,
        },
      });
      setOrg(next);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  if (!org) return <p className="text-muted">{error || t(locale, "loading")}</p>;
  return (
    <form className="space-y-4" onSubmit={save}>
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "settings")}</h1>
      <p className="text-sm text-muted">{t(locale, "identity")}</p>
      <ErrorNote message={error} />
      <Card className="grid gap-3">
        <Field label={t(locale, "name")}>
          <input className={inputClass} value={org.name} onChange={(event) => setOrg({ ...org, name: event.target.value })} />
        </Field>
        <Field label={t(locale, "nameEn")}>
          <input className={inputClass} value={org.name_en || ""} onChange={(event) => setOrg({ ...org, name_en: event.target.value })} />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t(locale, "country")}>
            <input className={inputClass} maxLength={2} value={org.country_code} onChange={(event) => setOrg({ ...org, country_code: event.target.value.toUpperCase() })} />
          </Field>
          <Field label={t(locale, "currency")}>
            <input className={inputClass} maxLength={3} value={org.base_currency} onChange={(event) => setOrg({ ...org, base_currency: event.target.value.toUpperCase() })} />
          </Field>
          <Field label={t(locale, "locale")}>
            <select className={inputClass} value={org.default_locale} onChange={(event) => setOrg({ ...org, default_locale: event.target.value })}>
              <option value="ar">العربية</option>
              <option value="en">English</option>
            </select>
          </Field>
          <Field label={t(locale, "timezone")}>
            <input className={inputClass} value={org.timezone} onChange={(event) => setOrg({ ...org, timezone: event.target.value })} />
          </Field>
        </div>
        <Field label={t(locale, "accent")}>
          <input className={inputClass} value={org.brand_accent_color || ""} placeholder="#0F766E" onChange={(event) => setOrg({ ...org, brand_accent_color: event.target.value })} />
        </Field>
        <p className="text-xs text-muted">
          {org.slug} · {org.status}
        </p>
        <Field label={locale === "ar" ? "شعار المؤسسة" : "Organization logo"}>
          <input
            className="block w-full text-sm"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={(event) => uploadLogo(event.target.files?.[0])}
          />
        </Field>
        <Button type="submit">{t(locale, "save")}</Button>
        {saved ? <p className="text-sm text-ok">{t(locale, "save")}</p> : null}
      </Card>
    </form>
  );
}
