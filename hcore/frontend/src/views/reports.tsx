"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote } from "@/components/ui";
import { apiBase, loadSession } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

async function download(path: string, filename: string, tenant: string) {
  const session = loadSession();
  const response = await fetch(`${apiBase()}${path}`, {
    headers: { Authorization: `Bearer ${session?.access || ""}`, "X-Tenant-ID": tenant },
  });
  if (!response.ok) throw new Error(String(response.status));
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function ReportsScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [error, setError] = useState("");
  const [projects, setProjects] = useState<{ id: string; code: string; name: string }[]>([]);

  useEffect(() => {
    if (!tenant) return;
    fetch(`${apiBase()}/api/v1/manage/projects/`, {
      headers: { Authorization: `Bearer ${loadSession()?.access || ""}`, "X-Tenant-ID": tenant },
    })
      .then((response) => response.json())
      .then((data) => setProjects(data.results || []))
      .catch(() => setError(t(locale, "offline")));
  }, [tenant, locale]);

  async function run(path: string, filename: string) {
    if (!tenant) return;
    setError("");
    try {
      await download(path, filename, tenant);
    } catch {
      setError(t(locale, "offline"));
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "reports")}</h1>
      <p className="text-sm text-muted">{t(locale, "powered")}</p>
      <ErrorNote message={error} />
      <Card className="flex flex-col gap-3">
        <Button onClick={() => run("/api/v1/manage/exports/activities.xlsx", "activities.xlsx")}>{t(locale, "exportActivities")}</Button>
        <Button onClick={() => run("/api/v1/manage/exports/expenses.xlsx", "expenses.xlsx")}>{t(locale, "exportExpenses")}</Button>
      </Card>
      {projects.map((row) => (
        <Card key={row.id} className="flex flex-wrap items-center justify-between gap-2">
          <p><bdi>{row.code}</bdi> · {row.name}</p>
          <Button tone="ghost" onClick={() => run(`/api/v1/manage/projects/${row.id}/donor-report.pdf`, "hcore-donor-report.pdf")}>{t(locale, "donorReport")}</Button>
        </Card>
      ))}
    </div>
  );
}
