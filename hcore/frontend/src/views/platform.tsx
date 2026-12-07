"use client";

import { useEffect, useState } from "react";

import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Row = { id: string; slug: string; name: string; status: string; subscription: { plan_name: string; ends_on: string | null } | null };
type Created = { setup_token: string | null; slug: string };

export function PlatformScreen({ locale }: { locale: Locale }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState("");
  const [token, setToken] = useState("");
  const [form, setForm] = useState({ slug: "", name: "", owner_email: "", owner_full_name: "", plan_code: "pilot" });
  const [confirm, setConfirm] = useState<Record<string, string>>({});

  function load() {
    api<{ results: Row[] }>("/api/v1/platform/tenants/", { locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }

  useEffect(load, [locale]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const created = await api<Created>("/api/v1/platform/tenants/", { method: "POST", locale, body: form });
      if (created.setup_token) {
        setToken(`${window.location.origin}/${locale}/invite?token=${encodeURIComponent(created.setup_token)}`);
      }
      setForm({ slug: "", name: "", owner_email: "", owner_full_name: "", plan_code: "pilot" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function suspend(row: Row) {
    setError("");
    try {
      await api(`/api/v1/platform/tenants/${row.id}/`, {
        method: "PATCH",
        locale,
        body: { status: "suspended", confirm_slug: confirm[row.id] || "" },
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "platform")}</h1>
      <p className="text-sm text-muted">{t(locale, "hmanageNote")}</p>
      <ErrorNote message={error} />
      <Card>
        <h2 className="mb-3 font-semibold text-navy">{t(locale, "newOrg")}</h2>
        <form className="grid gap-3" onSubmit={create}>
          <Field label={t(locale, "name")}>
            <input className={inputClass} required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
          </Field>
          <Field label={t(locale, "slug")}>
            <input className={inputClass} required value={form.slug} onChange={(event) => setForm({ ...form, slug: event.target.value })} />
          </Field>
          <Field label={t(locale, "ownerEmail")}>
            <input className={inputClass} type="email" required value={form.owner_email} onChange={(event) => setForm({ ...form, owner_email: event.target.value })} />
          </Field>
          <Field label={t(locale, "ownerName")}>
            <input className={inputClass} required value={form.owner_full_name} onChange={(event) => setForm({ ...form, owner_full_name: event.target.value })} />
          </Field>
          <Button type="submit">{t(locale, "create")}</Button>
        </form>
        {token ? <p className="mt-3 break-all text-sm">{t(locale, "copyLink")} <bdi>{token}</bdi></p> : null}
      </Card>
      {rows.map((row) => (
        <Card key={row.id} className="space-y-2">
          <div className="flex flex-wrap justify-between gap-2">
            <p className="font-semibold"><bdi>{row.name}</bdi></p>
            <p className="text-sm text-muted">{row.slug} · {row.status} · {row.subscription?.plan_name}</p>
          </div>
          {row.status !== "suspended" ? (
            <div className="flex flex-wrap gap-2">
              <input
                className={inputClass + " max-w-xs"}
                placeholder={t(locale, "confirmSlug")}
                value={confirm[row.id] || ""}
                onChange={(event) => setConfirm({ ...confirm, [row.id]: event.target.value })}
              />
              <Button tone="danger" onClick={() => suspend(row)}>{t(locale, "suspend")}</Button>
            </div>
          ) : null}
        </Card>
      ))}
    </div>
  );
}
