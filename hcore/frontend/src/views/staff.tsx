"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

export function StaffScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [staff, setStaff] = useState<{ id: string; full_name: string; position: string; employment_type: string }[]>([]);
  const [teams, setTeams] = useState<{ id: string; name: string }[]>([]);
  const [name, setName] = useState("");
  const [team, setTeam] = useState("");
  const [error, setError] = useState("");

  function load() {
    if (!tenant) return;
    Promise.all([
      api<{ results: typeof staff }>("/api/v1/manage/staff/", { tenant, locale }),
      api<{ results: typeof teams }>("/api/v1/manage/teams/", { tenant, locale }),
    ]).then(([people, groups]) => {
      setStaff(people.results);
      setTeams(groups.results);
    }).catch((err: Error) => setError(err.message));
  }
  useEffect(load, [tenant, locale]);

  async function addStaff(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      await api("/api/v1/manage/staff/", { method: "POST", tenant, locale, body: { full_name: name, employment_type: "staff" } });
      setName("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function addTeam(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      await api("/api/v1/manage/teams/", { method: "POST", tenant, locale, body: { name: team } });
      setTeam("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "staffTeams")}</h1>
      <ErrorNote message={error} />
      <Card>
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={addStaff}>
          <Field label={t(locale, "fullName")}><input className={inputClass} required value={name} onChange={(event) => setName(event.target.value)} /></Field>
          <Button type="submit">{t(locale, "save")}</Button>
        </form>
      </Card>
      {staff.map((row) => <Card key={row.id}>{row.full_name} · {row.employment_type}</Card>)}
      <Card>
        <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={addTeam}>
          <Field label={locale === "ar" ? "اسم الفريق" : "Team name"}><input className={inputClass} required value={team} onChange={(event) => setTeam(event.target.value)} /></Field>
          <Button type="submit">{t(locale, "save")}</Button>
        </form>
      </Card>
      {teams.map((row) => <Card key={row.id}>{row.name}</Card>)}
    </div>
  );
}
