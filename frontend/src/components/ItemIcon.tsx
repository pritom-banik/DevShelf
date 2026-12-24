import { Box, Code, Cpu, Package, Puzzle, Wrench } from "lucide-react";
import type { Item } from "../types";

// Simple monogram tiles (not trademark logos) for well-known tools.
const MONOGRAMS: Record<string, { text: string; cls: string }> = {
  python: { text: "Py", cls: "bg-sky-600 text-yellow-200" },
  node: { text: "JS", cls: "bg-green-600 text-white" },
  java: { text: "Jv", cls: "bg-orange-600 text-white" },
  gcc: { text: "C", cls: "bg-slate-600 text-white" },
  gpp: { text: "C++", cls: "bg-blue-700 text-white" },
  clang: { text: "Cl", cls: "bg-zinc-700 text-white" },
  dotnet: { text: ".N", cls: "bg-violet-700 text-white" },
  go: { text: "Go", cls: "bg-cyan-500 text-white" },
  rust: { text: "Rs", cls: "bg-amber-800 text-white" },
  php: { text: "php", cls: "bg-indigo-500 text-white" },
  ruby: { text: "Rb", cls: "bg-red-600 text-white" },
  git: { text: "Git", cls: "bg-orange-500 text-white" },
};

const KIND_ICON = { language: Code, compiler: Cpu, tool: Wrench, library: Package, extension: Puzzle };
const KIND_TINT: Record<string, string> = {
  language: "bg-violet-100 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300",
  compiler: "bg-slate-200 text-slate-700 dark:bg-slate-500/20 dark:text-slate-300",
  tool: "bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300",
  library: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  extension: "bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-500/15 dark:text-fuchsia-300",
};

export function ItemIcon({ item, size = "md" }: { item: Item; size?: "sm" | "md" | "lg" }) {
  const dim = size === "lg" ? "h-12 w-12 text-base" : size === "sm" ? "h-8 w-8 text-[11px]" : "h-10 w-10 text-sm";
  const iconSize = size === "lg" ? 24 : size === "sm" ? 16 : 20;
  const key = typeof item.extra?.tool_key === "string" ? item.extra.tool_key : "";
  const faded = item.status === "not_installed" ? "opacity-40 grayscale" : "";
  const mono = MONOGRAMS[key];
  if (mono) {
    return (
      <div className={`${dim} ${mono.cls} ${faded} flex shrink-0 items-center justify-center rounded-xl font-bold`} aria-hidden>
        {mono.text}
      </div>
    );
  }
  const Icon = KIND_ICON[item.kind] ?? Box;
  return (
    <div className={`${dim} ${KIND_TINT[item.kind] ?? KIND_TINT.tool} ${faded} flex shrink-0 items-center justify-center rounded-xl`} aria-hidden>
      <Icon size={iconSize} />
    </div>
  );
}
