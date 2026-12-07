"use client";

import type { ReactNode } from "react";

export function Field({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-semibold text-navy">{label}</span>
      {children}
    </label>
  );
}

export const inputClass =
  "h-11 w-full rounded-md border border-line bg-white px-3 text-base text-ink";

export function BrandMark({ onDark = false }: { onDark?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span
        className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold tracking-wide ${onDark ? "bg-white/10 text-white ring-1 ring-white/30" : "bg-navy text-white"}`}
        aria-hidden="true"
      >
        HTS
      </span>
      <span className="leading-none">
        <span className={`block text-sm font-semibold tracking-wide ${onDark ? "text-white" : "text-navy"}`}>H-CORE</span>
        <span className={`mt-1 block text-[10px] font-medium ${onDark ? "text-white/80" : "text-muted"}`}>HTS</span>
      </span>
    </span>
  );
}

export function Num({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <bdi dir="ltr" className={`num ${className}`}>
      {children}
    </bdi>
  );
}

export function Button({
  children,
  type = "button",
  onClick,
  disabled,
  tone = "primary",
  block = false,
}: {
  children: ReactNode;
  type?: "button" | "submit";
  onClick?: () => void;
  disabled?: boolean;
  tone?: "primary" | "ghost" | "danger";
  block?: boolean;
}) {
  const tones = {
    primary: "bg-teal text-white shadow-sm",
    ghost: "bg-white/90 text-navy border border-line",
    danger: "bg-white text-danger border border-danger",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex min-h-11 items-center justify-center rounded-md px-4 text-sm font-semibold disabled:opacity-50 ${tones[tone]} ${block ? "w-full" : ""}`}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-line/90 bg-white p-4 shadow-[0_10px_30px_rgba(15,23,42,0.05)] ${className}`}>
      {children}
    </section>
  );
}

export function ErrorNote({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-danger">
      {message}
    </p>
  );
}
