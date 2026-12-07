"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Person = { id: string; code: string; full_name: string; locality_name: string; consent_obtained: boolean };

export function BeneficiariesScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [rows, setRows] = useState<Person[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ code: "", full_name: "", locality_name: "", consent_obtained: true, consent_date: "" });

  function load(q = query) {
    if (!tenant) return;
    api<{ results: Person[] }>(`/api/v1/manage/beneficiaries/?q=${encodeURIComponent(q)}`, { tenant, locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }
  useEffect(() => { load(""); }, [tenant, locale]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      await api("/api/v1/manage/beneficiaries/", { method: "POST", tenant, locale, body: form });
      setForm({ code: "", full_name: "", locality_name: "", consent_obtained: true, consent_date: "" });
      load("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "beneficiaries")}</h1>
      <ErrorNote message={error} />
      <input className={inputClass} placeholder={locale === "ar" ? "بحث بالرمز أو الاسم" : "Search by code or name"} value={query} onChange={(event) => { setQuery(event.target.value); load(event.target.value); }} />
      <Card>
        <form className="grid gap-3" onSubmit={create}>
          <Field label={t(locale, "code")}><input className={inputClass} required value={form.code} onChange={(event) => setForm({ ...form, code: event.target.value })} /></Field>
          <Field label={t(locale, "fullName")}><input className={inputClass} required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></Field>
          <Field label={locale === "ar" ? "المحلية" : "Locality"}><input className={inputClass} value={form.locality_name} onChange={(event) => setForm({ ...form, locality_name: event.target.value })} /></Field>
          <Field label={locale === "ar" ? "تاريخ الموافقة" : "Consent date"}><input className={inputClass} type="date" required={form.consent_obtained} value={form.consent_date} onChange={(event) => setForm({ ...form, consent_date: event.target.value })} /></Field>
          <Button type="submit">{t(locale, "save")}</Button>
        </form>
      </Card>
      {rows.map((row) => (
        <Card key={row.id}>
          <p className="font-semibold"><bdi>{row.code}</bdi> · {row.full_name}</p>
          <p className="text-sm text-muted">{row.locality_name} · {row.consent_obtained ? (locale === "ar" ? "موافقة موثقة" : "Consent on file") : ""}</p>
        </Card>
      ))}
    </div>
  );
}
