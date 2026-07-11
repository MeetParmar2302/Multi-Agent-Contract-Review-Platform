import { Link } from "react-router-dom";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { BarChart3, AlertTriangle, CheckCircle2, FileWarning } from "lucide-react";
import { cn } from "../../lib/cn";

const SEV = { critical: "critical", high: "high", medium: "medium", low: "low" };

export default function ContractAnalyticsPanel({ contract, compact = false }) {
  if (!contract) return null;

  const summary = contract.executive_summary;
  const counts = summary?.counts_by_severity || {};
  const risks = contract.findings?.filter((f) => f.is_risk) || [];
  const missing = risks.filter((f) => f.is_missing_clause).length;
  const weak = risks.filter((f) => f.is_weak_clause).length;
  const clauseRisks = risks.length - missing - weak;

  if (!summary && contract.status !== "done") {
    return (
      <div className={cn("border-b border-border/50 px-4 py-3", compact && "px-3 py-2")}>
        <p className="text-xs text-muted-foreground">Analytics available when review completes.</p>
      </div>
    );
  }

  return (
    <div className={cn("border-b border-border/50 bg-muted/20", compact ? "p-3" : "p-4")}>
      <div className="flex items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-primary" />
          <span className="text-xs font-semibold">Contract analytics</span>
        </div>
        {summary?.overall_risk && (
          <Badge variant={SEV[summary.overall_risk] || "secondary"} className="text-[10px] capitalize">
            {summary.overall_risk}
          </Badge>
        )}
      </div>

      <div className="grid grid-cols-4 gap-1.5 mb-3">
        {["critical", "high", "medium", "low"].map((s) => (
          <div key={s} className="rounded-lg bg-background/80 border border-border/40 py-2 text-center">
            <div className="text-lg font-bold tabular-nums">{counts[s] ?? 0}</div>
            <div className="text-[9px] uppercase text-muted-foreground tracking-wide">{s.slice(0, 4)}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-2 text-center mb-3">
        <Stat icon={AlertTriangle} label="Clause risks" value={clauseRisks} />
        <Stat icon={FileWarning} label="Missing" value={missing} />
        <Stat icon={CheckCircle2} label="Weak" value={weak} />
      </div>

      <div className="flex gap-2 text-[10px] text-muted-foreground mb-2">
        <span>{contract.clauses?.length ?? 0} clauses</span>
        <span>·</span>
        <span>{summary?.total_risks ?? risks.length} total risks</span>
        {contract.contract_type && (
          <>
            <span>·</span>
            <span>{contract.contract_type}</span>
          </>
        )}
      </div>

      <Button variant="outline" size="sm" className="w-full h-8 text-xs rounded-lg" asChild>
        <Link to={`/analytics/${contract.id}`}>Full analytics →</Link>
      </Button>
    </div>
  );
}

function Stat({ icon: Icon, label, value }) {
  return (
    <div className="rounded-lg bg-background/60 border border-border/30 py-2 px-1">
      <Icon className="h-3.5 w-3.5 mx-auto text-muted-foreground mb-0.5" />
      <div className="text-sm font-semibold tabular-nums">{value}</div>
      <div className="text-[9px] text-muted-foreground">{label}</div>
    </div>
  );
}
