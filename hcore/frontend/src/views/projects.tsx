"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass, Num } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Project = { id: string; code: string; name: string; status: string; start_date: string | null; end_date: string | null };

export function ProjectsScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [rows, setRows] = useState<Project[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ code: "", name: "", start_date: "", end_date: "" });

  function load() {
    if (!tenant) return;
    api<{ results: Project[] }>("/api/v1/manage/projects/", { tenant, locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }
  useEffect(load, [tenant, locale]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      await api("/api/v1/manage/projects/", {
        method: "POST",
        tenant,
        locale,
        body: { ...form, status: "active", start_date: form.start_date || null, end_date: form.end_date || null },
      });
      setForm({ code: "", name: "", start_date: "", end_date: "" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "projects")}</h1>
      <ErrorNote message={error} />
      <Card>
        <form className="grid gap-3 md:grid-cols-2" onSubmit={create}>
          <Field label={t(locale, "code")}><input className={inputClass} required value={form.code} onChange={(event) => setForm({ ...form, code: event.target.value })} /></Field>
          <Field label={t(locale, "name")}><input className={inputClass} required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>
          <Field label={locale === "ar" ? "البداية" : "Start"}><input className={inputClass} type="date" value={form.start_date} onChange={(event) => setForm({ ...form, start_date: event.target.value })} /></Field>
          <Field label={locale === "ar" ? "النهاية" : "End"}><input className={inputClass} type="date" value={form.end_date} onChange={(event) => setForm({ ...form, end_date: event.target.value })} /></Field>
          <Button type="submit">{t(locale, "newProject")}</Button>
        </form>
      </Card>
      {rows.map((row) => (
        <Link key={row.id} href={`/${locale}/app/projects/${row.id}`} className="block">
          <Card className="flex items-center justify-between gap-3">
            <div>
              <p className="font-semibold"><bdi>{row.code}</bdi> · {row.name}</p>
              <p className="text-xs text-muted"><Num>{row.start_date || "—"} → {row.end_date || "—"}</Num></p>
            </div>
            <span className="text-sm text-teal">{row.status}</span>
          </Card>
        </Link>
      ))}
    </div>
  );
}
