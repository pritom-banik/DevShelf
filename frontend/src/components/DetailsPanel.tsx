import { Check, ExternalLink, Info, Lock, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, errorText, refOf } from "../api";
import { displayName, environmentLabel, formatDate, formatSize, KIND_LABELS, managerLabel } from "../lib/format";
import type { Collection, Item } from "../types";
import { ItemCollections } from "./ItemCollections";
import { ConfidenceBadge, StatusBadge } from "./Badges";
import { ItemIcon } from "./ItemIcon";
import { Spinner } from "./States";

const NOTE_MAX = 2000;

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[110px_1fr] gap-3 py-2 text-sm">
      <dt className="text-slate-500 dark:text-slate-400">{label}</dt>
      <dd className="min-w-0 break-words text-slate-800 dark:text-slate-100">{children}</dd>
    </div>
  );
}

function NameList({ names, empty, onPick }: { names: string[]; empty: string; onPick?: (n: string) => void }) {
  if (!names.length) return <span className="text-slate-400 dark:text-slate-500">{empty}</span>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {names.map((n) => (
        <button
          key={n}
          onClick={() => onPick?.(n)}
          disabled={!onPick}
          className="rounded-md bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700 hover:bg-indigo-100 hover:text-indigo-700 disabled:hover:bg-slate-100 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-indigo-500/20"
        >
          {n}
        </button>
      ))}
    </div>
  );
}

function removalText(item: Item): string {
  if (item.removable) return "Can be removed with DevShelf.";
  if (item.extra?.bundled_with_node) return "Ships with Node.js, so DevShelf will not remove it.";
  if (item.manager === "pip" || item.manager === "npm") return "Protected: the package manager needs this to work.";
  if (item.manager === "system") return "View only. Uninstall it from Windows Settings > Apps.";
  return `View only. DevShelf does not change ${managerLabel(item.manager)} items.`;
}

function NoteEditor({ item, onSaved }: { item: Item; onSaved: (note: string | null) => void }) {
  const [text, setText] = useState(item.note ?? "");
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [error, setError] = useState("");
  const dirty = text.trim() !== (item.note ?? "").trim();

  // Reset only when a different item is opened, not when this item's note is saved.
  useEffect(() => {
    setText(item.note ?? "");
    setState("idle");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [item.id]);

  async function remove() {
    setState("saving");
    try {
      await api.deleteNote(refOf(item));
      setText("");
      onSaved(null);
      setState("idle");
    } catch (e) {
      setError(errorText(e));
      setState("error");
    }
  }

  async function save() {
    setState("saving");
    try {
      const r = await api.saveNote(item.manager, item.environment, item.name, text);
      onSaved(r.note);
      setState("saved");
    } catch (e) {
      setError(errorText(e));
      setState("error");
    }
  }

  return (
    <section className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-4 dark:border-indigo-500/30 dark:bg-indigo-500/10">
      <label htmlFor="note" className="mb-2 block text-sm font-semibold text-indigo-900 dark:text-indigo-200">
        Why do I have this?
      </label>
      <textarea
        id="note"
        value={text}
        maxLength={NOTE_MAX}
        onChange={(e) => {
          setText(e.target.value);
          if (state !== "saving") setState("idle");
        }}
        rows={3}
        placeholder="e.g. Needed for my Data Structures lab, or installed by a YouTube tutorial"
        className="w-full resize-y rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
      />
      <div className="mt-2 flex items-center gap-3">
        <button
          onClick={save}
          disabled={!dirty || state === "saving"}
          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Save note
        </button>
        {item.note && (
          <button
            onClick={remove}
            disabled={state === "saving"}
            className="rounded-lg px-3 py-1.5 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-40 dark:text-red-300 dark:hover:bg-red-500/10"
          >
            Delete note
          </button>
        )}
        {state === "saving" && <Spinner label="Saving..." />}
        {state === "saved" && !dirty && (
          <span className="inline-flex items-center gap-1 text-sm text-emerald-700 dark:text-emerald-300">
            <Check size={14} /> Saved
          </span>
        )}
        {state === "error" && <span className="text-sm text-red-600 dark:text-red-300">Not saved: {error}</span>}
        <span className="ml-auto text-xs text-slate-400">{text.length}/{NOTE_MAX}</span>
      </div>
      <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Notes are kept even after you rescan.</p>
    </section>
  );
}

export function DetailsPanel({ item, pyLabels, collections, onCollectionsChanged, onClose, onNoteSaved, onPickName, onUninstall, actionBusy }: {
  item: Item;
  onUninstall: (item: Item) => void;
  actionBusy: boolean;
  pyLabels: Map<string, string>;
  collections: Collection[];
  onCollectionsChanged: () => Promise<unknown>;
  onClose: () => void;
  onNoteSaved: (item: Item, note: string | null) => void;
  onPickName: (name: string) => void;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const installed = item.status === "installed";
  const wingetId = typeof item.extra?.winget_id === "string" ? item.extra.winget_id : null;
  const available = typeof item.extra?.available === "string" ? item.extra.available : null;
  const err = typeof item.extra?.error === "string" ? item.extra.error : null;

  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label={`Details for ${displayName(item)}`}>
      <div className="absolute inset-0 bg-slate-900/30 backdrop-blur-[1px]" onClick={onClose} />
      <div className="relative flex h-full w-full max-w-lg flex-col overflow-y-auto bg-white shadow-2xl dark:bg-slate-900">
        <header className="sticky top-0 z-10 flex items-start gap-3 border-b border-slate-200 bg-white/95 p-5 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
          <ItemIcon item={item} size="lg" />
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-lg font-bold text-slate-900 dark:text-white">{displayName(item)}</h2>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              <StatusBadge status={item.status} />
              {item.version && <span>v{item.version}</span>}
              <span>· {KIND_LABELS[item.kind]}</span>
              <span>· {managerLabel(item.manager)}</span>
            </div>
          </div>
          <button ref={closeRef} onClick={onClose} aria-label="Close" className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X size={20} />
          </button>
        </header>

        <div className="space-y-5 p-5">
          {item.description && <p className="text-sm text-slate-700 dark:text-slate-300">{item.description}</p>}
          {!installed && (
            <div className="flex gap-2 rounded-xl bg-slate-100 p-3 text-sm text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              <Info size={16} className="mt-0.5 shrink-0" />
              {item.status === "error"
                ? `DevShelf found this but could not read its version${err ? `: ${err}` : "."}`
                : "DevShelf did not find this on your PC."}
            </div>
          )}

          {item.docs_url && (
            <a
              href={item.docs_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Documentation <ExternalLink size={14} />
            </a>
          )}

          {installed && <NoteEditor item={item} onSaved={(n) => onNoteSaved(item, n)} />}
          {installed && <ItemCollections item={item} collections={collections} onChanged={onCollectionsChanged} />}

          <dl className="divide-y divide-slate-100 dark:divide-slate-800">
            <Row label="Name">{item.name}</Row>
            {wingetId && <Row label="winget ID">{wingetId}</Row>}
            <Row label="Version">{item.version ?? "Unknown"}{available && <span className="ml-2 text-xs text-amber-600 dark:text-amber-300">({available} available)</span>}</Row>
            <Row label="Kind">{KIND_LABELS[item.kind]}</Row>
            <Row label="Manager">{managerLabel(item.manager)}</Row>
            {item.manager !== "system" && <Row label="Belongs to">{environmentLabel(item, pyLabels)}</Row>}
            <Row label="Location"><code className="text-xs">{item.location ?? "Unknown"}</code></Row>
            <Row label="Size">{formatSize(item.size)}</Row>
            <Row label="Installed">
              <span className="mr-2">{formatDate(item.installed_at)}</span>
              <ConfidenceBadge value={item.installed_confidence} />
            </Row>
            <Row label="Last used">
              <span className="mr-2">{formatDate(item.last_used_at)}</span>
              <ConfidenceBadge value={item.last_used_confidence} />
            </Row>
            <Row label="Requires"><NameList names={item.requires} empty="Nothing" onPick={onPickName} /></Row>
            <Row label="Required by"><NameList names={item.required_by} empty="Nothing installed here needs it" onPick={onPickName} /></Row>
            <Row label="Removal">
              <span className="inline-flex items-start gap-1.5">
                {!item.removable && <Lock size={14} className="mt-0.5 shrink-0 text-slate-400" />}
                {removalText(item)}
              </span>
              {item.removable && (
                <div className="mt-2">
                  <button
                    onClick={() => onUninstall(item)}
                    disabled={actionBusy}
                    title={actionBusy ? "Another install or uninstall is running" : undefined}
                    className="rounded-lg border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-red-500/40 dark:text-red-300 dark:hover:bg-red-500/10"
                  >
                    Uninstall...
                  </button>
                </div>
              )}
            </Row>
          </dl>
        </div>
      </div>
    </div>
  );
}
