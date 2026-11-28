import type { BugStatus, ConversationStatus, IdeaStatus, Priority } from "../types";

export const STATUS_META: Record<BugStatus, { label: string; dot: string }> = {
  open: { label: "Open", dot: "bg-bug" },
  in_progress: { label: "In progress", dot: "bg-chat" },
  resolved: { label: "Resolved", dot: "bg-pine-500" },
  closed: { label: "Closed", dot: "bg-muted" },
};

export const PRIORITY_META: Record<Priority, { label: string; className: string; rank: number }> = {
  critical: { label: "Critical", className: "bg-bug text-white", rank: 0 },
  high: { label: "High", className: "bg-[#fbe4e4] text-[#a12d2d]", rank: 1 },
  medium: { label: "Medium", className: "bg-[#fbf1dc] text-[#87590a]", rank: 2 },
  low: { label: "Low", className: "bg-canvas text-ink-2", rank: 3 },
};

export const IDEA_META: Record<IdeaStatus, { label: string; className: string }> = {
  new: { label: "Under review", className: "bg-[#eaecfb] text-chat" },
  planned: { label: "Planned", className: "bg-pine-50 text-pine-700" },
  in_progress: { label: "In progress", className: "bg-[#fbf1dc] text-[#87590a]" },
  done: { label: "Shipped", className: "bg-pine-600 text-white" },
  declined: { label: "Not planned", className: "bg-canvas text-muted" },
};

export const CONVO_LABEL: Record<ConversationStatus, string> = { open: "Needs reply", waiting: "Waiting on user", closed: "Closed" };

export const selectClass =
  "h-9 rounded-lg border border-line bg-white px-2.5 text-sm text-ink focus:border-pine-600 focus:outline-none focus:ring-3 focus:ring-pine-100";
export const inputClass =
  "w-full rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink focus:border-pine-600 focus:outline-none focus:ring-3 focus:ring-pine-100";
export const btnPrimary =
  "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-pine-600 px-3.5 text-sm font-semibold text-white hover:bg-pine-700 disabled:opacity-50";
export const btnSecondary =
  "inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-line bg-white px-3.5 text-sm font-medium text-ink hover:bg-canvas disabled:opacity-50";

export function timeAgo(iso: string | number) {
  const t = typeof iso === "number" ? iso : new Date(iso).getTime();
  const s = Math.max(1, Math.round((Date.now() - t) / 1000));
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.round(h / 24);
  if (d < 30) return `${d}d ago`;
  return new Date(t).toLocaleDateString();
}

export function clockTime(ms: number) {
  return new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function minutesLabel(min: number | null) {
  if (min === null) return "—";
  if (min < 60) return `${Math.round(min)} min`;
  return `${(min / 60).toFixed(1)} h`;
}

export interface ReplayHandle {
  /** Jump to an absolute timestamp (ms since epoch) inside the recording. */
  seekTo: (timestamp: number) => void;
}
