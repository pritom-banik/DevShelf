import type { ReactNode } from "react";
import { BrushCleaning } from "lucide-react";
import { EmptyState } from "../components/States";
import type { Page } from "../types";

const INFO: Partial<Record<Page, { icon: ReactNode; title: string; text: string }>> = {
  cleanup: {
    icon: <BrushCleaning size={40} />,
    title: "Clean up arrives in Phase 5",
    text: "DevShelf will suggest items worth reviewing, with clear reasons. It will never delete anything by itself.",
  },
};

export function ComingSoon({ page }: { page: Page }) {
  const info = INFO[page];
  if (!info) return null;
  return <EmptyState icon={info.icon} title={info.title}>{info.text}</EmptyState>;
}
