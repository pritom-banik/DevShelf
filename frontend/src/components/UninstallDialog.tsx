import { TriangleAlert } from "lucide-react";
import { useState } from "react";
import { displayName } from "../lib/format";
import type { Item } from "../types";
import { btn, Modal } from "./Modal";

export function UninstallDialog({ item, targetLabel, onCancel, onConfirm, busy }: {
  item: Item;
  targetLabel: string;
  onCancel: () => void;
  onConfirm: () => void;
  busy: boolean;
}) {
  const needed = item.required_by;
  const [understood, setUnderstood] = useState(needed.length === 0);
  return (
    <Modal
      title={`Uninstall ${displayName(item)}?`}
      onClose={onCancel}
      footer={
        <>
          <button onClick={onCancel} className={btn.ghost}>Cancel</button>
          <button onClick={onConfirm} disabled={!understood || busy} className={btn.danger}>Uninstall</button>
        </>
      }
    >
      <p className="text-sm text-slate-700 dark:text-slate-300">
        This removes <b>{item.name}</b>{item.version ? ` ${item.version}` : ""} from <b>{targetLabel}</b> using {item.manager}. It changes your PC.
      </p>
      {needed.length > 0 ? (
        <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-100">
          <div className="flex items-center gap-2 font-semibold">
            <TriangleAlert size={18} /> {needed.length} installed package{needed.length > 1 ? "s" : ""} need{needed.length > 1 ? "" : "s"} this
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {needed.map((n) => <span key={n} className="rounded-md bg-amber-100 px-1.5 py-0.5 text-xs font-medium dark:bg-amber-500/20">{n}</span>)}
          </div>
          <p className="mt-2">They may stop working after this is removed.</p>
          <label className="mt-3 flex items-center gap-2 font-medium">
            <input type="checkbox" checked={understood} onChange={(e) => setUnderstood(e.target.checked)} className="accent-amber-600" />
            I understand, remove it anyway
          </label>
        </div>
      ) : (
        <p className="mt-3 text-sm text-slate-600 dark:text-slate-400">Nothing else in {targetLabel} depends on it.</p>
      )}
      {item.manager === "pip" && item.requires.length > 0 && (
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
          pip removes only this package. Packages it brought along ({item.requires.slice(0, 5).join(", ")}{item.requires.length > 5 ? ", ..." : ""}) stay installed.
        </p>
      )}
    </Modal>
  );
}
