"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button, ErrorNote, Field, inputClass } from "@/components/ui";
import { api } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

type Preview = { email: string; organization: string; role_name_ar: string; role: string };

export function InviteScreen({ locale }: { locale: Locale }) {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const router = useRouter();
  const [preview, setPreview] = useState<Preview | null>(null);
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api<Preview>(`/api/v1/auth/invitations/preview/?token=${encodeURIComponent(token)}`, { auth: false, locale })
      .then(setPreview)
      .catch((err: Error) => setError(err.message));
  }, [token, locale]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api("/api/v1/auth/invitations/accept/", {
        method: "POST",
        auth: false,
        locale,
        body: { token, full_name: fullName, password },
      });
      router.push(`/${locale}/login`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "");
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-4">
      <p className="text-center text-3xl font-semibold text-navy">H-CORE</p>
      <p className="mb-4 text-center text-sm text-teal">{t(locale, "tagline")}</p>
      <form className="space-y-3 rounded-xl border border-line bg-white p-4" onSubmit={submit}>
        <h1 className="text-lg font-semibold text-navy">{t(locale, "accept")}</h1>
        {preview ? (
          <p className="text-sm">
            <bdi>{preview.organization}</bdi> · {preview.email}
          </p>
        ) : null}
        <ErrorNote message={error} />
        <Field label={t(locale, "fullName")}>
          <input className={inputClass} required value={fullName} onChange={(event) => setFullName(event.target.value)} />
        </Field>
        <Field label={t(locale, "password")}>
          <input className={inputClass} type="password" required value={password} onChange={(event) => setPassword(event.target.value)} />
        </Field>
        <p className="text-xs text-muted">{t(locale, "passwordHint")}</p>
        <Button type="submit">{t(locale, "accept")}</Button>
      </form>
      <p className="mt-4 text-center text-xs text-muted">{t(locale, "powered")}</p>
    </main>
  );
}
