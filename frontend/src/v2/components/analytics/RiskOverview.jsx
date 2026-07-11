import { FileText, Clock, AlertTriangle, CheckCircle2 } from "lucide-react";
import { cn } from "../../lib/cn";

const STAT_CONFIG = [
  { label: "Total contracts", key: "total", icon: FileText, accent: "text-primary bg-primary/10" },
  { label: "In progress", key: "inProgress", icon: Clock, accent: "text-amber-600 bg-amber-500/10 dark:text-amber-400" },
  { label: "High + critical", key: "highRisk", icon: AlertTriangle, accent: "text-red-600 bg-red-500/10 dark:text-red-400" },
  { label: "Completed", key: "completed", icon: CheckCircle2, accent: "text-emerald-600 bg-emerald-500/10 dark:text-emerald-400" },
];

export default function RiskOverview({ contracts }) {
  const total = contracts.length;
  const inProgress = contracts.filter(
    (c) => !["done", "error", "cancelled", "awaiting_type"].includes(c.status)
  ).length;
  const completed = contracts.filter((c) => c.status === "done").length;
  const highRisk = contracts.filter(
    (c) => c.overall_risk === "critical" || c.overall_risk === "high"
  ).length;

  const values = { total, inProgress, highRisk, completed };

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {STAT_CONFIG.map((s) => {
        const Icon = s.icon;
        return (
          <div
            key={s.label}
            className="rounded-lg border border-border/60 bg-card px-4 py-3 shadow-sm flex items-center justify-between gap-3"
          >
            <div>
              <p className="text-[11px] font-medium text-muted-foreground">{s.label}</p>
              <p className="text-2xl font-bold tabular-nums leading-tight mt-0.5">{values[s.key]}</p>
            </div>
            <div className={cn("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg", s.accent)}>
              <Icon className="h-4 w-4" />
            </div>
          </div>
        );
      })}
    </div>
  );
}
