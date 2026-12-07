"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, ErrorNote, Field, inputClass } from "@/components/ui";
import { apiBase, authProvider, login } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

export function LoginScreen({ locale }: { locale: Locale }) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");
  const [server, setServer] = useState(t(locale, "checking"));
  const other = locale === "ar" ? "en" : "ar";

  useEffect(() => {
    fetch(`${apiBase()}/api/v1/health/`)
      .then((response) => (response.ok ? setServer(t(locale, "serverUp")) : setServer(t(locale, "serverDown"))))
      .catch(() => setServer(t(locale, "serverDown")));
  }, [locale]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await login(email, password);
      router.push(`/${locale}/app`);
    } catch (err) {
      if (err instanceof Error && err.message === "supabase-pending") setError(t(locale, "supabasePending"));
      else if (err instanceof Error && err.message) setError(err.message);
      else setError(t(locale, "offline"));
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-8">
        <p className="text-center text-3xl font-semibold text-navy">H-CORE</p>
        <p className="mb-6 text-center text-sm text-teal">{t(locale, "tagline")}</p>
        <form className="space-y-3 rounded-xl border border-line bg-white p-4" onSubmit={submit}>
          <ErrorNote message={error} />
          {authProvider() === "supabase" ? <ErrorNote message={t(locale, "supabasePending")} /> : null}
          <Field label={t(locale, "email")}>
            <input className={inputClass} type="email" autoComplete="username" required value={email} onChange={(event) => setEmail(event.target.value)} />
          </Field>
          <Field label={t(locale, "password")}>
            <div className="flex gap-2">
              <input
                className={`${inputClass} min-w-0 flex-1`}
                type={show ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <Button type="button" tone="ghost" onClick={() => setShow((value) => !value)}>
                {show ? t(locale, "hide") : t(locale, "show")}
              </Button>
            </div>
          </Field>
          <Button type="submit" block>{t(locale, "signIn")}</Button>
          <p className="text-xs text-muted">{t(locale, "noAccount")}</p>
        </form>
        <p className="mt-4 text-center text-sm">
          <Link className="inline-flex min-h-11 items-center px-3" href={`/${other}/login`}>{other === "ar" ? "العربية" : "English"}</Link>
        </p>
        <p className="mt-2 text-center text-xs text-muted">{server}</p>
      </main>
      <footer className="px-4 py-4 text-center text-xs text-muted">
        <p>{t(locale, "powered")}</p>
        <p>{t(locale, "company")}</p>
      </footer>
    </div>
  );
}
