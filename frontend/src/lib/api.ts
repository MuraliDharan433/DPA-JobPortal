import type { Status } from "./types";

const TOKEN_KEY = "jp_token";
const USER_KEY = "jp_user";

export const auth = {
  token: () => (typeof window === "undefined" ? "" : localStorage.getItem(TOKEN_KEY) || ""),
  email: () => (typeof window === "undefined" ? "" : localStorage.getItem(USER_KEY) || ""),
  save(token: string, email: string) { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(USER_KEY, email); },
  clear() { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); },
};

function headers(json: boolean): Record<string, string> {
  const h: Record<string, string> = {};
  if (json) h["Content-Type"] = "application/json";
  const t = auth.token();
  if (t) h["Authorization"] = "Bearer " + t;
  return h;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any } = {}): Promise<T> {
  const isForm = opts.body instanceof FormData;
  const res = await fetch("/api" + path, {
    method: opts.method,
    headers: headers(!!opts.body && !isForm),
    body: opts.body && !isForm ? JSON.stringify(opts.body) : opts.body,
  });
  if (res.status === 401 && !path.startsWith("/auth/")) {
    auth.clear();
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new Error("Please log in");
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = j.detail || JSON.stringify(j); } catch {}
    throw new Error(msg);
  }
  return res.json();
}

/** PDF download needs the auth header, so fetch it as a blob instead of a plain link. */
export async function openResume(id: number) {
  const res = await fetch(`/api/applications/${id}/resume.pdf`, { headers: headers(false) });
  if (!res.ok) throw new Error("No resume generated yet");
  window.open(URL.createObjectURL(await res.blob()), "_blank");
}

export const STATUS_LABEL: Record<Status, string> = {
  found: "Found", tailored: "Tailored", ready: "Ready to apply", applied: "Applied",
  viewed: "Viewed", interview: "Interview", offer: "Offer", rejected: "Rejected", failed: "Failed",
};
export const COLUMNS: Status[] = ["found", "ready", "applied", "viewed", "interview", "offer", "rejected", "failed"];
