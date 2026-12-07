"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Note = { id: string; title: string; body: string; read_at: string | null; created_at: string };

export function NotificationsScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [rows, setRows] = useState<Note[]>([]);
  const [error, setError] = useState("");

  function load() {
    if (!tenant) return;
    api<{ results: Note[] }>("/api/v1/core/notifications/", { tenant, locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }

  useEffect(() => {
    load();
    if (!tenant) return;
    const timer = window.setInterval(load, 60000);
    return () => window.clearInterval(timer);
  }, [tenant, locale]);

  async function mark(id: string) {
    if (!tenant) return;
    await api(`/api/v1/core/notifications/${id}/`, { method: "PATCH", tenant, locale, body: { read: true } });
    load();
  }

  return (
    <div className="space-y-3">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "notifications")}</h1>
      <ErrorNote message={error} />
      {rows.length === 0 ? <p className="text-muted">{t(locale, "empty")}</p> : null}
      {rows.map((row) => (
        <Card key={row.id}>
          <p className="font-semibold">{row.title}</p>
          <p className="text-sm text-muted">{row.body}</p>
          {!row.read_at ? <Button onClick={() => mark(row.id)}>{t(locale, "markRead")}</Button> : null}
        </Card>
      ))}
    </div>
  );
}
