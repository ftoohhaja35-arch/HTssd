export type Locale = "ar" | "en";

const SESSION = "hcore.session";
const TENANT = "hcore.tenant";

export type Session = { access: string; refresh: string };

export function apiBase(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
  return raw.replace(/\/+$/, "");
}

export function authProvider(): "local" | "supabase" {
  return process.env.NEXT_PUBLIC_AUTH_PROVIDER === "supabase" ? "supabase" : "local";
}

export function loadSession(): Session | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(SESSION);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Session;
    if (!parsed.access || !parsed.refresh) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveSession(session: Session | null): void {
  if (session) window.localStorage.setItem(SESSION, JSON.stringify(session));
  else window.localStorage.removeItem(SESSION);
}

export function loadTenant(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TENANT);
}

export function saveTenant(id: string | null): void {
  if (id) window.localStorage.setItem(TENANT, id);
  else window.localStorage.removeItem(TENANT);
}

export class ApiError extends Error {
  code: string;
  field: string | null;
  status: number;

  constructor(status: number, body: { error?: { code?: string; message?: string; field?: string | null } } | null) {
    super(body?.error?.message || "Request failed");
    this.code = body?.error?.code || "ERROR";
    this.field = body?.error?.field ?? null;
    this.status = status;
  }
}

type Options = {
  method?: string;
  body?: unknown;
  form?: FormData;
  tenant?: string | null;
  auth?: boolean;
  locale?: Locale;
};

export async function api<T>(path: string, options: Options = {}, retry = true): Promise<T> {
  const headers: Record<string, string> = {};
  const session = options.auth === false ? null : loadSession();
  if (session?.access) headers.Authorization = `Bearer ${session.access}`;
  if (options.tenant) headers["X-Tenant-ID"] = options.tenant;
  if (options.locale === "en") headers["Accept-Language"] = "en";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  let response: Response;
  try {
    if (options.form) {
      response = await fetch(`${apiBase()}${path}`, { method: options.method || "POST", headers, body: options.form, signal: controller.signal });
    } else {
      if (options.body !== undefined) headers["Content-Type"] = "application/json";
      response = await fetch(`${apiBase()}${path}`, {
        method: options.method || (options.body !== undefined ? "POST" : "GET"),
        headers,
        body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });
    }
  } catch {
    throw new ApiError(0, { error: { code: "OFFLINE", message: "" } });
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 401 && retry && options.auth !== false && session?.refresh) {
    const renewed = await refresh(session.refresh);
    if (renewed) return api<T>(path, options, false);
  }
  if (response.status === 204) return undefined as T;
  const data = (await response.json().catch(() => null)) as { error?: { code?: string; message?: string; field?: string | null } } | null;
  if (!response.ok) throw new ApiError(response.status, data);
  return data as T;
}

async function refresh(token: string): Promise<boolean> {
  try {
    const response = await fetch(`${apiBase()}/api/v1/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: token }),
    });
    if (!response.ok) {
      saveSession(null);
      return false;
    }
    const data = (await response.json()) as Session;
    saveSession({ access: data.access, refresh: data.refresh });
    return true;
  } catch {
    return false;
  }
}

export async function login(email: string, password: string): Promise<void> {
  if (authProvider() === "supabase") {
    throw new ApiError(400, { error: { code: "AUTH_PROVIDER", message: "supabase-pending" } });
  }
  const data = await api<Session>("/api/v1/auth/login/", { method: "POST", body: { email, password }, auth: false });
  saveSession(data);
}

export async function logout(): Promise<void> {
  const session = loadSession();
  try {
    if (session) await api("/api/v1/auth/logout/", { method: "POST", body: { refresh: session.refresh } });
  } catch {
    // Local sign-out still clears the token if the network is down.
  }
  saveSession(null);
  saveTenant(null);
}
