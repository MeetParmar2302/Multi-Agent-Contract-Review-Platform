import { Badge } from "../ui/badge";

const SEVERITY_VARIANT = {
  critical: "critical",
  high: "high",
  medium: "medium",
  low: "low",
  none: "secondary",
};

export default function SummaryCard({ summary }) {
  if (!summary) return null;
  const counts = summary.counts_by_severity || {};

  return (
    <div className="rounded-xl border border-border/50 bg-card p-4 space-y-3 shadow-sm w-full max-w-2xl">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h3 className="font-semibold text-sm">Executive Summary</h3>
          {summary.overall_risk && (
            <p className="text-[11px] text-muted-foreground mt-0.5 capitalize">
              Overall assessment: {summary.overall_risk} risk
            </p>
          )}
        </div>
        {summary.overall_risk && (
          <Badge variant={SEVERITY_VARIANT[summary.overall_risk] || "secondary"} className="capitalize text-[10px]">
            {summary.overall_risk}
          </Badge>
        )}
      </div>

      <div className="grid grid-cols-4 gap-1.5">
        {["critical", "high", "medium", "low"].map((s) => (
          <div key={s} className="text-center rounded-lg border border-border/40 py-2 bg-muted/20">
            <div className="text-lg font-bold tabular-nums">{counts[s] ?? 0}</div>
            <div className="text-[9px] uppercase tracking-wide text-muted-foreground">{s}</div>
          </div>
        ))}
      </div>

      {summary.overview && (
        <div>
          <p className="text-[11px] font-medium text-muted-foreground mb-1">Overview</p>
          <p className="text-xs leading-relaxed">{summary.overview}</p>
        </div>
      )}

      {summary.key_risks?.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium text-muted-foreground">Key risks</p>
          {summary.key_risks.map((r, i) => (
            <div key={i} className="rounded-lg border border-border/40 p-2.5 bg-muted/10">
              <div className="flex items-center gap-2 mb-0.5 flex-wrap">
                <Badge variant={SEVERITY_VARIANT[r.severity] || "secondary"} className="text-[9px] capitalize">
                  {r.severity}
                </Badge>
                {r.clause_label && (
                  <span className="text-[10px] text-muted-foreground">{r.clause_label}</span>
                )}
              </div>
              <p className="text-xs font-medium">{r.title}</p>
              <p className="text-[11px] text-muted-foreground mt-0.5 leading-snug">{r.summary}</p>
            </div>
          ))}
        </div>
      )}

      {summary.recommendations?.length > 0 && (
        <div>
          <p className="text-[11px] font-medium text-muted-foreground mb-1">Recommendations</p>
          <ul className="text-xs space-y-0.5 list-disc pl-4 text-muted-foreground leading-snug">
            {summary.recommendations.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap gap-2 text-[11px] text-muted-foreground pt-1 border-t border-border/40">
        {summary.total_risks != null && <span>{summary.total_risks} risks</span>}
      </div>
    </div>
  );
}
