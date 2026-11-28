export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

type Params = Record<string, string | number | boolean | undefined | null | string[]>;

export function buildQuery(params?: Params): string {
  if (!params) return "";
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) {
      if (v.length) qs.set(k, v.join(","));
    } else qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

function adminHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  try {
    const t = window.localStorage.getItem("trendlens.adminToken");
    return t ? { "X-Admin-Token": t } : {};
  } catch {
    return {};
  }
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      msg = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* non-JSON error */
    }
    throw new ApiError(msg, res.status);
  }
  return res.json() as Promise<T>;
}

export async function apiGet<T>(path: string, params?: Params, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_URL}${path}${buildQuery(params)}`, { signal, headers: adminHeaders() });
  return handle<T>(res);
}

export async function apiPost<T>(path: string, body?: unknown, params?: Params): Promise<T> {
  const isForm = body instanceof FormData;
  const res = await fetch(`${API_URL}${path}${buildQuery(params)}`, {
    method: "POST",
    headers: isForm ? adminHeaders() : { "Content-Type": "application/json", ...adminHeaders() },
    body: isForm ? body : body === undefined ? undefined : JSON.stringify(body),
  });
  return handle<T>(res);
}

export function downloadUrl(path: string, params?: Params): string {
  return `${API_URL}${path}${buildQuery(params)}`;
}
