import { ArrowRight, FolderPlus, Info } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText, refOf } from "../api";
import type { Collection, Item } from "../types";
import { Spinner } from "./States";

const selectCls =
  "min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100";

/** Tick the collections an item belongs to, and move it between them. */
export function ItemCollections({ item, collections, onChanged }: {
  item: Item;
  collections: Collection[];
  onChanged: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [newName, setNewName] = useState("");
  const [fromId, setFromId] = useState<number | "">("");
  const [toId, setToId] = useState<number | "">("");
  const mine = item.collection_ids ?? [];

  useEffect(() => {
    setFromId(mine.length === 1 ? mine[0] : "");
    setToId("");
    setError("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item.id, mine.join(",")]);

  async function run(fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await fn();
      await onChanged();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const toggle = (id: number) =>
    run(() => api.setItemCollections(refOf(item), mine.includes(id) ? mine.filter((x) => x !== id) : [...mine, id]));

  const createAndAdd = () =>
    run(async () => {
      const c = await api.createCollection(newName);
      await api.setItemCollections(refOf(item), [...mine, c.id]);
      setNewName("");
    });

  const targets = collections.filter((c) => !mine.includes(c.id));

  return (
    <section className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Collections</h3>
        {busy && <Spinner />}
      </div>

      {collections.length ? (
        <div className="flex flex-wrap gap-2">
          {collections.map((c) => (
            <label key={c.id} className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-sm ${
              mine.includes(c.id) ? "border-indigo-400 bg-indigo-50 dark:border-indigo-500/50 dark:bg-indigo-500/10" : "border-slate-200 dark:border-slate-700"
            }`}>
              <input type="checkbox" checked={mine.includes(c.id)} disabled={busy} onChange={() => toggle(c.id)} className="accent-indigo-600" />
              {c.name}
            </label>
          ))}
        </div>
      ) : (
        <p className="text-sm text-slate-500 dark:text-slate-400">No collections yet. Create one below.</p>
      )}

      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (newName.trim()) createAndAdd();
        }}
      >
        <input
          value={newName}
          maxLength={60}
          onChange={(e) => setNewName(e.target.value)}
          placeholder="New collection name"
          aria-label="New collection name"
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
        />
        <button disabled={busy || !newName.trim()} className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 px-2.5 py-1.5 text-sm font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-40 dark:border-indigo-500/40 dark:text-indigo-300 dark:hover:bg-indigo-500/10">
          <FolderPlus size={15} /> Create and add
        </button>
      </form>

      {mine.length > 0 && targets.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-3 dark:border-slate-800">
          <div className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-200">Move to another collection</div>
          <div className="flex items-center gap-2">
            <select aria-label="Move from" value={fromId} onChange={(e) => setFromId(e.target.value ? Number(e.target.value) : "")} className={selectCls}>
              <option value="">From...</option>
              {collections.filter((c) => mine.includes(c.id)).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <ArrowRight size={16} className="shrink-0 text-slate-400" />
            <select aria-label="Move to" value={toId} onChange={(e) => setToId(e.target.value ? Number(e.target.value) : "")} className={selectCls}>
              <option value="">To...</option>
              {targets.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <button
              disabled={busy || fromId === "" || toId === ""}
              onClick={() => run(() => api.moveItem(refOf(item), Number(fromId), Number(toId)))}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
            >
              Move
            </button>
          </div>
          <p className="mt-2 flex items-start gap-1.5 text-xs text-slate-500 dark:text-slate-400">
            <Info size={13} className="mt-0.5 shrink-0" />
            Move only changes the collection inside DevShelf. Installed files are never moved.
          </p>
        </div>
      )}
      {error && <div className="mt-2 text-sm text-red-600 dark:text-red-300">{error}</div>}
    </section>
  );
}
