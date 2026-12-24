import { ArrowUpDown, Search, SearchX, StickyNote } from "lucide-react";
import { useDeferredValue, useMemo, useState } from "react";
import { Chip, ConfidenceBadge } from "../components/Badges";
import { CollectionsBar } from "../components/CollectionsBar";
import { ItemIcon } from "../components/ItemIcon";
import { EmptyState, SkeletonCards } from "../components/States";
import { displayName, environmentLabel, formatDate, formatSize, KIND_LABELS, managerLabel, pythonLabels, searchText } from "../lib/format";
import type { Collection, Item, ItemsResponse, Kind } from "../types";

export interface LibraryFilters {
  query: string;
  kind: "" | Kind;
  manager: string;
  collection: string;
  sort: "name" | "size" | "installed" | "manager";
}

export const EMPTY_FILTERS: LibraryFilters = { query: "", kind: "", manager: "", collection: "", sort: "name" };
const PAGE = 150;

const selectCls =
  "rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100";

export function Library({ data, loading, collections, onCollectionsChanged, filters, setFilters, showAll, setShowAll, onSelect }: {
  data: ItemsResponse | null;
  loading: boolean;
  collections: Collection[];
  onCollectionsChanged: () => Promise<unknown>;
  filters: LibraryFilters;
  setFilters: (f: LibraryFilters) => void;
  showAll: boolean;
  setShowAll: (v: boolean) => void;
  onSelect: (item: Item) => void;
}) {
  const [limit, setLimit] = useState(PAGE);
  const query = useDeferredValue(filters.query.trim().toLowerCase());
  const all = data?.items ?? [];

  const managers = useMemo(() => [...new Set(all.map((i) => i.manager))].sort(), [all]);
  const pyLabels = useMemo(() => pythonLabels(all), [all]);
  const index = useMemo(() => new Map(all.map((i) => [i.id, `${searchText(i)} ${environmentLabel(i, pyLabels).toLowerCase()}`])), [all, pyLabels]);

  const rows = useMemo(() => {
    const words = query.split(/\s+/).filter(Boolean);
    const out = all.filter(
      (i) =>
        i.status === "installed" &&
        (!filters.kind || i.kind === filters.kind) &&
        (!filters.manager || i.manager === filters.manager) &&
        (!filters.collection || i.collections.includes(filters.collection)) &&
        words.every((w) => index.get(i.id)!.includes(w)),
    );
    const byName = (a: Item, b: Item) => displayName(a).localeCompare(displayName(b), undefined, { sensitivity: "base" });
    const cmp: Record<LibraryFilters["sort"], (a: Item, b: Item) => number> = {
      name: byName,
      size: (a, b) => (b.size ?? -1) - (a.size ?? -1) || byName(a, b),
      installed: (a, b) => (b.installed_at ?? "").localeCompare(a.installed_at ?? "") || byName(a, b),
      manager: (a, b) => a.manager.localeCompare(b.manager) || byName(a, b),
    };
    return out.sort(cmp[filters.sort]);
  }, [all, index, query, filters.kind, filters.manager, filters.collection, filters.sort]);

  const set = (patch: Partial<LibraryFilters>) => {
    setLimit(PAGE);
    setFilters({ ...filters, ...patch });
  };
  const active = filters.query || filters.kind || filters.manager || filters.collection;

  return (
    <div className="space-y-4">
      <CollectionsBar collections={collections} active={filters.collection} onPick={(name) => set({ collection: name })} onChanged={onCollectionsChanged} />
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[240px] flex-1">
          <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            autoFocus
            value={filters.query}
            onChange={(e) => set({ query: e.target.value })}
            placeholder="Search by name, description or note..."
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          />
        </div>
        <select aria-label="Kind" value={filters.kind} onChange={(e) => set({ kind: e.target.value as LibraryFilters["kind"] })} className={selectCls}>
          <option value="">All kinds</option>
          {(Object.keys(KIND_LABELS) as Kind[]).map((k) => <option key={k} value={k}>{KIND_LABELS[k]}</option>)}
        </select>
        <select aria-label="Manager" value={filters.manager} onChange={(e) => set({ manager: e.target.value })} className={selectCls}>
          <option value="">All managers</option>
          {managers.map((m) => <option key={m} value={m}>{managerLabel(m)}</option>)}
        </select>
        <label className="flex items-center gap-1.5 text-sm text-slate-600 dark:text-slate-300">
          <ArrowUpDown size={14} />
          <select aria-label="Sort" value={filters.sort} onChange={(e) => set({ sort: e.target.value as LibraryFilters["sort"] })} className={selectCls}>
            <option value="name">Name</option>
            <option value="size">Largest first</option>
            <option value="installed">Newest install</option>
            <option value="manager">Manager</option>
          </select>
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-3 text-sm text-slate-500 dark:text-slate-400">
        <span>{rows.length} item{rows.length === 1 ? "" : "s"}</span>
        {active && <button onClick={() => set({ ...EMPTY_FILTERS, sort: filters.sort })} className="text-indigo-600 hover:underline dark:text-indigo-400">Clear filters</button>}
        <label className="ml-auto flex cursor-pointer items-center gap-2">
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} className="accent-indigo-600" />
          Show all winget apps
          {!showAll && data && data.hidden_winget > 0 && <span className="text-xs">({data.hidden_winget} non-programming hidden)</span>}
        </label>
      </div>

      {!data || (loading && !all.length) ? (
        <SkeletonCards count={6} />
      ) : !rows.length ? (
        <EmptyState icon={<SearchX size={40} />} title={all.length ? "Nothing matches" : "No items yet"}>
          {all.length ? "Try a shorter search or clear the filters." : "Press Rescan to look for your tools."}
        </EmptyState>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {rows.slice(0, limit).map((i) => (
              <li key={i.id}>
                <button onClick={() => onSelect(i)} className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-slate-50 dark:hover:bg-slate-800/60">
                  <ItemIcon item={i} size="sm" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-medium text-slate-900 dark:text-white">{displayName(i)}</span>
                      {i.version && <span className="shrink-0 text-xs text-slate-400">v{i.version}</span>}
                      {i.note && <StickyNote size={13} className="shrink-0 text-indigo-500" aria-label="Has a note" />}
                    </div>
                    <div className="truncate text-xs text-slate-500 dark:text-slate-400">{i.note ?? i.description ?? "No description"}</div>
                  </div>
                  <div className="hidden shrink-0 items-center gap-1.5 md:flex">
                    <Chip>{managerLabel(i.manager)}</Chip>
                    {i.manager === "pip" && <Chip>{environmentLabel(i, pyLabels)}</Chip>}
                    {i.collections.slice(0, 2).map((c) => (
                      <span key={c} className="rounded-md bg-indigo-50 px-1.5 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300">{c}</span>
                    ))}
                    {i.collections.length > 2 && <span className="text-[11px] text-slate-400">+{i.collections.length - 2}</span>}
                  </div>
                  <div className="hidden w-20 shrink-0 text-right text-xs text-slate-500 lg:block dark:text-slate-400">{formatSize(i.size)}</div>
                  <div className="hidden w-40 shrink-0 items-center justify-end gap-1.5 text-xs text-slate-500 xl:flex dark:text-slate-400">
                    {formatDate(i.installed_at)} <ConfidenceBadge value={i.installed_confidence} />
                  </div>
                </button>
              </li>
            ))}
          </ul>
          {rows.length > limit && (
            <button onClick={() => setLimit(limit + PAGE)} className="w-full border-t border-slate-100 py-3 text-sm font-medium text-indigo-600 hover:bg-slate-50 dark:border-slate-800 dark:text-indigo-400 dark:hover:bg-slate-800/60">
              Show {Math.min(PAGE, rows.length - limit)} more of {rows.length - limit} remaining
            </button>
          )}
        </div>
      )}
    </div>
  );
}
