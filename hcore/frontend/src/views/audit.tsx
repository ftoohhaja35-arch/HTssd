"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Card, ErrorNote } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Row = {
  id: number;
  action: string;
  table_name: string;
  actor_email: string;
  created_at: string;
  changed_fields: string[] | null;
};

export function AuditScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!tenant) return;
    api<{ results: Row[] }>("/api/v1/core/audit-logs/", { tenant, locale })
      .then((data) => setRows(data.results))
      .catch((err: Error) => setError(err.message));
  }, [tenant, locale]);

  return (
    <div className="space-y-3">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "audit")}</h1>
      <p className="text-sm text-muted">{t(locale, "readOnly")}</p>
      <ErrorNote message={error} />
      {rows.map((row) => (
        <Card key={row.id} className="text-sm">
          <div className="flex flex-wrap justify-between gap-2">
            <span className="font-semibold text-navy">{row.action}</span>
            <bdi>{row.table_name}</bdi>
            <span className="text-muted">{row.created_at.slice(0, 16).replace("T", " ")}</span>
          </div>
          <p className="text-muted"><bdi>{row.actor_email}</bdi></p>
          {row.changed_fields?.length ? <p>{row.changed_fields.join(", ")}</p> : null}
        </Card>
      ))}
    </div>
  );
}
