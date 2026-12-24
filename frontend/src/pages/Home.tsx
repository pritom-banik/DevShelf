import type { ReactNode } from "react";
import { Package, Puzzle, ShieldAlert, Wrench, Layers } from "lucide-react";
import { useMemo } from "react";
import { StatusBadge } from "../components/Badges";
import { ItemIcon } from "../components/ItemIcon";
import { EmptyState, ErrorBox, SkeletonCards } from "../components/States";
import type { Item, ItemsResponse } from "../types";

function Stat({ label, value, icon, onClick }: { label: string; value: number; icon: ReactNode; onClick?: () => void }) {
  return (
    <button
      onClick={onClick}
      className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-left transition hover:border-indigo-300 hover:shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-500/50"
    >
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">{icon}</div>
      <div>
        <div className="text-xl font-bold text-slate-900 dark:text-white">{value}</div>
        <div className="text-xs text-slate-500 dark:text-slate-400">{label}</div>
      </div>
    </button>
  );
}

function ToolCard({ item, onClick }: { item: Item; onClick: () => void }) {
  const src = typeof item.extra?.source === "string" ? item.extra.source : null;
  const isDefault = item.extra?.default === true;
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-4 rounded-2xl border p-4 text-left transition hover:shadow-sm ${
        item.status === "installed"
          ? "border-slate-200 bg-white hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-500/50"
          : "border-dashed border-slate-300 bg-transparent dark:border-slate-700"
      }`}
    >
      <ItemIcon item={item} size="lg" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="font-semibold text-slate-900 dark:text-white">{item.name}</span>
          {isDefault && <span className="rounded bg-indigo-100 px-1.5 text-[10px] font-semibold uppercase text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300">default</span>}
        </div>
        <div className="truncate text-sm text-slate-500 dark:text-slate-400">
          {item.status === "installed" ? (item.version ? `Version ${item.version}` : "Version unknown") : item.description}
        </div>
        {src && src !== "py launcher" && <div className="truncate text-[11px] text-slate-400" title={item.location ?? ""}>{item.location}</div>}
      </div>
      <StatusBadge status={item.status} />
    </button>
  );
}

export function Home({ data, loading, onSelect, onOpenLibrary }: {
  data: ItemsResponse | null;
  loading: boolean;
  onSelect: (item: Item) => void;
  onOpenLibrary: (manager: string) => void;
}) {
  const { tools, counts, problems } = useMemo(() => {
    const items = data?.items ?? [];
    const order = { installed: 0, error: 1, not_installed: 2 } as const;
    const tools = items
      .filter((i) => i.manager === "system")
      .sort((a, b) => order[a.status] - order[b.status] || a.name.localeCompare(b.name) || (b.version ?? "").localeCompare(a.version ?? ""));
    const installed = items.filter((i) => i.status === "installed");
    const count = (m: string) => installed.filter((i) => i.manager === m).length;
    return {
      tools,
      counts: { total: installed.length, pip: count("pip"), npm: count("npm"), vscode: count("vscode"), winget: count("winget") },
      problems: (data?.scanners ?? []).filter((s) => s.status === "error" || s.status === "timeout"),
    };
  }, [data]);

  if (!data || (loading && !data.items.length)) {
    return (
      <div className="space-y-6">
        <SkeletonCards count={4} />
        <SkeletonCards count={6} />
      </div>
    );
  }
  if (!data.items.length) {
    return (
      <EmptyState icon={<Layers size={40} />} title={data.scanning ? "Scanning your PC for the first time..." : "No scan results yet"}>
        {data.scanning ? "This usually takes under a minute." : "Press Rescan at the top to look for your tools."}
      </EmptyState>
    );
  }

  const installedTools = tools.filter((t) => t.status === "installed").length;
  return (
    <div className="space-y-8">
      {problems.length > 0 && (
        <ErrorBox title={`${problems.length} scanner${problems.length > 1 ? "s" : ""} had a problem`}>
          <ul className="mt-1 list-disc pl-4">
            {problems.map((p) => (
              <li key={p.name}><b>{p.name}</b>: {p.message}</li>
            ))}
          </ul>
          <div className="mt-1">The other results are still shown. Try Rescan.</div>
        </ErrorBox>
      )}

      <section>
        <h2 className="mb-3 text-lg font-bold text-amber-600 dark:text-amber-300">Totals</h2>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          <Stat label="Installed items" value={counts.total} icon={<Layers size={20} />} onClick={() => onOpenLibrary("")} />
          <Stat label="pip packages" value={counts.pip} icon={<Package size={20} />} onClick={() => onOpenLibrary("pip")} />
          <Stat label="Global npm packages" value={counts.npm} icon={<Package size={20} />} onClick={() => onOpenLibrary("npm")} />
          <Stat label="VS Code extensions" value={counts.vscode} icon={<Puzzle size={20} />} onClick={() => onOpenLibrary("vscode")} />
          <Stat label="winget apps shown" value={counts.winget} icon={<Wrench size={20} />} onClick={() => onOpenLibrary("winget")} />
        </div>
      </section>

      <section>
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="text-lg font-bold text-violet-500 dark:text-violet-300">Languages and compilers</h2>
          <span className="text-xs text-slate-500 dark:text-slate-400">{installedTools} of {tools.length} found</span>
        </div>
        {tools.length ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {tools.map((t) => <ToolCard key={t.id} item={t} onClick={() => onSelect(t)} />)}
          </div>
        ) : (
          <EmptyState icon={<ShieldAlert size={36} />} title="No language results">The language scanners did not report anything.</EmptyState>
        )}
      </section>
    </div>
  );
}
