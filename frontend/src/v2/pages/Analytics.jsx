import { useContractsList } from "../hooks/useContractsList";
import RiskOverview from "../components/analytics/RiskOverview";
import SeverityChart from "../components/analytics/SeverityChart";
import ContractsTable from "../components/analytics/ContractsTable";
import StatusPill, { STATUS_BAR, PIPELINE_STATUS_ORDER } from "../components/analytics/StatusPill";
import { Loader2, BarChart3 } from "lucide-react";

export default function Analytics() {
  const { contracts, loading, error } = useContractsList(10000);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" /> Loading analytics…
      </div>
    );
  }

  const statusCounts = contracts.reduce((acc, c) => {
    acc[c.status] = (acc[c.status] || 0) + 1;
    return acc;
  }, {});
  const statusMax = Math.max(
    ...PIPELINE_STATUS_ORDER.map((s) => statusCounts[s] || 0),
    1
  );

  return (
    <div className="w-full px-5 lg:px-8 py-5 space-y-5">
      <div className="flex items-center gap-3 rounded-xl border border-border/50 bg-gradient-to-r from-primary/5 via-card to-card px-4 py-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <BarChart3 className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Contract analytics</h1>
          <p className="text-xs text-muted-foreground">
            {contracts.length} contract{contracts.length !== 1 ? "s" : ""} · risk overview & pipeline
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-md bg-destructive/10 text-destructive text-sm px-3 py-2 border border-destructive/20">
          {error}
        </div>
      )}

      <RiskOverview contracts={contracts} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="rounded-lg border border-border/60 bg-card p-4 shadow-sm">
          <h2 className="text-sm font-semibold">Risk distribution</h2>
          <p className="text-xs text-muted-foreground mt-0.5 mb-3">Completed contracts by risk level</p>
          <SeverityChart contracts={contracts} />
        </section>

        <section className="rounded-lg border border-border/60 bg-card p-4 shadow-sm">
          <h2 className="text-sm font-semibold">Pipeline status</h2>
          <p className="text-xs text-muted-foreground mt-0.5 mb-3">Contracts in each stage</p>
          <div className="space-y-2.5">
            {PIPELINE_STATUS_ORDER.map((status) => {
              const count = statusCounts[status] || 0;
              return (
                <div key={status} className="flex items-center gap-3">
                  <StatusPill status={status} className="w-[7.5rem] justify-center shrink-0" />
                  <div className="flex-1 h-2.5 bg-muted rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full ${STATUS_BAR[status] || "bg-primary"}`}
                      style={{ width: `${(count / statusMax) * 100}%`, minWidth: count > 0 ? "4px" : 0 }}
                    />
                  </div>
                  <span className="text-xs font-semibold tabular-nums w-4 text-right">{count}</span>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <section className="rounded-lg border border-border/60 bg-card shadow-sm overflow-hidden">
        <div className="px-4 py-3 border-b border-border/50">
          <h2 className="text-sm font-semibold">All contracts</h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Open in workspace or view detailed analytics
          </p>
        </div>
        <ContractsTable contracts={contracts} />
      </section>
    </div>
  );
}
