import { BrushCleaning, Info, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorText } from "../api";
import { Chip } from "../components/Badges";
import { ItemIcon } from "../components/ItemIcon";
import { EmptyState, ErrorBox, SkeletonCards } from "../components/States";
import { displayName, environmentLabel, formatSize, managerLabel } from "../lib/format";
import type { Item, ItemsResponse } from "../types";

type Code = "duplicate" | "large" | "nothing_depends" | "no_note";
interface Suggestion { item_id: string; reasons: { code: Code; text: string }[] }

const LABELS: Record<Code, string> = {
  duplicate: "Duplicate versions",
  large: "Large size",
  nothing_depends: "Nothing depends on it",
  no_note: "No note",
};
const TINT: Record<Code, string> = {
  duplicate: "bg-violet-100 text-violet-800 dark:bg-violet-500/15 dark:text-violet-300",
  large: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  nothing_depends: "bg-sky-100 text-sky-800 dark:bg-sky-500/15 dark:text-sky-300",
  no_note: "bg-slate-100 text-slate-700 dark:bg-slate-500/20 dark:text-slate-300",
};

export function Cleanup({ data, refreshKey, pyLabels, actionBusy, onOpen, onUninstall }: {
  data: ItemsResponse | null;
  refreshKey: string;
  pyLabels: Map<string, string>;
  actionBusy: boolean;
  onOpen: (item: Item) => void;
  onUninstall: (item: Item) => void;
}) {
  const [sugs, setSugs] = useState<Suggestion[] | null>(null);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState<Code | "">("");
  const [limit, setLimit] = useState(60);

  useEffect(() => {
    api.cleanup().then((r) => setSugs(r.suggestions as Suggestion[])).catch((e) => setError(errorText(e)));
  }, [refreshKey]);

  const byId = useMemo(() => new Map((data?.items ?? []).map((i) => [i.id, i])), [data]);
  const rows = (sugs ?? [])
    .map((s) => ({ s, item: byId.get(s.item_id) }))
    .filter((r): r is { s: Suggestion; item: Item } => !!r.item)
    .filter((r) => !filter || r.s.reasons.some((x) => x.code === filter));
  const counts = (sugs ?? []).reduce<Record<string, number>>((acc, s) => {
    s.reasons.forEach((r) => (acc[r.code] = (acc[r.code] ?? 0) + 1));
    return acc;
  }, {});

  if (error) return <ErrorBox title="Could not build suggestions">{error}</ErrorBox>;
  if (!sugs || !data) return <SkeletonCards count={4} />;

  return (
    <div className="space-y-4">
      <div className="flex gap-2 rounded-xl bg-slate-100 p-3 text-sm text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
        <Info size={16} className="mt-0.5 shrink-0" />
        <span>
          These are <b>suggestions to review</b>, not proof that something is unused. DevShelf has no record of what you use,
          so it never says that. Nothing is deleted unless you press Uninstall and confirm.
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        <button onClick={() => { setFilter(""); setLimit(60); }} className={`rounded-full border px-3 py-1 text-sm ${!filter ? "border-indigo-500 bg-indigo-600 text-white" : "border-slate-300 dark:border-slate-700"}`}>
          All <span className="opacity-70">{sugs.length}</span>
        </button>
        {(Object.keys(LABELS) as Code[]).map((c) => (
          <button key={c} onClick={() => { setFilter(filter === c ? "" : c); setLimit(60); }} disabled={!counts[c]}
            className={`rounded-full border px-3 py-1 text-sm disabled:opacity-40 ${filter === c ? "border-indigo-500 bg-indigo-600 text-white" : "border-slate-300 dark:border-slate-700"}`}>
            {LABELS[c]} <span className="opacity-70">{counts[c] ?? 0}</span>
          </button>
        ))}
      </div>

      {!rows.length ? (
        <EmptyState icon={<BrushCleaning size={40} />} title={sugs.length ? "Nothing with this reason" : "Nothing to review"}>
          {sugs.length ? "Pick another reason above." : "No duplicates, very large items or loose packages were found."}
        </EmptyState>
      ) : (
        <ul className="space-y-3">
          {rows.slice(0, limit).map(({ s, item }) => (
            <li key={item.id} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-start gap-3">
                <ItemIcon item={item} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={() => onOpen(item)} className="font-semibold text-slate-900 hover:underline dark:text-white">{displayName(item)}</button>
                    {item.version && <span className="text-xs text-slate-400">v{item.version}</span>}
                    <Chip>{managerLabel(item.manager)}</Chip>
                    {item.manager === "pip" && <Chip>{environmentLabel(item, pyLabels)}</Chip>}
                    <span className="ml-auto text-xs text-slate-500">{formatSize(item.size)}</span>
                  </div>
                  <ul className="mt-2 space-y-1">
                    {s.reasons.map((r) => (
                      <li key={r.code} className="flex items-start gap-2 text-sm text-slate-700 dark:text-slate-300">
                        <span className={`shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-medium ${TINT[r.code]}`}>{LABELS[r.code]}</span>
                        {r.text}
                      </li>
                    ))}
                  </ul>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button onClick={() => onOpen(item)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800">
                      {item.note ? "View details" : "Add a note"}
                    </button>
                    {item.removable ? (
                      <button onClick={() => onUninstall(item)} disabled={actionBusy}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-40 dark:border-red-500/40 dark:text-red-300 dark:hover:bg-red-500/10">
                        <Trash2 size={14} /> Uninstall...
                      </button>
                    ) : (
                      <span className="self-center text-xs text-slate-500">View only: remove it outside DevShelf if you decide to.</span>
                    )}
                  </div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      {rows.length > limit && (
        <button onClick={() => setLimit(limit + 60)} className="w-full rounded-xl border border-slate-200 py-3 text-sm font-medium text-indigo-600 hover:bg-slate-50 dark:border-slate-800 dark:text-indigo-400 dark:hover:bg-slate-800/60">
          Show more ({rows.length - limit} left)
        </button>
      )}
    </div>
  );
}
