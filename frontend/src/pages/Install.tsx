import { ExternalLink, Info, PackageSearch, Search } from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { api, errorText } from "../api";
import { btn, Modal } from "../components/Modal";
import { ErrorBox, Spinner } from "../components/States";
import { canonical } from "../lib/format";
import { nameProblem } from "../lib/names";
import type { Item, ItemsResponse, LookupResult } from "../types";

type Manager = "pip" | "npm";

const inputCls =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100";

function Card({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
      <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-900 dark:text-white">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs text-white">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

export function Install({ data, busy, pyLabels, onStart }: {
  data: ItemsResponse | null;
  busy: boolean;
  pyLabels: Map<string, string>;
  onStart: (body: { manager: Manager; name: string; version: string | null; reason: string; python: string | null }) => Promise<boolean>;
}) {
  const items = data?.items ?? [];
  const pythons = useMemo(
    () => items.filter((i) => i.manager === "system" && i.extra?.tool_key === "python" && i.status === "installed"),
    [items],
  );
  const npmFound = items.some((i) => i.extra?.tool_key === "node" && i.status === "installed");

  const [manager, setManager] = useState<Manager>("pip");
  const [python, setPython] = useState("");
  const [name, setName] = useState("");
  const [found, setFound] = useState<LookupResult | null>(null);
  const [lookingUp, setLookingUp] = useState(false);
  const [lookupError, setLookupError] = useState("");
  const [reason, setReason] = useState("");
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    if (!python && pythons.length) setPython((pythons.find((p) => p.extra?.default) ?? pythons[0]).environment);
  }, [pythons, python]);

  const problem = nameProblem(manager, name);
  const pyLabel = pyLabels.get(python.toLowerCase()) ?? "Python";
  const targetLabel = manager === "pip" ? pyLabel : "global npm";
  const already: Item | undefined = found
    ? items.find((i) => i.manager === manager && (manager === "npm" || i.environment.toLowerCase() === python.toLowerCase())
        && canonical(manager, i.name) === canonical(manager, found.name))
    : undefined;

  const reset = () => {
    setFound(null);
    setLookupError("");
  };

  async function doLookup() {
    if (!name.trim() || problem) return;
    setLookingUp(true);
    reset();
    try {
      setFound(await api.lookup(manager, name.trim()));
    } catch (e) {
      setLookupError(errorText(e));
    } finally {
      setLookingUp(false);
    }
  }

  async function confirm() {
    if (!found) return;
    const ok = await onStart({ manager, name: found.name, version: found.version, reason: reason.trim(), python: manager === "pip" ? python : null });
    setConfirming(false);
    if (ok) {
      setName("");
      setReason("");
      reset();
    }
  }

  return (
    <div className="max-w-3xl space-y-4">
      <div className="flex gap-2 rounded-xl bg-slate-100 p-3 text-sm text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
        <Info size={16} className="mt-0.5 shrink-0" />
        DevShelf installs pip packages and global npm packages only. winget apps, VS Code extensions and the languages
        themselves are view-only here, so DevShelf never changes them.
      </div>
      {busy && <ErrorBox title="An install or uninstall is running">Wait for it to finish before starting another one.</ErrorBox>}

      <Card n={1} title="Choose where to install">
        <div className="grid grid-cols-2 gap-3">
          {(["pip", "npm"] as Manager[]).map((m) => (
            <button
              key={m}
              onClick={() => { setManager(m); reset(); }}
              className={`rounded-xl border p-3 text-left transition ${
                manager === m ? "border-indigo-500 bg-indigo-50 ring-2 ring-indigo-500/20 dark:bg-indigo-500/10" : "border-slate-200 hover:border-indigo-300 dark:border-slate-700"
              }`}
            >
              <div className="font-semibold text-slate-900 dark:text-white">{m === "pip" ? "pip" : "npm (global)"}</div>
              <div className="text-xs text-slate-500 dark:text-slate-400">{m === "pip" ? "Python packages from PyPI" : "JavaScript tools from npm"}</div>
            </button>
          ))}
        </div>
        {manager === "pip" && (
          <div className="mt-3">
            <label htmlFor="py" className="mb-1 block text-sm font-medium text-slate-700 dark:text-slate-200">Python version</label>
            {pythons.length ? (
              <select id="py" value={python} onChange={(e) => { setPython(e.target.value); reset(); }} className={inputCls}>
                {pythons.map((p) => (
                  <option key={p.id} value={p.environment}>
                    {pyLabels.get(p.environment.toLowerCase()) ?? `Python ${p.version}`}{p.extra?.default ? " (default)" : ""} - {p.environment}
                  </option>
                ))}
              </select>
            ) : (
              <p className="text-sm text-red-600 dark:text-red-300">No Python was found. Install Python first, then press Rescan.</p>
            )}
          </div>
        )}
        {manager === "npm" && !npmFound && <p className="mt-3 text-sm text-red-600 dark:text-red-300">Node.js and npm were not found on this PC.</p>}
      </Card>

      <Card n={2} title="Find the exact package">
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); doLookup(); }}>
          <input
            value={name}
            onChange={(e) => { setName(e.target.value); reset(); }}
            placeholder={manager === "pip" ? "e.g. requests" : "e.g. typescript"}
            aria-label="Package name"
            className={inputCls}
            spellCheck={false}
            autoComplete="off"
          />
          <button disabled={!name.trim() || !!problem || lookingUp} className={`${btn.primary} inline-flex shrink-0 items-center gap-2`}>
            <Search size={16} /> Look up
          </button>
        </form>
        {problem && <p className="mt-2 text-sm text-red-600 dark:text-red-300">{problem}</p>}
        {lookingUp && <div className="mt-3"><Spinner label={`Asking ${manager === "pip" ? "PyPI" : "npm"}...`} /></div>}
        {lookupError && <div className="mt-3"><ErrorBox title="Not found">{lookupError}</ErrorBox></div>}
        {found && (
          <div className="mt-4 rounded-xl border border-slate-200 p-4 dark:border-slate-700">
            <div className="flex items-start gap-3">
              <PackageSearch size={22} className="mt-0.5 shrink-0 text-indigo-600 dark:text-indigo-400" />
              <div className="min-w-0 flex-1">
                <div className="font-semibold text-slate-900 dark:text-white">
                  {found.name} <span className="font-normal text-slate-500">{found.version}</span>
                </div>
                <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-300">{found.description ?? "This package has no description."}</p>
                <div className="mt-2 flex flex-wrap gap-4 text-sm">
                  <a href={found.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline dark:text-indigo-400">
                    {manager === "pip" ? "View on PyPI" : "View on npm"} <ExternalLink size={13} />
                  </a>
                  {found.docs_url && (
                    <a href={found.docs_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline dark:text-indigo-400">
                      Documentation <ExternalLink size={13} />
                    </a>
                  )}
                </div>
                {found.requires_python && <p className="mt-2 text-xs text-slate-500">Needs Python {found.requires_python}</p>}
                {canonical(manager, found.name) !== canonical(manager, name.trim()) && (
                  <p className="mt-2 text-xs text-amber-700 dark:text-amber-300">The registry calls this package "{found.name}".</p>
                )}
                {already && (
                  <p className="mt-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
                    Already installed in {targetLabel} (version {already.version ?? "unknown"}).
                    {already.version !== found.version ? ` Installing will change it to ${found.version}.` : " Installing again will reinstall the same version."}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
      </Card>

      <Card n={3} title="Why do you need this?">
        <textarea
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          maxLength={2000}
          rows={3}
          placeholder="e.g. My teacher asked us to use it for Lab 3"
          aria-label="Why do you need this?"
          className={inputCls}
        />
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">This becomes the package's note, so you remember later.</p>
        <div className="mt-4 flex justify-end">
          <button
            onClick={() => setConfirming(true)}
            disabled={!found || !reason.trim() || busy || (manager === "pip" && !python)}
            className={btn.primary}
          >
            Install...
          </button>
        </div>
      </Card>

      {confirming && found && (
        <Modal
          title="Install this package?"
          onClose={() => setConfirming(false)}
          footer={
            <>
              <button onClick={() => setConfirming(false)} className={btn.ghost}>Cancel</button>
              <button onClick={confirm} disabled={busy} className={btn.primary}>Install</button>
            </>
          }
        >
          <dl className="space-y-2 text-sm">
            <div className="flex gap-2"><dt className="w-24 text-slate-500">Package</dt><dd className="font-medium">{found.name} {found.version}</dd></div>
            <div className="flex gap-2"><dt className="w-24 text-slate-500">Into</dt><dd className="font-medium">{targetLabel}</dd></div>
            <div className="flex gap-2"><dt className="w-24 text-slate-500">Using</dt><dd className="font-medium">{manager === "pip" ? "pip" : "npm install -g"}</dd></div>
            <div className="flex gap-2"><dt className="w-24 text-slate-500">Reason</dt><dd>{reason.trim()}</dd></div>
          </dl>
          <p className="mt-4 text-sm text-slate-600 dark:text-slate-400">
            This downloads the package from {manager === "pip" ? "PyPI" : "npm"} and changes your PC. Packages it needs may be installed too.
          </p>
        </Modal>
      )}
    </div>
  );
}
