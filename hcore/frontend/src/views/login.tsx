"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { BrandMark, Button, ErrorNote, Field, inputClass } from "@/components/ui";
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
    <div className="login-shell relative flex min-h-screen flex-col">
      <header className="relative z-10 flex items-center justify-between gap-3 px-4 py-4 sm:px-8">
        <BrandMark onDark />
        <Link className="inline-flex min-h-11 items-center rounded-full bg-white/10 px-3 text-sm font-semibold text-white ring-1 ring-white/25" href={`/${other}/login`}>
          {other === "ar" ? "العربية" : "English"}
        </Link>
      </header>
      <main className="relative z-10 mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-6">
        <p className="text-center text-3xl font-semibold tracking-wide text-white">H-CORE</p>
        <p className="mb-6 text-center text-sm text-teal-100">{t(locale, "tagline")}</p>
        <form className="glass-card space-y-3 rounded-2xl p-5 text-ink" onSubmit={submit}>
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
        <p className="mt-4 text-center text-xs text-white/80">{server}</p>
      </main>
      <footer className="relative z-10 px-4 py-5 text-center text-xs text-white/80">
        <p>{t(locale, "powered")}</p>
        <p className="mt-1">{t(locale, "company")}</p>
      </footer>
    </div>
  );
}
