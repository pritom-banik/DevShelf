import { CircleCheck, CircleX, History as HistoryIcon, PackageMinus, PackagePlus } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorText } from "../api";
import { EmptyState, ErrorBox, SkeletonCards } from "../components/States";
import { managerLabel } from "../lib/format";
import type { HistoryEntry } from "../types";

export function History({ refreshKey, pyLabels }: { refreshKey: number; pyLabels: Map<string, string> }) {
  const [rows, setRows] = useState<HistoryEntry[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.history().then(setRows).catch((e) => setError(errorText(e)));
  }, [refreshKey]);

  if (error) return <ErrorBox title="Could not load history">{error}</ErrorBox>;
  if (!rows) return <SkeletonCards count={3} />;
  if (!rows.length)
    return (
      <EmptyState icon={<HistoryIcon size={40} />} title="No history yet">
        Installs and uninstalls you do through DevShelf will be listed here.
      </EmptyState>
    );

  return (
    <ul className="space-y-3">
      {rows.map((h) => {
        const ok = h.status === "success";
        const Icon = h.action === "install" ? PackagePlus : PackageMinus;
        const where = h.manager === "pip" ? pyLabels.get(h.environment.toLowerCase()) ?? h.environment : "global npm";
        return (
          <li key={h.id} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-start gap-3">
              <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                ok ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300" : "bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-300"
              }`}>
                <Icon size={20} />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold capitalize text-slate-900 dark:text-white">{h.action}</span>
                  <span className="font-medium text-slate-800 dark:text-slate-100">{h.name}</span>
                  {h.version && <span className="text-sm text-slate-500">{h.version}</span>}
                  <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${
                    ok ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300" : "bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-300"
                  }`}>
                    {ok ? <CircleCheck size={12} /> : <CircleX size={12} />} {ok ? "Succeeded" : "Failed"}
                  </span>
                  <span className="ml-auto text-xs text-slate-500">{new Date(h.ts * 1000).toLocaleString()}</span>
                </div>
                <div className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">{managerLabel(h.manager)} · {where}</div>
                {h.summary && <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">{h.summary}</p>}
                {h.reason && <p className="mt-1 text-sm text-slate-600 dark:text-slate-400"><b>Why:</b> {h.reason}</p>}
                {h.details && (
                  <details className="mt-2">
                    <summary className="cursor-pointer text-sm font-medium text-slate-600 dark:text-slate-300">Technical details</summary>
                    <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-all rounded-lg bg-slate-950 p-2 text-[11px] text-slate-100">{h.details}</pre>
                  </details>
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
