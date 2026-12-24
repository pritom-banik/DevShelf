import type { Collection, HistoryEntry, ItemsResponse, Job, LookupResult } from "./types";

let tokenPromise: Promise<string> | null = null;

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function readError(r: Response): Promise<string> {
  try {
    const body = await r.json();
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) return body.detail.map((d: { msg?: string }) => d.msg).join("; ");
    if (typeof body?.error === "string") return body.error;
  } catch {
    /* not JSON */
  }
  return `The server answered ${r.status}`;
}

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  if (!r.ok) throw new ApiError(await readError(r), r.status);
  return r.json() as Promise<T>;
}

function token(): Promise<string> {
  if (!tokenPromise) {
    tokenPromise = getJson<{ token: string }>("/api/session")
      .then((s) => s.token)
      .catch((e) => {
        tokenPromise = null;
        throw e;
      });
  }
  return tokenPromise;
}

async function send<T>(method: string, url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", "X-DevShelf-Token": await token() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) throw new ApiError(await readError(r), r.status);
  return r.json() as Promise<T>;
}

export const api = {
  items: (showAll: boolean) => getJson<ItemsResponse>(`/api/items?show_all=${showAll}`),
  collections: () => getJson<{ collections: Collection[] }>("/api/collections").then((r) => r.collections),
  rescan: () => send<{ started: boolean; message: string }>("POST", "/api/rescan"),
  saveNote: (manager: string, environment: string, name: string, note: string) =>
    send<{ ok: boolean; note: string | null }>("PUT", "/api/notes", { manager, environment, name, note }),
  deleteNote: (ref: ItemRef) => send<{ ok: boolean; note: null }>("DELETE", "/api/notes", ref),
  createCollection: (name: string) => send<Collection>("POST", "/api/collections", { name }),
  renameCollection: (id: number, name: string) => send<{ ok: boolean; name: string }>("PATCH", `/api/collections/${id}`, { name }),
  deleteCollection: (id: number) => send<{ ok: boolean }>("DELETE", `/api/collections/${id}`),
  setItemCollections: (ref: ItemRef, collection_ids: number[]) =>
    send<{ ok: boolean; collection_ids: number[] }>("PUT", "/api/items/collections", { ...ref, collection_ids }),
  lookup: (manager: string, name: string) =>
    getJson<LookupResult>(`/api/lookup?manager=${encodeURIComponent(manager)}&name=${encodeURIComponent(name)}`),
  install: (body: { manager: string; name: string; version: string | null; reason: string; python: string | null }) =>
    send<Job>("POST", "/api/actions/install", body),
  uninstall: (ref: ItemRef) => send<Job>("POST", "/api/actions/uninstall", ref),
  job: (id: string) => getJson<Job>(`/api/actions/${encodeURIComponent(id)}`),
  currentJob: () => getJson<{ busy: boolean; job: Job | null }>("/api/actions/current"),
  session: () => getJson<{ token: string; demo: boolean }>("/api/session"),
  cleanup: () => getJson<{ suggestions: unknown[]; note: string }>("/api/cleanup"),
  history: () => getJson<{ history: HistoryEntry[] }>("/api/history").then((r) => r.history),
  moveItem: (ref: ItemRef, from_id: number, to_id: number) =>
    send<{ ok: boolean; collection_ids: number[] }>("POST", "/api/items/move", { ...ref, from_id, to_id }),
};

export interface ItemRef {
  manager: string;
  environment: string;
  name: string;
}

export const refOf = (i: ItemRef): ItemRef => ({ manager: i.manager, environment: i.environment, name: i.name });

export function errorText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
