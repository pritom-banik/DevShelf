import type { Confidence, Item, Kind } from "../types";

export function formatSize(bytes: number | null | undefined): string {
  if (bytes == null) return "Unknown";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let v = bytes / 1024;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v < 10 ? v.toFixed(1) : Math.round(v)} ${units[i]}`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "Unknown";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "Unknown";
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "never";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "unknown" : d.toLocaleString();
}

export const MANAGER_LABELS: Record<string, string> = {
  system: "System",
  pip: "pip",
  npm: "npm",
  winget: "winget",
  vscode: "VS Code",
};

export const KIND_LABELS: Record<Kind, string> = {
  language: "Language",
  compiler: "Compiler",
  tool: "Tool",
  library: "Library",
  extension: "Extension",
};

export const CONFIDENCE_HELP: Record<Confidence, string> = {
  known: "Recorded by DevShelf or by the tool itself, so this date is reliable.",
  estimated: "Based only on file dates, which can change when files are copied or updated.",
  unknown: "No reliable record exists, so DevShelf does not guess.",
};

export function managerLabel(m: string): string {
  return MANAGER_LABELS[m] ?? m;
}

export function displayName(item: Item): string {
  const dn = item.extra?.display_name;
  return typeof dn === "string" && dn ? dn : item.name;
}

/** Short, unique labels for each Python, keyed by its executable path. */
export function pythonLabels(items: Item[]): Map<string, string> {
  const pys = items.filter((i) => i.manager === "system" && i.extra?.tool_key === "python" && i.status === "installed");
  const counts = new Map<string, number>();
  pys.forEach((p) => counts.set(p.version ?? "", (counts.get(p.version ?? "") ?? 0) + 1));
  const out = new Map<string, string>();
  for (const p of pys) {
    let label = `Python ${p.version ?? "?"}`;
    if ((counts.get(p.version ?? "") ?? 0) > 1) {
      const parts = p.environment.split(/[\\/]/).filter(Boolean);
      label += ` (${parts.slice(-3, -1).join("\\")})`;
    }
    out.set(p.environment.toLowerCase(), label);
  }
  return out;
}

/** Where an item lives, in plain words. */
export function environmentLabel(item: Item, pyLabels?: Map<string, string>): string {
  if (item.manager === "pip") {
    const known = pyLabels?.get(item.environment.toLowerCase());
    if (known) return known;
    const v = item.extra?.python_version;
    return typeof v === "string" ? `Python ${v}` : item.environment;
  }
  if (item.manager === "npm") return "Global npm";
  if (item.manager === "vscode") return "VS Code (your user)";
  if (item.manager === "winget") return "Windows";
  return item.location ?? "";
}

export function searchText(item: Item): string {
  return [item.name, displayName(item), item.description, item.extra?.winget_id, item.note, ...(item.collections ?? [])]
    .filter((x) => typeof x === "string")
    .join(" ")
    .toLowerCase();
}

export function canonical(manager: string, name: string): string {
  const n = name.trim().toLowerCase();
  return manager === "pip" ? n.replace(/[-_.]+/g, "-") : n;
}
