import { CircleCheck, CircleX, LoaderCircle } from "lucide-react";
import { useEffect, useRef } from "react";
import type { Job } from "../types";
import { btn, Modal } from "./Modal";

function Step({ done, active, label }: { done: boolean; active: boolean; label: string }) {
  return (
    <li className="flex items-center gap-2 text-sm">
      {done ? (
        <CircleCheck size={18} className="text-emerald-600 dark:text-emerald-400" />
      ) : active ? (
        <LoaderCircle size={18} className="animate-spin text-indigo-600 dark:text-indigo-400" />
      ) : (
        <span className="h-[18px] w-[18px] rounded-full border-2 border-slate-300 dark:border-slate-600" />
      )}
      <span className={done || active ? "text-slate-800 dark:text-slate-100" : "text-slate-400"}>{label}</span>
    </li>
  );
}

export function JobDialog({ job, error, onClose, onOpenHistory }: {
  job: Job | null;
  error: string | null;
  onClose: () => void;
  onOpenHistory: () => void;
}) {
  const logRef = useRef<HTMLPreElement>(null);
  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [job?.log]);

  const verb = job?.action === "uninstall" ? "Removing" : "Installing";
  const running = !!job && job.status === "running";
  const finished = !job || (job.status !== "running" && job.rescan === "done");
  const title = job ? `${verb} ${job.name}` : error ? "Could not start" : "Starting...";

  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          {finished && job && <button onClick={onOpenHistory} className={btn.ghost}>Open History</button>}
          <button onClick={onClose} className={finished ? btn.primary : btn.ghost}>{finished ? "Done" : "Hide (keeps running)"}</button>
        </>
      }
    >
      {error && <div className="mb-3 rounded-lg bg-red-50 p-3 text-sm text-red-800 dark:bg-red-500/10 dark:text-red-200">{error}</div>}
      {job && (
        <>
          <ol className="space-y-2">
            <Step done={!running} active={running} label={`${verb === "Removing" ? "Removing from" : "Installing into"} ${job.target_label}`} />
            <Step done={job.rescan === "done"} active={!running && job.rescan !== "done"} label="Updating your library (rescan)" />
          </ol>

          {job.status !== "running" && (
            <div className={`mt-4 flex gap-3 rounded-xl p-4 text-sm ${
              job.status === "success"
                ? "bg-emerald-50 text-emerald-900 dark:bg-emerald-500/10 dark:text-emerald-200"
                : "bg-red-50 text-red-900 dark:bg-red-500/10 dark:text-red-200"
            }`}>
              {job.status === "success" ? <CircleCheck size={20} className="shrink-0" /> : <CircleX size={20} className="shrink-0" />}
              <div>
                <div className="font-semibold">{job.status === "success" ? "Done" : "It did not work"}</div>
                <div className="mt-0.5">{job.summary}</div>
                {job.status === "success" && job.action === "install" && job.reason && (
                  <div className="mt-1 opacity-80">Your reason was saved as its note.</div>
                )}
              </div>
            </div>
          )}

          <details className="mt-4 rounded-lg border border-slate-200 dark:border-slate-800" open={job.status === "failed"}>
            <summary className="cursor-pointer px-3 py-2 text-sm font-medium text-slate-600 dark:text-slate-300">Technical details</summary>
            <div className="border-t border-slate-200 px-3 py-2 dark:border-slate-800">
              <div className="mb-1 text-xs text-slate-500">Command (run without a shell):</div>
              <code className="block break-all rounded bg-slate-100 p-2 text-xs dark:bg-slate-800">{job.command.join(" ")}</code>
              <div className="mb-1 mt-2 text-xs text-slate-500">Output{job.returncode != null ? ` (exit code ${job.returncode})` : ""}:</div>
              <pre ref={logRef} className="max-h-64 overflow-auto whitespace-pre-wrap break-all rounded bg-slate-950 p-2 text-[11px] leading-snug text-slate-100">
                {job.log || (running ? "Waiting for output..." : "(no output)")}
              </pre>
            </div>
          </details>
        </>
      )}
    </Modal>
  );
}
