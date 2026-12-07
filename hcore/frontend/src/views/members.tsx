"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Member = { id: string; full_name: string; email: string; role: string; role_name_ar: string; role_name: string; status: string };
type Role = { code: string; name: string; name_ar: string; is_system: boolean };
type Invite = { id: string; token?: string; email: string };

export function MembersScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [members, setMembers] = useState<Member[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("field_officer");
  const [link, setLink] = useState("");
  const [error, setError] = useState("");
  const [canManage, setCanManage] = useState(false);

  function load() {
    if (!tenant) return;
    Promise.all([
      api<{ results: Member[] }>("/api/v1/core/members/", { tenant, locale }),
      api<{ results: Role[] }>("/api/v1/core/roles/", { tenant, locale }),
      api<{ permissions: string[] }>("/api/v1/core/dashboard/", { tenant, locale }),
    ])
      .then(([memberRows, roleRows, dash]) => {
        setMembers(memberRows.results);
        setRoles(roleRows.results);
        setCanManage(dash.permissions.includes("members.manage"));
      })
      .catch((err: Error) => setError(err.message));
  }

  useEffect(load, [tenant, locale]);

  async function invite(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      const created = await api<Invite>("/api/v1/core/members/", {
        method: "POST",
        tenant,
        locale,
        body: { email, role_code: role },
      });
      const token = created.token || "";
      setLink(`${window.location.origin}/${locale}/invite?token=${encodeURIComponent(token)}`);
      setEmail("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "members")}</h1>
      <ErrorNote message={error} />
      {canManage ? (
        <Card>
          <form className="grid gap-3 md:grid-cols-[1fr_12rem_auto] md:items-end" onSubmit={invite}>
            <Field label={t(locale, "email")}>
              <input className={inputClass} type="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
            </Field>
            <Field label={t(locale, "role")}>
              <select className={inputClass} value={role} onChange={(event) => setRole(event.target.value)}>
                {roles.map((item) => (
                  <option key={item.code} value={item.code}>
                    {locale === "ar" ? item.name_ar : item.name}
                  </option>
                ))}
              </select>
            </Field>
            <Button type="submit">{t(locale, "send")}</Button>
          </form>
          {link ? (
            <p className="mt-3 break-all text-sm">
              {t(locale, "copyLink")} <bdi>{link}</bdi>
            </p>
          ) : null}
        </Card>
      ) : null}
      <div className="space-y-2">
        {members.map((member) => (
          <Card key={member.id} className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold">{member.full_name}</p>
              <p className="text-sm text-muted"><bdi>{member.email}</bdi></p>
            </div>
            <div className="text-sm">
              <p>{locale === "ar" ? member.role_name_ar : member.role_name}</p>
              <p className="text-muted">{member.status}</p>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
