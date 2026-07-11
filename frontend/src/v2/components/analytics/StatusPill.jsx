import { cn } from "../../lib/cn";

export const STATUS_LABEL = {
  uploaded: "Queued",
  split: "Splitting",
  awaiting_type: "Confirm type",
  classified: "Classifying",
  analyzing: "Analyzing",
  done: "Done",
  error: "Error",
  cancelled: "Cancelled",
};

/** Canonical pipeline order for analytics (every stage shown, 0 if empty). */
export const PIPELINE_STATUS_ORDER = [
  "done",
  "analyzing",
  "awaiting_type",
  "classified",
  "split",
  "uploaded",
  "error",
  "cancelled",
];

const STATUS_PILL = {
  done: "bg-emerald-500/12 text-emerald-700 border-emerald-500/25 dark:text-emerald-300",
  analyzing: "bg-blue-500/12 text-blue-700 border-blue-500/25 dark:text-blue-300",
  uploaded: "bg-slate-500/12 text-slate-600 border-slate-500/25 dark:text-slate-400",
  split: "bg-violet-500/12 text-violet-700 border-violet-500/25 dark:text-violet-300",
  classified: "bg-indigo-500/12 text-indigo-700 border-indigo-500/25 dark:text-indigo-300",
  awaiting_type: "bg-amber-500/12 text-amber-800 border-amber-500/25 dark:text-amber-300",
  error: "bg-red-500/12 text-red-700 border-red-500/25 dark:text-red-300",
  cancelled: "bg-slate-500/12 text-slate-500 border-slate-500/25 dark:text-slate-400",
};

export default function StatusPill({ status, className }) {
  const label = STATUS_LABEL[status] || status?.replace(/_/g, " ") || "Unknown";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap",
        STATUS_PILL[status] || "bg-muted text-muted-foreground border-border",
        className
      )}
    >
      {label}
    </span>
  );
}

export const STATUS_BAR = {
  done: "bg-emerald-500",
  analyzing: "bg-blue-500",
  uploaded: "bg-slate-400",
  split: "bg-violet-500",
  classified: "bg-indigo-500",
  awaiting_type: "bg-amber-500",
  error: "bg-red-500",
  cancelled: "bg-slate-500",
};
