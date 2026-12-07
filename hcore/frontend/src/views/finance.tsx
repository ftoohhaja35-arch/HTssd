"use client";

import { useEffect, useState } from "react";

import { useTenant } from "@/components/Shell";
import { Button, Card, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Expense = { id: string; description: string; amount: string; currency: string; status: string; project_id: string };
type Project = { id: string; code: string; name: string };

export function FinanceScreen({ locale }: { locale: Locale }) {
  const tenant = useTenant();
  const [projects, setProjects] = useState<Project[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [error, setError] = useState("");
  const [reason, setReason] = useState("");
  const [form, setForm] = useState({ project_id: "", description: "", amount: "", expense_date: "" });
  const [canApprove, setCanApprove] = useState(false);

  function load() {
    if (!tenant) return;
    Promise.all([
      api<{ results: Project[] }>("/api/v1/manage/projects/", { tenant, locale }),
      api<{ results: Expense[] }>("/api/v1/manage/expenses/", { tenant, locale }),
      api<{ permissions: string[] }>("/api/v1/core/dashboard/", { tenant, locale }),
    ]).then(([projectRows, expenseRows, dash]) => {
      setProjects(projectRows.results);
      setExpenses(expenseRows.results);
      setCanApprove(dash.permissions.includes("expenses.approve"));
      if (!form.project_id && projectRows.results[0]) setForm((current) => ({ ...current, project_id: projectRows.results[0].id }));
    }).catch((err: Error) => setError(err.message));
  }
  useEffect(load, [tenant, locale]);

  async function ensureLine(projectId: string) {
    const budgets = await api<{ results: { id: string; project_id: string; status: string }[] }>("/api/v1/manage/budgets/", { tenant, locale });
    let budgetId = budgets.results.find((row) => row.project_id === projectId)?.id;
    if (!budgetId) {
      const created = await api<{ id: string }>("/api/v1/manage/budgets/", { method: "POST", tenant, locale, body: { project_id: projectId, name: "Budget" } });
      budgetId = created.id;
    }
    const summary = await api<{ results: { id: string }[] }>(`/api/v1/manage/projects/${projectId}/budget-summary/`, { tenant, locale });
    if (summary.results.length === 0) {
      const line = await api<{ id: string }>(`/api/v1/manage/budgets/${budgetId}/lines/`, {
        method: "POST", tenant, locale, body: { code: "L1", category: "supplies", description: "General", amount: "0" },
      });
      return line.id;
    }
    return summary.results[0].id;
  }

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (!tenant) return;
    setError("");
    try {
      const lineId = await ensureLine(form.project_id);
      await api("/api/v1/manage/expenses/", {
        method: "POST", tenant, locale,
        body: { project_id: form.project_id, budget_line_id: lineId, description: form.description, amount: form.amount, expense_date: form.expense_date, status: "draft" },
      });
      setForm({ ...form, description: "", amount: "" });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  async function act(id: string, action: "submit" | "approve" | "reject") {
    if (!tenant) return;
    setError("");
    try {
      await api(`/api/v1/manage/expenses/${id}/${action}/`, {
        method: "POST", tenant, locale, body: action === "reject" ? { rejection_reason: reason || "rejected" } : {},
      });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-navy">{t(locale, "finance")}</h1>
      <ErrorNote message={error} />
      <Card>
        <form className="grid gap-3" onSubmit={create}>
          <Field label={t(locale, "projects")}>
            <select className={inputClass} value={form.project_id} onChange={(event) => setForm({ ...form, project_id: event.target.value })}>
              {projects.map((row) => <option key={row.id} value={row.id}>{row.code} · {row.name}</option>)}
            </select>
          </Field>
          <Field label={locale === "ar" ? "الوصف" : "Description"}><input className={inputClass} required value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></Field>
          <Field label={t(locale, "amount")}><input className={inputClass} inputMode="decimal" required value={form.amount} onChange={(event) => setForm({ ...form, amount: event.target.value })} /></Field>
          <Field label={locale === "ar" ? "التاريخ" : "Date"}><input className={inputClass} type="date" required value={form.expense_date} onChange={(event) => setForm({ ...form, expense_date: event.target.value })} /></Field>
          <Button type="submit">{t(locale, "save")}</Button>
        </form>
      </Card>
      {canApprove ? (
        <Field label={locale === "ar" ? "سبب الرفض" : "Rejection reason"}>
          <input className={inputClass} value={reason} onChange={(event) => setReason(event.target.value)} />
        </Field>
      ) : null}
      {expenses.map((row) => (
        <Card key={row.id} className="space-y-2">
          <p className="font-semibold">{row.description}</p>
          <p className="text-sm"><bdi>{row.amount} {row.currency}</bdi> · {row.status}</p>
          <div className="flex flex-wrap gap-2">
            {row.status === "draft" || row.status === "rejected" ? <Button onClick={() => act(row.id, "submit")}>{t(locale, "submitExpense")}</Button> : null}
            {canApprove && row.status === "submitted" ? (
              <>
                <Button onClick={() => act(row.id, "approve")}>{t(locale, "approve")}</Button>
                <Button tone="danger" onClick={() => act(row.id, "reject")}>{t(locale, "reject")}</Button>
              </>
            ) : null}
          </div>
        </Card>
      ))}
    </div>
  );
}
