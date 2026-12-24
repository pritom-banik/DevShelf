import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorText, refOf } from "./api";
import { DetailsPanel } from "./components/DetailsPanel";
import { JobDialog } from "./components/JobDialog";
import { UninstallDialog } from "./components/UninstallDialog";
import { Sidebar } from "./components/Sidebar";
import { ErrorBox, Spinner } from "./components/States";
import { environmentLabel, formatDateTime, pythonLabels } from "./lib/format";
import { Cleanup } from "./pages/Cleanup";
import { History } from "./pages/History";
import { Home } from "./pages/Home";
import { Install } from "./pages/Install";
import { EMPTY_FILTERS, Library, type LibraryFilters } from "./pages/Library";
import type { Collection, Item, ItemsResponse, Job, Page } from "./types";

const PAGES: Page[] = ["home", "library", "install", "cleanup", "history"];
const TITLES: Record<Page, string> = { home: "Home", library: "Library", install: "Install", cleanup: "Clean up", history: "History" };

function pageFromHash(): Page {
  const h = window.location.hash.replace(/^#\/?/, "") as Page;
  return PAGES.includes(h) ? h : "home";
}

function useTheme(): [boolean, () => void] {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  const toggle = useCallback(() => {
    setDark((d) => {
      const next = !d;
      document.documentElement.classList.toggle("dark", next);
      try {
        localStorage.setItem("devshelf-theme", next ? "dark" : "light");
      } catch {
        /* storage unavailable: theme still changes for this visit */
      }
      return next;
    });
  }, []);
  return [dark, toggle];
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromHash);
  const [dark, toggleTheme] = useTheme();
  const [data, setData] = useState<ItemsResponse | null>(null);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rescanError, setRescanError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [filters, setFilters] = useState<LibraryFilters>(EMPTY_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [jobOpen, setJobOpen] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);
  const [toRemove, setToRemove] = useState<Item | null>(null);
  const [historyKey, setHistoryKey] = useState(0);
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    api.session().then((s) => setDemo(s.demo)).catch(() => {});
  }, []);

  const load = useCallback(async () => {
    try {
      const [items, cols] = await Promise.all([api.items(showAll), api.collections()]);
      setData(items);
      setCollections(cols);
      setError(null);
      return items;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return null;
    } finally {
      setLoading(false);
    }
  }, [showAll]);

  useEffect(() => {
    load();
  }, [load]);

  // Keep refreshing while a scan runs, or while the server is unreachable.
  const scanningNow = data?.scanning ?? false;
  useEffect(() => {
    if (!scanningNow && !error) return;
    const t = window.setTimeout(load, scanningNow ? 1500 : 4000);
    return () => window.clearTimeout(t);
  }, [data, error, scanningNow, load]);

  // Pick up an action that was already running (e.g. after a page reload).
  useEffect(() => {
    api.currentJob().then((r) => r.job && r.job.rescan !== "done" && setJob(r.job)).catch(() => {});
  }, []);

  // Follow the running action until its rescan has finished.
  const jobActive = !!job && (job.status === "running" || job.rescan !== "done");
  useEffect(() => {
    if (!job || !jobActive) return;
    const t = window.setTimeout(async () => {
      try {
        const next = await api.job(job.id);
        setJob(next);
        if (next.status !== "running" && next.rescan === "done") {
          setHistoryKey((k) => k + 1);
          load();
        }
      } catch (e) {
        setJobError(errorText(e));
      }
    }, 700);
    return () => window.clearTimeout(t);
  }, [job, jobActive, load]);

  const startInstall = async (body: Parameters<typeof api.install>[0]) => {
    setJobError(null);
    try {
      setJob(await api.install(body));
      setJobOpen(true);
      return true;
    } catch (e) {
      setJobError(errorText(e));
      setJob(null);
      setJobOpen(true);
      return false;
    }
  };

  const startUninstall = async (item: Item) => {
    setJobError(null);
    setToRemove(null);
    try {
      setJob(await api.uninstall(refOf(item)));
      setSelectedId(null);
    } catch (e) {
      setJobError(errorText(e));
      setJob(null);
    }
    setJobOpen(true);
  };

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const navigate = (p: Page) => {
    window.location.hash = `/${p}`;
    setPage(p);
  };

  const rescan = async () => {
    setRescanError(null);
    try {
      await api.rescan();
      setData((d) => (d ? { ...d, scanning: true } : d));
    } catch (e) {
      setRescanError(e instanceof Error ? e.message : String(e));
    }
  };

  const pyLabels = useMemo(() => pythonLabels(data?.items ?? []), [data]);
  const selected = useMemo(() => data?.items.find((i) => i.id === selectedId) ?? null, [data, selectedId]);

  const onNoteSaved = (item: Item, note: string | null) =>
    setData((d) => (d ? { ...d, items: d.items.map((i) => (i.id === item.id ? { ...i, note } : i)) } : d));

  const pickName = (name: string) => {
    if (!selected) return;
    const match = data?.items.find(
      (i) => i.manager === selected.manager && i.environment === selected.environment && i.name.toLowerCase() === name.toLowerCase(),
    );
    if (match) setSelectedId(match.id);
  };

  const scanning = scanningNow;

  return (
    <div className="flex h-screen bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <Sidebar page={page} onNavigate={navigate} dark={dark} onToggleTheme={toggleTheme} demo={demo} />
      <main className="flex min-w-0 flex-1 flex-col overflow-y-auto">
        {demo && (
          <div role="status" className="bg-amber-600 px-8 py-2 text-center text-sm font-semibold text-white">
            DEMO MODE: everything here is sample data. Install and uninstall are simulated and never change your PC.
            Close this window and use start.bat for your real tools.
          </div>
        )}
        <header className="sticky top-0 z-20 flex items-center gap-4 border-b border-slate-200 bg-slate-50 px-8 py-4 dark:border-slate-800 dark:bg-slate-900">
          <h1 className="text-[22px] font-bold">{TITLES[page]}</h1>
          <div className="ml-auto flex items-center gap-4">
            {scanning ? (
              <Spinner label="Scanning your PC..." />
            ) : (
              data?.scanned_at && <span className="text-xs text-slate-500 dark:text-slate-400">Last scan: {formatDateTime(data.scanned_at)}</span>
            )}
            <button
              onClick={rescan}
              disabled={scanning || !!error}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <RefreshCw size={16} className={scanning ? "animate-spin" : ""} />
              Rescan
            </button>
          </div>
        </header>
        <div className="mx-auto w-full max-w-6xl space-y-4 px-8 py-6">
          {error && (
            <ErrorBox title="DevShelf's server is not answering">
              {error}. Make sure the DevShelf window opened by start.bat is still open. Retrying...
            </ErrorBox>
          )}
          {rescanError && <ErrorBox title="Rescan did not start">{rescanError}</ErrorBox>}
          {page === "home" && (
            <Home
              data={data}
              loading={loading}
              onSelect={(i) => setSelectedId(i.id)}
              onOpenLibrary={(m) => {
                setFilters({ ...EMPTY_FILTERS, manager: m });
                navigate("library");
              }}
            />
          )}
          {page === "library" && (
            <Library
              data={data}
              loading={loading}
              collections={collections}
              onCollectionsChanged={load}
              filters={filters}
              setFilters={setFilters}
              showAll={showAll}
              setShowAll={setShowAll}
              onSelect={(i) => setSelectedId(i.id)}
            />
          )}
          {page === "install" && <Install data={data} busy={jobActive} pyLabels={pyLabels} onStart={startInstall} />}
          {page === "history" && <History refreshKey={historyKey} pyLabels={pyLabels} />}
          {page === "cleanup" && (
            <Cleanup
              data={data}
              refreshKey={`${data?.scanned_at ?? ""}-${historyKey}-${data?.items.filter((i) => i.note).length ?? 0}`}
              pyLabels={pyLabels}
              actionBusy={jobActive}
              onOpen={(i) => setSelectedId(i.id)}
              onUninstall={setToRemove}
            />
          )}
          {job && !jobOpen && jobActive && (
            <button onClick={() => setJobOpen(true)} className="fixed bottom-5 right-5 z-30 rounded-full bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-lg">
              {job.action === "install" ? "Installing" : "Removing"} {job.name}... (show)
            </button>
          )}
        </div>
      </main>
      {selected && (
        <DetailsPanel
          item={selected}
          pyLabels={pyLabels}
          collections={collections}
          onCollectionsChanged={load}
          onClose={() => setSelectedId(null)}
          onNoteSaved={onNoteSaved}
          onPickName={pickName}
          onUninstall={setToRemove}
          actionBusy={jobActive}
        />
      )}
      {toRemove && (
        <UninstallDialog
          item={toRemove}
          targetLabel={environmentLabel(toRemove, pyLabels)}
          busy={jobActive}
          onCancel={() => setToRemove(null)}
          onConfirm={() => startUninstall(toRemove)}
        />
      )}
      {jobOpen && (
        <JobDialog
          job={job}
          error={jobError}
          onClose={() => setJobOpen(false)}
          onOpenHistory={() => { setJobOpen(false); navigate("history"); }}
        />
      )}
    </div>
  );
}
