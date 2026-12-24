import { Check, FolderPlus, Pencil, Trash2, X } from "lucide-react";
import { useState } from "react";
import { api, errorText } from "../api";
import type { Collection } from "../types";

const inputCls =
  "rounded-md border border-slate-300 bg-white px-2 py-1 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100";

/** Collection chips for filtering, plus create / rename / delete. */
export function CollectionsBar({ collections, active, onPick, onChanged }: {
  collections: Collection[];
  active: string;
  onPick: (name: string) => void;
  onChanged: () => Promise<unknown>;
}) {
  const [mode, setMode] = useState<"view" | "new" | "manage">("view");
  const [newName, setNewName] = useState("");
  const [editId, setEditId] = useState<number | null>(null);
  const [editName, setEditName] = useState("");
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(fn: () => Promise<unknown>, after?: () => void) {
    setBusy(true);
    setError("");
    try {
      await fn();
      await onChanged();
      after?.();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const chip = (selected: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition ${
      selected
        ? "border-indigo-500 bg-indigo-600 text-white"
        : "border-slate-300 bg-white text-slate-700 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
    }`;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-1 text-base font-bold text-fuchsia-500 dark:text-fuchsia-300">Collections</span>
        {mode !== "manage" && (
          <>
            <button className={chip(!active)} onClick={() => onPick("")}>All</button>
            {collections.map((c) => (
              <button key={c.id} className={chip(active === c.name)} onClick={() => onPick(active === c.name ? "" : c.name)}>
                {c.name}
                <span className={`text-xs ${active === c.name ? "text-indigo-100" : "text-slate-400"}`}>{c.count}</span>
              </button>
            ))}
            {!collections.length && mode === "view" && (
              <span className="text-sm text-slate-500 dark:text-slate-400">None yet. Group items like "Web class" or "Thesis".</span>
            )}
          </>
        )}

        {mode === "manage" &&
          collections.map((c) =>
            editId === c.id ? (
              <form
                key={c.id}
                className="flex items-center gap-1"
                onSubmit={(e) => {
                  e.preventDefault();
                  run(async () => {
                    const r = await api.renameCollection(c.id, editName);
                    if (active === c.name) onPick(r.name);
                  }, () => setEditId(null));
                }}
              >
                <input autoFocus value={editName} maxLength={60} onChange={(e) => setEditName(e.target.value)} className={inputCls} aria-label="New name" />
                <button disabled={busy} className="rounded-md p-1 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-500/10" aria-label="Save name"><Check size={16} /></button>
                <button type="button" onClick={() => setEditId(null)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="Cancel"><X size={16} /></button>
              </form>
            ) : confirmId === c.id ? (
              <span key={c.id} className="inline-flex items-center gap-2 rounded-full border border-red-300 bg-red-50 px-3 py-1 text-sm text-red-800 dark:border-red-500/40 dark:bg-red-500/10 dark:text-red-200">
                Delete "{c.name}"? Items stay installed.
                <button disabled={busy} onClick={() => run(() => api.deleteCollection(c.id), () => { setConfirmId(null); if (active === c.name) onPick(""); })} className="font-semibold underline">Delete</button>
                <button onClick={() => setConfirmId(null)} className="underline">Keep</button>
              </span>
            ) : (
              <span key={c.id} className="inline-flex items-center gap-1 rounded-full border border-slate-300 py-0.5 pl-3 pr-1 text-sm text-slate-700 dark:border-slate-700 dark:text-slate-200">
                {c.name}
                <button onClick={() => { setEditId(c.id); setEditName(c.name); setConfirmId(null); }} className="rounded-full p-1 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label={`Rename ${c.name}`}><Pencil size={13} /></button>
                <button onClick={() => { setConfirmId(c.id); setEditId(null); }} className="rounded-full p-1 text-red-600 hover:bg-red-50 dark:hover:bg-red-500/10" aria-label={`Delete ${c.name}`}><Trash2 size={13} /></button>
              </span>
            ),
          )}

        {mode === "new" && (
          <form
            className="flex items-center gap-1"
            onSubmit={(e) => {
              e.preventDefault();
              run(() => api.createCollection(newName), () => { setNewName(""); setMode("view"); });
            }}
          >
            <input autoFocus value={newName} maxLength={60} onChange={(e) => setNewName(e.target.value)} placeholder="Collection name" className={inputCls} aria-label="Collection name" />
            <button disabled={busy || !newName.trim()} className="rounded-md bg-indigo-600 px-2.5 py-1 text-sm font-medium text-white disabled:opacity-40">Create</button>
            <button type="button" onClick={() => { setMode("view"); setError(""); }} className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="Cancel"><X size={16} /></button>
          </form>
        )}

        <div className="ml-auto flex items-center gap-1">
          {mode === "view" && (
            <button onClick={() => setMode("new")} className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-500/10">
              <FolderPlus size={16} /> New
            </button>
          )}
          {collections.length > 0 && mode !== "new" && (
            <button
              onClick={() => { setMode(mode === "manage" ? "view" : "manage"); setEditId(null); setConfirmId(null); setError(""); }}
              className="rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {mode === "manage" ? "Done" : "Manage"}
            </button>
          )}
        </div>
      </div>
      {error && <div className="mt-2 text-sm text-red-600 dark:text-red-300">{error}</div>}
    </div>
  );
}
