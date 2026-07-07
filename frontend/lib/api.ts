const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const TOKEN_KEY = "dataintell_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    ...(init.body && !(init.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(init.headers as Record<string, string> | undefined),
  };
  const res = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export type UploadedFile = {
  id: number;
  filename: string;
  modality: string;
  size_bytes: number;
  status: string;
  uploaded_at: string;
};

export type SearchHit = {
  file_id: number;
  score?: number;
  text?: string;
  value?: string;
  match_type?: string;
  entity_type?: string;
  start?: number;
  end?: number;
  timestamp?: number;
  ocr_text?: string;
};

export type Person = {
  id: number;
  full_name: string;
  affiliation?: string;
  face_count: number;
  voiceprint_count: number;
};

export type Alert = {
  id: number;
  watchlist_id: number;
  uploaded_file_id: number;
  alert_type: string;
  detected_data: string;
  status: string;
  detected_at: string;
};

export type WatchlistEntry = {
  id: number;
  watch_type: string;
  label: string;
  keyword?: string;
  is_active: boolean;
};

export type CoAppearance = {
  id: number;
  person_a_id: number;
  person_b_id: number;
  co_appearance_count: number;
  last_uploaded_file_id?: number;
};

export const api = {
  login(username: string, password: string) {
    const body = new URLSearchParams({ username, password });
    return fetch(`${BASE}/api/auth/login`, {
      method: "POST",
      body,
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    }).then(async (r) => {
      if (!r.ok) throw new Error("Invalid credentials");
      return r.json() as Promise<{ access_token: string; token_type: string }>;
    });
  },

  me: () => req<{ id: number; username: string }>("/api/auth/me"),

  listUploads: () => req<UploadedFile[]>("/api/uploads"),

  upload(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    return req<UploadedFile>("/api/uploads", { method: "POST", body: fd });
  },

  getLanguage: (fileId: number) =>
    req<{ file_id: number; language: string; confidence: number }>(
      `/api/language/${fileId}`
    ),

  searchText: (query: string, topK = 10) =>
    req<SearchHit[]>("/api/search/text", {
      method: "POST",
      body: JSON.stringify({ query, top_k: topK }),
    }),

  searchAudio: (query: string, topK = 10) =>
    req<SearchHit[]>("/api/search/audio", {
      method: "POST",
      body: JSON.stringify({ query, top_k: topK }),
    }),

  searchKeyword: (q: string, topK = 50) =>
    req<SearchHit[]>(`/api/search/keyword?q=${encodeURIComponent(q)}&top_k=${topK}`),

  searchFaces(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    return req<SearchHit[]>("/api/search/faces", { method: "POST", body: fd });
  },

  searchVoiceprints(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    return req<SearchHit[]>("/api/search/voiceprints", { method: "POST", body: fd });
  },

  listPersons: () => req<Person[]>("/api/intelligence/persons"),

  listEntities: (fileId: number) =>
    req<{ id: number; entity_type: string; value: string; confidence?: number }[]>(
      `/api/intelligence/files/${fileId}/entities`
    ),

  listCoAppearances: () => req<CoAppearance[]>("/api/intelligence/accompany"),

  getTopCoAppearances: (personId: number, limit = 10) =>
    req<{ other_person_id: number; co_appearance_count: number }[]>(
      `/api/intelligence/persons/${personId}/co-appearances?limit=${limit}`
    ),

  listAlerts: (status?: string) => {
    const qs = status ? `?status=${status}` : "";
    return req<Alert[]>(`/api/early-warning/alerts${qs}`);
  },

  dismissAlert: (alertId: number) =>
    req<{ id: number; status: string }>(
      `/api/early-warning/alerts/${alertId}/dismiss`,
      { method: "POST" }
    ),

  listWatchlist: () => req<WatchlistEntry[]>("/api/early-warning/watchlist"),

  addKeywordWatch: (label: string, keyword: string) =>
    req("/api/early-warning/watchlist/keyword", {
      method: "POST",
      body: JSON.stringify({ label, keyword }),
    }),

  agentQuery: (message: string) =>
    req<{ answer: string; tool_calls: string[] }>("/api/agent/query", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
};
