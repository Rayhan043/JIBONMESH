export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export const CATEGORIES = ["Medical", "Rescue", "Food", "Water", "Shelter", "Other"] as const;
export const URGENCIES = ["Critical", "High", "Medium", "Low"] as const;
export const STATUSES = ["SYNCED", "ASSIGNED", "IN_PROGRESS", "RESOLVED"] as const;

export type SosRequest = {
  message_id: string;
  sender_id: string;
  uploaded_by: string;
  text: string;
  latitude: number | null;
  longitude: number | null;
  created_at: string;
  received_at: string;
  hop_count: number;
  ttl: number;
  status: string;
  user_category: string | null;
  ai_category: string | null;
  ai_urgency: string | null;
  category: string | null;
  urgency: string | null;
  people_count: number | null;
  needs: string[];
  duplicate_of: string | null;
  assigned_team: string | null;
  corrected: boolean;
  corrected_by: string | null;
  path?: string[];
};

export type Stats = {
  total: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_urgency: Record<string, number>;
  devices: number;
  model_version: string;
};

export type Resource = {
  id: number;
  name: string;
  kind: string;
  quantity: number;
  location_text: string;
  notes: string;
  created_at: string;
};

const TOKEN_KEY = "jibonmesh_token";

export function getToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: user will have to log in again next time */
  }
}

export class AuthError extends Error {}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = { ...(init.headers as Record<string, string> | undefined) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (init.body && typeof init.body === "string") headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  if (res.status === 401) throw new AuthError("Session expired");
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const j = await res.json();
      if (typeof j.detail === "string") detail = j.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export async function login(username: string, password: string): Promise<void> {
  const res = await fetch(`${API_URL}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username, password }).toString(),
  });
  if (!res.ok) {
    let detail = "Could not sign in";
    try {
      const j = await res.json();
      if (typeof j.detail === "string") detail = j.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  const data = (await res.json()) as { access_token: string };
  setToken(data.access_token);
}

export function urgencyColor(u: string | null): string {
  switch (u) {
    case "Critical":
      return "#b3261e";
    case "High":
      return "#d1620a";
    case "Medium":
      return "#a68000";
    case "Low":
      return "#3a7d44";
    default:
      return "#6b7780";
  }
}

export function timeAgo(iso: string): string {
  const s = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}
