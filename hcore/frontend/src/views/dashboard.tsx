"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Card } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type ModuleRow = { code: string; name: string; name_ar: string; available: boolean; catalog_status: string };
type AuditRow = { id: number; action: string; table_name: string; created_at: string; actor_email: string };
type Dashboard = {
  organization: { name: string; status: string; slug: string };
  subscription: { plan_name: string; status: string; ends_on: string | null; storage_quota_mb: number | null } | null;
  counts: { members_active: number; invitations_open: number; unread_notifications: number; files: number | null };
  storage_bytes: number | null;
  modules: ModuleRow[];
  recent_audit?: AuditRow[];
};

export function DashboardScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!tenant) return;
    api<Dashboard>("/api/v1/core/dashboard/", { tenant, locale })
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, [tenant, locale]);

  if (error) return <p className="text-danger">{error}</p>;
  if (!data) return <p className="text-muted">{t(locale, "loading")}</p>;
  const quota = data.subscription?.storage_quota_mb;
  const used = data.storage_bytes == null ? "—" : `${(data.storage_bytes / (1024 * 1024)).toFixed(1)} MB`;
  const cards = [
    [t(locale, "activeMembers"), String(data.counts.members_active)],
    [t(locale, "openInvites"), String(data.counts.invitations_open)],
    [t(locale, "unread"), String(data.counts.unread_notifications)],
    [t(locale, "storage"), quota ? `${used} / ${quota} MB` : used],
  ];
  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold text-navy">{t(locale, "dashboard")}</h1>
        <p className="text-sm text-muted">
          <bdi>{data.organization.name}</bdi> · {data.organization.status}
          {data.subscription ? ` · ${data.subscription.plan_name}` : ""}
        </p>
      </header>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map(([label, value]) => (
          <Card key={label}>
            <p className="text-xs text-muted">{label}</p>
            <p className="mt-1 text-xl font-semibold text-navy">{value}</p>
          </Card>
        ))}
      </div>
      <Card>
        <h2 className="font-semibold text-navy">{t(locale, "modules")}</h2>
        <p className="mt-1 text-sm text-muted">{t(locale, "hmanageNote")}</p>
        <ul className="mt-3 space-y-2">
          {data.modules.map((row) => (
            <li key={row.code} className="flex items-center justify-between gap-3 text-sm">
              <span>{locale === "ar" ? row.name_ar : row.name}</span>
              <span className={row.available ? "text-ok" : "text-muted"}>
                {row.available ? t(locale, "available") : row.code === "h_manage" ? t(locale, "nextModule") : t(locale, "planned")}
              </span>
            </li>
          ))}
        </ul>
      </Card>
      {data.recent_audit ? (
        <Card>
          <h2 className="font-semibold text-navy">{t(locale, "recentAudit")}</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {data.recent_audit.map((row) => (
              <li key={row.id} className="flex flex-wrap justify-between gap-2 border-b border-line py-2">
                <span className="font-semibold">{row.action}</span>
                <bdi>{row.table_name}</bdi>
                <span className="text-muted">{row.actor_email}</span>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </div>
  );
}
