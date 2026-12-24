export type Kind = "language" | "compiler" | "tool" | "library" | "extension";
export type Confidence = "known" | "estimated" | "unknown";
export type Status = "installed" | "not_installed" | "error";

export interface Item {
  id: string;
  name: string;
  kind: Kind;
  manager: string;
  environment: string;
  version: string | null;
  location: string | null;
  size: number | null;
  description: string | null;
  docs_url: string | null;
  installed_at: string | null;
  installed_confidence: Confidence;
  last_used_at: string | null;
  last_used_confidence: Confidence;
  removable: boolean;
  status: Status;
  requires: string[];
  required_by: string[];
  is_dev: boolean;
  extra: Record<string, unknown>;
  note: string | null;
  collections: string[];
  collection_ids: number[];
}

export interface ScannerReport {
  name: string;
  status: "ok" | "not_installed" | "error" | "timeout";
  message: string | null;
  count: number;
  seconds: number;
}

export interface ItemsResponse {
  scanned_at: string | null;
  scanning: boolean;
  items: Item[];
  hidden_winget: number;
  scanners: ScannerReport[];
}

export interface Collection {
  id: number;
  name: string;
  count: number;
}

export type Page = "home" | "library" | "install" | "cleanup" | "history";

export interface LookupResult {
  manager: "pip" | "npm";
  name: string;
  version: string | null;
  description: string | null;
  url: string;
  docs_url: string | null;
  requires_python: string | null;
}

export interface Job {
  id: string;
  action: "install" | "uninstall";
  manager: string;
  environment: string;
  name: string;
  version: string | null;
  reason: string | null;
  target_label: string;
  status: "running" | "success" | "failed";
  started_at: number;
  finished_at: number | null;
  summary: string | null;
  command: string[];
  log: string;
  returncode: number | null;
  rescan: "pending" | "running" | "done" | "skipped";
}

export interface HistoryEntry {
  id: number;
  ts: number;
  action: string;
  manager: string;
  environment: string;
  name: string;
  version: string | null;
  status: string;
  summary: string | null;
  details: string | null;
  reason: string | null;
}
