export default function SeverityChart({ contracts }) {
  const counts = { critical: 0, high: 0, medium: 0, low: 0, none: 0 };
  for (const c of contracts) {
    if (c.status === "done" && c.overall_risk) {
      counts[c.overall_risk] = (counts[c.overall_risk] || 0) + 1;
    }
  }
  const max = Math.max(...Object.values(counts), 1);
  const colors = {
    critical: "bg-red-500",
    high: "bg-orange-500",
    medium: "bg-yellow-500",
    low: "bg-sky-500",
    none: "bg-slate-300",
  };

  return (
    <div className="space-y-2.5">
      {Object.entries(counts).map(([severity, count]) => (
        <div key={severity} className="flex items-center gap-3">
          <span className="text-xs w-16 capitalize text-muted-foreground">{severity}</span>
          <div className="flex-1 h-2.5 bg-muted rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${colors[severity]}`}
              style={{ width: `${(count / max) * 100}%`, minWidth: count > 0 ? "6px" : 0 }}
            />
          </div>
          <span className="text-xs font-medium tabular-nums w-4 text-right">{count}</span>
        </div>
      ))}
    </div>
  );
}
