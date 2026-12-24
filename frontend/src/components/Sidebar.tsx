import { BrushCleaning, History, House, Library, Moon, PackagePlus, Sun } from "lucide-react";
import type { Page } from "../types";

const NAV: { page: Page; label: string; icon: typeof House }[] = [
  { page: "home", label: "Home", icon: House },
  { page: "library", label: "Library", icon: Library },
  { page: "install", label: "Install", icon: PackagePlus },
  { page: "cleanup", label: "Clean up", icon: BrushCleaning },
  { page: "history", label: "History", icon: History },
];

export function Sidebar({ page, onNavigate, dark, onToggleTheme, demo }: {
  demo: boolean;
  page: Page;
  onNavigate: (p: Page) => void;
  dark: boolean;
  onToggleTheme: () => void;
}) {
  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-slate-200 bg-slate-50 px-3 py-5 dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-6 flex items-center gap-2 px-2">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
          <Library size={18} />
        </div>
        <div>
          <div className="text-[22px] font-bold leading-tight text-slate-900 dark:text-white">DevShelf</div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">Your dev tools, explained</div>
        </div>
      </div>
      {demo && (
        <div className="mb-4 bg-amber-600 px-3 py-2 text-center text-xs font-bold uppercase tracking-wide text-white">
          Demo mode
          <div className="text-[10px] font-medium normal-case">Sample data, no real changes</div>
        </div>
      )}
      <nav className="flex flex-col gap-1">
        {NAV.map(({ page: p, label, icon: Icon }) => {
          const active = p === page;
          return (
            <button
              key={p}
              onClick={() => onNavigate(p)}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-3 px-3 py-2.5 text-left text-sm transition-colors ${
                active
                  ? "bg-white text-[#0082f3] dark:bg-slate-800 dark:text-indigo-300"
                  : "text-slate-700 hover:text-[#0082f3] dark:text-slate-300 dark:hover:text-indigo-300"
              }`}
            >
              <Icon size={18} />
              {label}
            </button>
          );
        })}
      </nav>
      <div className="mt-auto">
        <button
          onClick={onToggleTheme}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          {dark ? <Sun size={18} /> : <Moon size={18} />}
          {dark ? "Light mode" : "Dark mode"}
        </button>
      </div>
    </aside>
  );
}
