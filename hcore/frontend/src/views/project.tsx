"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass, Num } from "@/components/ui";
import { api, apiBase, loadSession } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

type Tab = "overview" | "activities" | "beneficiaries" | "budget" | "files" | "team";

export function ProjectScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [tab, setTab] = useState<Tab>("overview");
  const [project, setProject] = useState<{ code: string; name: string; status: string; start_date: string | null; end_date: string | null } | null>(null);
  const [activities, setActivities] = useState<{ id: string; code: string; title: string; status: string; progress_pct: number }[]>([]);
  const [people, setPeople] = useState<{ id: string; code: string; full_name: string }[]>([]);
  const [lines, setLines] = useState<{ code: string; budgeted: string; spent_approved: string; remaining: string }[]>([]);
  const [files, setFiles] = useState<{ id: string; original_name: string }[]>([]);
  const [teams, setTeams] = useState<{ id: string; name: string; project_id: string | null }[]>([]);
  const [error, setError] = useState("");
  const [title, setTitle] = useState("");
  const [progress, setProgress] = useState("0");

  function load() {
    if (!tenant || !id) return;
    Promise.all([
      api<typeof project>(`/api/v1/manage/projects/${id}/`, { tenant, locale }),
      api<{ results: typeof activities }>(`/api/v1/manage/projects/${id}/activities/`, { tenant, locale }),
      api<{ results: typeof people }>(`/api/v1/manage/projects/${id}/enrollments/`, { tenant, locale }),
      api<{ results: typeof lines }>(`/api/v1/manage/projects/${id}/budget-summary/`, { tenant, locale }),
      api<{ results: typeof files }>(`/api/v1/manage/projects/${id}/documents/`, { tenant, locale }),
      api<{ results: typeof teams }>("/api/v1/manage/teams/", { tenant, locale }),
    ])
      .then(([item, acts, enrolled, summary, docs, teamRows]) => {
        setProject(item);
        setActivities(acts.results);
        setPeople(enrolled.results);
        setLines(summary.results);
        setFiles(docs.results);
        setTeams(teamRows.results.filter((row) => row.project_id === id));
      })
      .catch((err: Error) => setError(err.message));
  }
  useEffect(load, [tenant, id, locale]);

  async function addActivity(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      await api(`/api/v1/manage/projects/${id}/activities/`, { method: "POST", tenant, locale, body: { code: `A${activities.length + 1}`, title, progress_pct: Number(progress) } });
      setTitle("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function upload(file: File | undefined) {
    if (!file || !tenant) return;
    const form = new FormData();
    form.set("file", file);
    form.set("category", "report");
    setError("");
    try {
      await api(`/api/v1/manage/projects/${id}/documents/`, { method: "POST", form, tenant, locale });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function downloadReport() {
    if (!tenant) return;
    const session = loadSession();
    const response = await fetch(`${apiBase()}/api/v1/manage/projects/${id}/donor-report.pdf`, {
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
    link.download = "hcore-donor-report.pdf";
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!project) return <p className="text-muted">{error || t(locale, "loading")}</p>;
  const tabs: Tab[] = ["overview", "activities", "beneficiaries", "budget", "files", "team"];
  const labels: Record<Tab, string> = {
    overview: locale === "ar" ? "نظرة" : "Overview",
    activities: t(locale, "activities"),
    beneficiaries: t(locale, "beneficiaries"),
    budget: t(locale, "budgeted"),
    files: t(locale, "files"),
    team: t(locale, "staffTeams"),
  };
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold text-navy"><bdi>{project.code}</bdi> · {project.name}</h1>
        <Button onClick={downloadReport}>{t(locale, "donorReport")}</Button>
      </header>
      <ErrorNote message={error} />
      <div className="flex gap-2 overflow-x-auto">
        {tabs.map((item) => (
          <button key={item} type="button" className={`min-h-11 shrink-0 rounded-md px-3 text-sm font-semibold ${tab === item ? "bg-teal text-white" : "bg-white text-navy"}`} onClick={() => setTab(item)}>
            {labels[item]}
          </button>
        ))}
      </div>
      {tab === "overview" ? (
        <Card>
          <p>{project.status}</p>
          <p className="text-sm text-muted"><Num>{project.start_date || "—"} → {project.end_date || "—"}</Num></p>
        </Card>
      ) : null}
      {tab === "activities" ? (
        <div className="space-y-3">
          <Card>
            <form className="grid gap-3 md:grid-cols-[1fr_6rem_auto] md:items-end" onSubmit={addActivity}>
              <Field label={locale === "ar" ? "عنوان النشاط" : "Activity title"}><input className={inputClass} required value={title} onChange={(event) => setTitle(event.target.value)} /></Field>
              <Field label="%"><input className={inputClass} inputMode="numeric" value={progress} onChange={(event) => setProgress(event.target.value)} /></Field>
              <Button type="submit">{t(locale, "save")}</Button>
            </form>
          </Card>
          {activities.map((row) => (
            <Card key={row.id} className={row.status === "delayed" ? "border-warn" : ""}>
              <p className="font-semibold"><bdi>{row.code}</bdi> · {row.title}</p>
              <p className="text-sm text-muted">{row.status} · <Num>{row.progress_pct}%</Num></p>
            </Card>
          ))}
        </div>
      ) : null}
      {tab === "beneficiaries" ? (
        <div className="space-y-2">
          {people.length === 0 ? <p className="text-muted">{t(locale, "empty")}</p> : null}
          {people.map((row) => (
            <Card key={row.id}><bdi>{row.code}</bdi> · {row.full_name}</Card>
          ))}
        </div>
      ) : null}
      {tab === "budget" ? (
        <div className="space-y-2">
          {lines.map((row) => (
            <Card key={row.code}>
              <p className="font-semibold"><bdi>{row.code}</bdi></p>
              <p className="text-sm">
                <Num>{formatMoney(row.spent_approved, locale)} / {formatMoney(row.budgeted, locale)}</Num>
                {" · "}
                {locale === "ar" ? "المتبقي" : "left"}{" "}
                <Num>{formatMoney(row.remaining, locale)}</Num>
              </p>
            </Card>
          ))}
        </div>
      ) : null}
      {tab === "files" ? (
        <div className="space-y-3">
          <Card>
            <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp" onChange={(event) => upload(event.target.files?.[0])} />
          </Card>
          {files.map((row) => <Card key={row.id}><bdi>{row.original_name}</bdi></Card>)}
        </div>
      ) : null}
      {tab === "team" ? (
        <div className="space-y-2">
          {teams.length === 0 ? <p className="text-muted">{t(locale, "empty")}</p> : null}
          {teams.map((row) => <Card key={row.id}>{row.name}</Card>)}
        </div>
      ) : null}
    </div>
  );
}
