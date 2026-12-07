"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Card, Num } from "@/components/ui";
import { api } from "@/lib/api";
import { formatCount, formatMoney } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

type Dash = {
  active_projects: number;
  delayed_activities: number | null;
  beneficiaries: number | null;
  budgeted: string | null;
  spent_approved: string | null;
  activities_needing_attention: { id: string; code: string; title: string; project_code: string; planned_end: string | null }[];
  pending_expenses: { id: string; description: string; amount: string; currency: string; project_code: string }[];
};

export function DashboardScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [data, setData] = useState<Dash | null>(null);
  const [error, setError] = useState("");
  const [alerts, setAlerts] = useState<{ rule_id: string; severity: string; explanation_ar: string; explanation_en: string }[]>([]);

  useEffect(() => {
    if (!tenant) return;
    api<Dash>("/api/v1/manage/dashboard/", { tenant, locale })
      .then(setData)
      .catch((err: Error) => setError(err.message || t(locale, "offline")));
    api<{ results: { rule_id: string; severity: string; explanation_ar: string; explanation_en: string }[] }>(
      "/api/v1/manage/alerts/",
      { tenant, locale },
    )
      .then((payload) => setAlerts(payload.results))
      .catch(() => setAlerts([]));
  }, [tenant, locale]);

  if (error) return <p className="text-danger">{error}</p>;
  if (!data) return <p className="text-muted">{t(locale, "loading")}</p>;
  const cards = [
    [t(locale, "projects"), formatCount(data.active_projects, locale)],
    [t(locale, "delayed"), data.delayed_activities == null ? "—" : formatCount(data.delayed_activities, locale)],
    [t(locale, "beneficiaries"), data.beneficiaries == null ? "—" : formatCount(data.beneficiaries, locale)],
    [t(locale, "spent"), data.spent_approved == null ? "—" : `${formatMoney(data.spent_approved, locale)} / ${formatMoney(data.budgeted ?? "0", locale)}`],
  ];
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "dashboard")}</h1>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map(([label, value]) => (
          <Card key={label}>
            <p className="text-xs text-muted">{label}</p>
            <p className="mt-1 text-xl font-semibold text-navy"><Num>{value}</Num></p>
          </Card>
        ))}
      </div>
      {alerts.length > 0 ? (
        <Card>
          <h2 className="font-semibold text-navy">{locale === "ar" ? "تنبيهات تحتاج مراجعة" : "Alerts need a person to review"}</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {alerts.map((row, index) => (
              <li key={`${row.rule_id}-${index}`} className={row.severity === "critical" ? "text-danger" : "text-warn"}>
                <span className="font-semibold">{row.rule_id}</span>
                {" · "}
                {locale === "ar" ? row.explanation_ar : row.explanation_en}
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
      {data.activities_needing_attention.length > 0 ? (
        <Card>
          <h2 className="font-semibold text-navy">{t(locale, "delayed")}</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {data.activities_needing_attention.map((row) => (
              <li key={row.id} className="flex justify-between gap-2 text-warn">
                <span><bdi>{row.project_code}</bdi> · {row.title}</span>
                <Num className="shrink-0">{row.planned_end}</Num>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
      {data.pending_expenses.length > 0 ? (
        <Card>
          <h2 className="font-semibold text-navy">{t(locale, "approve")}</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {data.pending_expenses.map((row) => (
              <li key={row.id} className="flex justify-between gap-2">
                <span>{row.description}</span>
                <bdi>{row.amount} {row.currency}</bdi>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </div>
  );
}
