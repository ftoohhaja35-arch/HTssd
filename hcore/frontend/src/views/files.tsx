"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote } from "@/components/ui";
import { api, apiBase, loadSession } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type FileRow = { id: string; original_name: string; mime_type: string; size_bytes: number; category: string };

export function FilesScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [rows, setRows] = useState<FileRow[]>([]);
  const [error, setError] = useState("");

  function load() {
    if (!tenant) return;
    api<{ results: FileRow[] }>("/api/v1/core/files/", { tenant, locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }

  useEffect(load, [tenant, locale]);

  async function upload(file: File | undefined) {
    if (!file || !tenant) return;
    const form = new FormData();
    form.set("file", file);
    form.set("category", file.type.startsWith("image/") ? "photo" : "report");
    setError("");
    try {
      await api("/api/v1/core/files/", { method: "POST", form, tenant, locale });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function download(row: FileRow) {
    if (!tenant) return;
    const session = loadSession();
    const response = await fetch(`${apiBase()}/api/v1/core/files/${row.id}/download/`, {
      headers: { Authorization: `Bearer ${session?.access || ""}`, "X-Tenant-ID": tenant },
    });
    if (!response.ok) {
      setError(t(locale, "offline"));
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = row.original_name;
    link.click();
    URL.revokeObjectURL(url);
  }

  async function remove(row: FileRow) {
    if (!tenant) return;
    await api(`/api/v1/core/files/${row.id}/`, { method: "DELETE", tenant, locale });
    load();
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "files")}</h1>
      <ErrorNote message={error} />
      <Card>
        <label className="block text-sm font-semibold text-navy">
          {t(locale, "upload")}
          <input
            className="mt-2 block w-full text-sm"
            type="file"
            accept="application/pdf,image/jpeg,image/png,image/webp,text/csv,.xlsx,.docx"
            onChange={(event) => upload(event.target.files?.[0])}
          />
        </label>
        <p className="mt-2 text-xs text-muted">PDF, JPEG, PNG, WebP, CSV, XLSX, DOCX · 10 MB</p>
      </Card>
      {rows.length === 0 ? <p className="text-muted">{t(locale, "empty")}</p> : null}
      {rows.map((row) => (
        <Card key={row.id} className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="font-semibold"><bdi>{row.original_name}</bdi></p>
            <p className="text-xs text-muted">{row.category} · {(row.size_bytes / 1024).toFixed(1)} KB</p>
          </div>
          <div className="flex gap-2">
            <Button tone="ghost" onClick={() => download(row)}>{t(locale, "download")}</Button>
            <Button tone="danger" onClick={() => remove(row)}>{t(locale, "remove")}</Button>
          </div>
        </Card>
      ))}
    </div>
  );
}
