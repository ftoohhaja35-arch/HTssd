"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

import { BrandMark, Button } from "@/components/ui";
import { api, loadSession, loadTenant, logout, saveTenant } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Me = { full_name: string; email: string; is_platform_admin: boolean };
type TenantCard = {
  tenant_id: string;
  name: string;
  slug: string;
  status: string;
  role_name_ar: string;
  role_name: string;
  brand_accent_color: string | null;
};
type Dashboard = { permissions: string[]; organization: { brand_accent_color: string | null; name: string } };

const TenantContext = createContext<string | null>(null);

export function Shell({ locale, children }: { locale: Locale; children: React.ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [me, setMe] = useState<Me | null>(null);
  const [tenants, setTenants] = useState<TenantCard[]>([]);
  const [tenantId, setTenantId] = useState<string | null>(null);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [accent, setAccent] = useState("#0F766E");
  const [more, setMore] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!loadSession()) {
      router.replace(`/${locale}/login`);
      return;
    }
    Promise.all([
      api<Me>("/api/v1/me/", { locale }),
      api<{ results: TenantCard[] }>("/api/v1/me/tenants/", { locale }),
    ])
      .then(([profile, list]) => {
        setMe(profile);
        setTenants(list.results);
        const saved = loadTenant();
        const match = list.results.find((row) => row.tenant_id === saved);
        const next = match?.tenant_id || (list.results.length === 1 ? list.results[0].tenant_id : null);
        if (next) {
          saveTenant(next);
          setTenantId(next);
        }
      })
      .catch((err: Error) => setError(err.message || t(locale, "offline")));
  }, [locale, router]);

  useEffect(() => {
    if (!tenantId) return;
    api<Dashboard>("/api/v1/core/dashboard/", { tenant: tenantId, locale })
      .then((data) => {
        setPermissions(data.permissions);
        setAccent(data.organization.brand_accent_color || "#0F766E");
      })
      .catch(() => setPermissions([]));
  }, [tenantId, locale]);

  function choose(id: string) {
    saveTenant(id);
    setTenantId(id);
    router.push(`/${locale}/app`);
  }

  async function signOut() {
    await logout();
    router.replace(`/${locale}/login`);
  }

  const other = locale === "ar" ? "en" : "ar";
  const org = tenants.find((row) => row.tenant_id === tenantId);
  const can = (code: string) => permissions.includes(code);
  const links = [
    { href: `/${locale}/app`, label: t(locale, "dashboard"), show: true, mobile: true },
    { href: `/${locale}/app/projects`, label: t(locale, "projects"), show: can("projects.read"), mobile: true },
    { href: `/${locale}/app/beneficiaries`, label: t(locale, "beneficiaries"), show: can("beneficiaries.read"), mobile: true },
    { href: `/${locale}/app/finance`, label: t(locale, "finance"), show: can("budgets.read") || can("expenses.read"), mobile: true },
    { href: `/${locale}/app/staff`, label: t(locale, "staffTeams"), show: can("staff.read") || can("teams.read"), mobile: false },
    { href: `/${locale}/app/reports`, label: t(locale, "reports"), show: can("reports.read"), mobile: false },
    { href: `/${locale}/app/files`, label: t(locale, "files"), show: can("files.read"), mobile: false },
    { href: `/${locale}/app/members`, label: t(locale, "members"), show: can("members.read"), mobile: false },
    { href: `/${locale}/app/notifications`, label: t(locale, "notifications"), show: true, mobile: false },
    { href: `/${locale}/app/audit`, label: t(locale, "audit"), show: can("audit.read"), mobile: false },
    { href: `/${locale}/app/settings`, label: t(locale, "organization"), show: true, mobile: false },
    { href: `/${locale}/app/platform`, label: t(locale, "platform"), show: Boolean(me?.is_platform_admin), mobile: false },
  ].filter((item) => item.show);
  const mobileLinks = links.filter((item) => item.mobile).slice(0, 4);
  const moreLinks = links.filter((item) => !mobileLinks.includes(item));

  const onPlatform = path.endsWith("/platform");
  const current = (href: string) => path === href || (href !== `/${locale}/app` && path.startsWith(href));

  return (
    <TenantContext.Provider value={tenantId}>
    <div className="app-shell relative" style={{ ["--accent" as string]: accent }}>
      <header className="app-header relative z-10">
        <div className="mx-auto flex max-w-page items-center gap-3 px-3 py-2.5 sm:px-4">
          <BrandMark onDark />
          {org ? (
            <span className="min-w-0 flex-1 truncate text-sm text-white/85">
              <bdi>{org.name}</bdi>
            </span>
          ) : <span className="flex-1" />}
          <div className="flex shrink-0 items-center gap-1 text-sm">
            <Link className="inline-flex min-h-11 items-center rounded-full px-2.5 text-white/90" href={path.replace(/^\/(ar|en)/, `/${other}`)}>
              {other === "ar" ? "عربي" : "EN"}
            </Link>
            <button type="button" className="min-h-11 rounded-full px-2.5 text-white/90" onClick={signOut}>
              {t(locale, "logout")}
            </button>
          </div>
        </div>
      </header>
      <div className="relative z-10 h-1" style={{ background: accent }} aria-hidden="true" />
      <div className="relative z-10 mx-auto flex max-w-page">
        <aside className="app-sidebar hidden w-[248px] shrink-0 lg:block">
          <nav className="flex flex-col gap-1 p-3">
            {links.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`min-h-11 rounded-xl px-3 py-2 text-sm font-semibold ${current(item.href) ? "bg-teal-50 text-teal" : "text-navy"}`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </aside>
        <main className="min-w-0 flex-1 px-4 py-5 pb-28 lg:pb-8">
          {error ? <p className="mb-3 text-sm text-danger">{error}</p> : null}
          {!tenantId && me && !onPlatform ? (
            <section className="space-y-3">
              <h1 className="text-xl font-semibold text-navy">{t(locale, "chooseOrg")}</h1>
              {tenants.length === 0 ? <p className="text-muted">{t(locale, "noOrg")}</p> : null}
              {tenants.map((row) => (
                <button
                  key={row.tenant_id}
                  type="button"
                  onClick={() => choose(row.tenant_id)}
                  className="flex min-h-11 w-full items-center justify-between rounded-2xl border border-line bg-white px-4 py-3 text-start shadow-[0_10px_30px_rgba(15,23,42,0.05)]"
                >
                  <span>
                    <bdi className="font-semibold">{row.name}</bdi>
                    <span className="mt-1 block text-sm text-muted">{locale === "ar" ? row.role_name_ar : row.role_name}</span>
                  </span>
                  <span className="text-xs uppercase text-muted">{row.status}</span>
                </button>
              ))}
              {me.is_platform_admin ? (
                <Button onClick={() => router.push(`/${locale}/app/platform`)}>{t(locale, "platform")}</Button>
              ) : null}
            </section>
          ) : (
            children
          )}
        </main>
      </div>
      <footer className="relative z-10 hidden items-center justify-between px-4 py-3 text-xs text-muted lg:flex">
        <span>{t(locale, "powered")}</span>
        <a href="https://htssd.dpdns.org">htssd.dpdns.org</a>
      </footer>
      <nav className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-white/95 shadow-[0_-8px_24px_rgba(15,23,42,0.06)] lg:hidden">
        <div className="grid grid-cols-5 pb-[env(safe-area-inset-bottom)]">
          {mobileLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`flex min-h-14 flex-col items-center justify-center px-1 text-center text-[11px] font-semibold leading-tight ${current(item.href) ? "text-teal" : "text-navy"}`}
            >
              <span className={`mb-1 h-0.5 w-5 rounded-full ${current(item.href) ? "bg-teal" : "bg-transparent"}`} />
              <span className="line-clamp-2">{item.label}</span>
            </Link>
          ))}
          <button type="button" className="flex min-h-14 flex-col items-center justify-center text-[11px] font-semibold leading-tight text-navy" onClick={() => setMore((value) => !value)}>
            <span className="mb-1 h-0.5 w-5 bg-transparent" />
            {t(locale, "more")}
          </button>
        </div>
      </nav>
      {more ? (
        <div className="fixed inset-x-3 bottom-20 z-30 rounded-2xl border border-line bg-white p-3 shadow-[0_16px_40px_rgba(15,23,42,0.12)] lg:hidden">
          {moreLinks.map((item) => (
            <Link key={item.href} href={item.href} onClick={() => setMore(false)} className="block min-h-11 py-2 text-sm font-semibold text-navy">
              {item.label}
            </Link>
          ))}
          <button type="button" className="min-h-11 text-sm font-semibold text-danger" onClick={signOut}>
            {t(locale, "logout")}
          </button>
        </div>
      ) : null}
    </div>
    </TenantContext.Provider>
  );
}

export function useTenant(): string | null {
  return useContext(TenantContext);
}
