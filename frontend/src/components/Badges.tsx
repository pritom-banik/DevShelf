import type { ReactNode } from "react";
import type { Confidence, Status } from "../types";
import { CONFIDENCE_HELP } from "../lib/format";

const CONF_CLS: Record<Confidence, string> = {
  known: "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300",
  estimated: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
  unknown: "bg-slate-100 text-slate-600 dark:bg-slate-500/20 dark:text-slate-400",
};

export function ConfidenceBadge({ value }: { value: Confidence }) {
  return (
    <span title={CONFIDENCE_HELP[value]} className={`inline-flex cursor-help items-center rounded-full px-2 py-0.5 text-[11px] font-medium ${CONF_CLS[value]}`}>
      {value}
    </span>
  );
}

export function StatusBadge({ status }: { status: Status }) {
  if (status === "installed")
    return <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300">Installed</span>;
  if (status === "error")
    return <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700 dark:bg-red-500/15 dark:text-red-300">Error</span>;
  return <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-500/20 dark:text-slate-400">Not installed</span>;
}

export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
      {children}
    </span>
  );
}
