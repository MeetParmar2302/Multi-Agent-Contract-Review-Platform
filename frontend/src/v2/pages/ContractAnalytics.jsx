import { useEffect, useMemo, useState, useCallback, useRef } from "react";
import { useParams, Link } from "react-router-dom";
import { api } from "../../lib/api";
import { formatDateTime } from "../lib/formatDate";
import { Loader2, ArrowLeft, X, MessageSquare, ChevronRight, FileDown } from "lucide-react";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import StatusPill from "../components/analytics/StatusPill";
import ResizeHandle, { loadPanelWidth, savePanelWidth } from "../components/layout/ResizeHandle";
import { cn } from "../lib/cn";

const STORAGE_KEY = "v2-contract-analytics-split";
const DEFAULT_SPLIT = 52;
const MIN_SPLIT = 28;
const MAX_SPLIT = 72;

const SEV = { critical: "critical", high: "high", medium: "medium", low: "low" };
const SEV_CHIP = {
  critical: "bg-red-500/12 text-red-700 border-red-500/30 dark:text-red-300",
  high: "bg-orange-500/12 text-orange-700 border-orange-500/30 dark:text-orange-300",
  medium: "bg-yellow-500/12 text-yellow-800 border-yellow-500/30 dark:text-yellow-300",
  low: "bg-sky-500/12 text-sky-700 border-sky-500/30 dark:text-sky-300",
};
const AGENTS = [
  { id: "all", label: "All categories" },
  { id: "legal", label: "Legal" },
  { id: "compliance", label: "Compliance" },
  { id: "financial", label: "Financial" },
  { id: "missing", label: "Missing clauses" },
];
const SEVERITIES = [
  { id: "all", label: "All levels" },
  { id: "critical", label: "Critical" },
  { id: "high", label: "High" },
  { id: "medium", label: "Medium" },
  { id: "low", label: "Low" },
];
const SUMMARY_TABS = [
  { id: "overview", label: "Overview" },
  { id: "risks", label: "Key risks" },
  { id: "recs", label: "Recommendations" },
];

function FilterChip({ active, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "px-2 py-0.5 rounded-full text-[10px] font-medium border transition-colors",
        active
          ? "bg-primary text-primary-foreground border-primary shadow-sm"
          : "bg-background text-muted-foreground border-border/60 hover:border-primary/30 hover:text-foreground"
      )}
    >
      {children}
    </button>
  );
}

const OVERVIEW_PREVIEW_LIMIT = 3;

function KeyRiskPreview({ risk }) {
  return (
    <div className="rounded-md border border-border/50 p-2 bg-muted/10">
      <div className="flex items-center gap-1.5 mb-0.5 min-w-0">
        <Badge variant={SEV[risk.severity] || "secondary"} className="text-[9px] capitalize shrink-0">
          {risk.severity}
        </Badge>
        {risk.clause_label && (
          <span className="text-[10px] text-muted-foreground truncate">{risk.clause_label}</span>
        )}
      </div>
      <p className="text-[11px] font-medium leading-snug">{risk.title}</p>
      {risk.summary && (
        <p className="text-[10px] text-muted-foreground mt-0.5 leading-snug line-clamp-2">{risk.summary}</p>
      )}
    </div>
  );
}

function SummaryTabNavLink({ tabId, tabLabel, totalCount, shownCount, onNavigate }) {
  if (totalCount === 0 || totalCount <= shownCount) return null;

  const remaining = totalCount - shownCount;

  return (
    <button
      type="button"
      onClick={() => onNavigate(tabId)}
      className="mt-2 flex w-full items-center justify-between gap-2 rounded-md border border-dashed border-primary/30 bg-primary/5 px-2.5 py-2 text-left transition-colors hover:bg-primary/10 hover:border-primary/45 group"
      aria-label={`Switch to ${tabLabel} tab`}
    >
      <span className="text-[10px] text-muted-foreground">
        <span className="font-medium text-foreground">{remaining} more</span>
        {" in "}
        <span className="font-medium text-foreground">{tabLabel}</span>
      </span>
      <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-primary shrink-0">
        Open tab
        <ChevronRight className="h-3.5 w-3.5 group-hover:translate-x-0.5 transition-transform" />
      </span>
    </button>
  );
}

export default function ContractAnalytics() {
  const { contractId } = useParams();
  const containerRef = useRef(null);
  const [contract, setContract] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [agentFilter, setAgentFilter] = useState("all");
  const [severityFilter, setSeverityFilter] = useState("all");
  const [activeTab, setActiveTab] = useState("overview");
  const [splitPct, setSplitPct] = useState(() => loadPanelWidth(STORAGE_KEY, DEFAULT_SPLIT));
  const [exportingPdf, setExportingPdf] = useState(false);

  useEffect(() => {
    api(`/api/contracts/${contractId}`)
      .then(setContract)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [contractId]);

  const onResize = useCallback((delta) => {
    const width = containerRef.current?.offsetWidth ?? window.innerWidth;
    const deltaPct = (delta / width) * 100;
    setSplitPct((prev) => {
      const next = Math.max(MIN_SPLIT, Math.min(MAX_SPLIT, prev + deltaPct));
      savePanelWidth(STORAGE_KEY, Math.round(next));
      return next;
    });
  }, []);

  const allFindings = contract?.findings?.filter((f) => f.is_risk) || [];

  const clauseById = useMemo(() => {
    const map = {};
    for (const c of contract?.clauses || []) map[c.id] = c;
    return map;
  }, [contract?.clauses]);

  const agentCounts = useMemo(
    () => ({
      all: allFindings.length,
      legal: allFindings.filter((f) => f.agent === "legal").length,
      compliance: allFindings.filter((f) => f.agent === "compliance").length,
      financial: allFindings.filter((f) => f.agent === "financial").length,
      missing: allFindings.filter((f) => f.is_missing_clause).length,
    }),
    [allFindings]
  );

  const filtered = useMemo(() => {
    const order = { critical: 0, high: 1, medium: 2, low: 3, none: 4 };
    return allFindings
      .filter((f) => {
        if (agentFilter === "missing") {
          if (!f.is_missing_clause) return false;
        } else if (agentFilter !== "all" && f.agent !== agentFilter) {
          return false;
        }
        if (severityFilter !== "all" && f.severity !== severityFilter) return false;
        return true;
      })
      .sort((a, b) => (order[a.severity] ?? 9) - (order[b.severity] ?? 9));
  }, [allFindings, agentFilter, severityFilter]);

  const hasFilters = agentFilter !== "all" || severityFilter !== "all";
  const summary = contract?.executive_summary;
  const counts = summary?.counts_by_severity || {};
  const keyRiskCount = summary?.key_risks?.length ?? 0;
  const recCount = summary?.recommendations?.length ?? 0;
  const sortedKeyRisks = useMemo(() => {
    const order = { critical: 0, high: 1, medium: 2, low: 3, none: 4 };
    return [...(summary?.key_risks || [])].sort(
      (a, b) => (order[a.severity] ?? 9) - (order[b.severity] ?? 9)
    );
  }, [summary?.key_risks]);

  const canExportPdf = contract?.status === "done" && (summary || allFindings.length > 0);

  const handleExportPdf = useCallback(async () => {
    if (!contract || !canExportPdf || exportingPdf) return;
    setExportingPdf(true);
    try {
      const { exportContractAnalysisPdf } = await import("../lib/exportContractAnalysisPdf");
      exportContractAnalysisPdf(contract);
    } finally {
      setExportingPdf(false);
    }
  }, [contract, canExportPdf, exportingPdf]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" /> Loading…
      </div>
    );
  }

  if (error || !contract) {
    return (
      <div className="mx-auto max-w-lg px-4 py-12 text-center">
        <p className="text-destructive">{error || "Contract not found"}</p>
        <Button variant="outline" className="mt-4" asChild>
          <Link to="/analytics">Back to analytics</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col overflow-hidden">
      <div className="shrink-0 px-5 lg:px-8 py-3 border-b border-border/60 bg-gradient-to-r from-primary/5 via-card to-card">
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="ghost" size="sm" className="h-8 px-2 -ml-2 text-muted-foreground" asChild>
            <Link to="/analytics">
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <h1 className="text-base font-semibold truncate max-w-xs sm:max-w-md">{contract.filename}</h1>
          <StatusPill status={contract.status} />
          {summary?.overall_risk && (
            <Badge variant={SEV[summary.overall_risk] || "secondary"} className="capitalize font-normal">
              {summary.overall_risk} overall
            </Badge>
          )}
          <div className="flex items-center gap-2 ml-auto shrink-0">
            <Button variant="outline" size="sm" className="h-8" asChild>
              <Link to={`/chat/${contract.id}`}>
                <MessageSquare className="h-3.5 w-3.5" />
                Open workspace
              </Link>
            </Button>
            <Button
              variant="default"
              size="sm"
              className="h-8 gap-1.5"
              disabled={!canExportPdf || exportingPdf}
              onClick={handleExportPdf}
              title={canExportPdf ? "Download full analysis as PDF" : "Available when review completes"}
            >
              {exportingPdf ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileDown className="h-3.5 w-3.5" />
              )}
              Export PDF
            </Button>
          </div>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 pl-8">
          {contract.created_at && (
            <span className="text-xs text-muted-foreground">Reviewed {formatDateTime(contract.created_at)}</span>
          )}
          {contract.contract_type && (
            <span className="text-xs text-muted-foreground">· {contract.contract_type}</span>
          )}
          {summary && (
            <div className="flex flex-wrap gap-1.5 ml-1">
              {["critical", "high", "medium", "low"].map((s) => (
                <span
                  key={s}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium capitalize",
                    SEV_CHIP[s]
                  )}
                >
                  {s}: {counts[s] ?? 0}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      <div
        ref={containerRef}
        className="flex-1 min-h-0 flex flex-col lg:flex-row overflow-hidden bg-muted/25 p-2 gap-0"
      >
        {/* Left panel — summary */}
        <div
          className="flex flex-col min-h-0 rounded-lg border border-border/60 bg-card shadow-sm overflow-hidden max-lg:!w-full max-lg:max-h-[45vh]"
          style={{ width: `${splitPct}%` }}
        >
          {!summary ? (
            <div className="flex-1 flex items-center justify-center text-sm text-muted-foreground p-6">
              Summary will appear when the review completes.
            </div>
          ) : (
            <div className="flex flex-1 min-h-0">
              <nav className="w-40 shrink-0 border-r border-border/60 bg-muted/30 py-3 px-2 flex flex-col gap-1">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-primary/80 px-2 mb-1">
                  Summary
                </p>
                {SUMMARY_TABS.map((tab) => {
                  const count =
                    tab.id === "risks" ? keyRiskCount : tab.id === "recs" ? recCount : null;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={cn(
                        "text-left text-xs px-2.5 py-2 rounded-md border transition-colors",
                        activeTab === tab.id
                          ? "bg-primary/10 border-primary/30 text-primary font-medium"
                          : "border-transparent text-muted-foreground hover:bg-background/70 hover:text-foreground"
                      )}
                    >
                      {tab.label}
                      {count != null && count > 0 && (
                        <span className="ml-1 opacity-70">({count})</span>
                      )}
                    </button>
                  );
                })}
              </nav>

              <div className="flex-1 min-w-0 overflow-y-auto scroll-thin p-3 text-xs">
                {activeTab === "overview" && (
                  <div className="space-y-4">
                    {summary.overview ? (
                      <p className="text-xs leading-relaxed text-muted-foreground">{summary.overview}</p>
                    ) : (
                      <p className="text-xs text-muted-foreground">No overview available.</p>
                    )}

                    {keyRiskCount > 0 && (
                      <div className="pt-3 border-t border-border/50">
                        <div className="flex items-center justify-between gap-2 mb-2">
                          <p className="text-[11px] font-medium text-foreground">Key risks</p>
                          <span className="text-[10px] text-muted-foreground tabular-nums">
                            Preview · {Math.min(keyRiskCount, OVERVIEW_PREVIEW_LIMIT)} of {keyRiskCount}
                          </span>
                        </div>
                        <div className="space-y-1.5">
                          {sortedKeyRisks.slice(0, OVERVIEW_PREVIEW_LIMIT).map((r, i) => (
                            <KeyRiskPreview key={i} risk={r} />
                          ))}
                        </div>
                        <SummaryTabNavLink
                          tabId="risks"
                          tabLabel="Key risks"
                          totalCount={keyRiskCount}
                          shownCount={Math.min(keyRiskCount, OVERVIEW_PREVIEW_LIMIT)}
                          onNavigate={setActiveTab}
                        />
                      </div>
                    )}

                    {recCount > 0 && (
                      <div className="pt-3 border-t border-border/50">
                        <div className="flex items-center justify-between gap-2 mb-2">
                          <p className="text-[11px] font-medium text-foreground">Top recommendations</p>
                          <span className="text-[10px] text-muted-foreground tabular-nums">
                            Preview · {Math.min(recCount, OVERVIEW_PREVIEW_LIMIT)} of {recCount}
                          </span>
                        </div>
                        <ul className="space-y-1.5">
                          {summary.recommendations.slice(0, OVERVIEW_PREVIEW_LIMIT).map((r, i) => (
                            <li key={i} className="text-[11px] text-muted-foreground flex gap-1.5 leading-snug">
                              <span className="text-primary font-semibold shrink-0">{i + 1}.</span>
                              {r}
                            </li>
                          ))}
                        </ul>
                        <SummaryTabNavLink
                          tabId="recs"
                          tabLabel="Recommendations"
                          totalCount={recCount}
                          shownCount={Math.min(recCount, OVERVIEW_PREVIEW_LIMIT)}
                          onNavigate={setActiveTab}
                        />
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "risks" && (
                  <div className="space-y-2">
                    {keyRiskCount === 0 ? (
                      <p className="text-xs text-muted-foreground">No key risks identified.</p>
                    ) : (
                      sortedKeyRisks.map((r, i) => (
                        <div key={i} className="rounded-md border border-border/50 p-2.5 bg-muted/10">
                          <div className="flex items-center gap-1.5 mb-0.5">
                            <Badge variant={SEV[r.severity] || "secondary"} className="text-[9px] capitalize">
                              {r.severity}
                            </Badge>
                            {r.clause_label && (
                              <span className="text-[10px] text-muted-foreground truncate">{r.clause_label}</span>
                            )}
                          </div>
                          <p className="text-xs font-medium">{r.title}</p>
                          <p className="text-[11px] text-muted-foreground mt-0.5 leading-snug">{r.summary}</p>
                        </div>
                      ))
                    )}
                  </div>
                )}

                {activeTab === "recs" && (
                  <div>
                    {recCount === 0 ? (
                      <p className="text-xs text-muted-foreground">No recommendations.</p>
                    ) : (
                      <ol className="space-y-2">
                        {summary.recommendations.map((r, i) => (
                          <li key={i} className="flex gap-1.5 text-[11px] text-muted-foreground leading-snug">
                            <span className="text-primary font-semibold shrink-0">{i + 1}.</span>
                            <span>{r}</span>
                          </li>
                        ))}
                      </ol>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        <ResizeHandle
          onDrag={onResize}
          label="Drag to resize summary and findings panels"
          className="hidden lg:flex mx-0.5"
        />

        {/* Right panel — findings */}
        <div className="flex-1 min-w-0 flex flex-col min-h-0 rounded-lg border border-border/60 bg-card shadow-sm overflow-hidden">
          <div className="shrink-0 px-3 py-2.5 border-b border-border/60 bg-muted/20">
            <div className="flex items-center justify-between gap-2 mb-2">
              <div>
                <h2 className="text-xs font-semibold text-primary/90">Findings</h2>
                <p className="text-[10px] text-muted-foreground">
                  Showing {filtered.length} of {allFindings.length}
                </p>
              </div>
              {hasFilters && (
                <button
                  type="button"
                  onClick={() => {
                    setAgentFilter("all");
                    setSeverityFilter("all");
                  }}
                  className="text-[10px] text-muted-foreground hover:text-primary flex items-center gap-1"
                >
                  <X className="h-3 w-3" /> Clear filters
                </button>
              )}
            </div>
            <div className="space-y-2">
              <div className="flex flex-wrap gap-1.5">
                {AGENTS.map((a) => {
                  const count = agentCounts[a.id] ?? 0;
                  return (
                    <FilterChip
                      key={a.id}
                      active={agentFilter === a.id}
                      onClick={() => setAgentFilter(a.id)}
                    >
                      {a.label} ({count})
                    </FilterChip>
                  );
                })}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {SEVERITIES.map((s) => (
                  <FilterChip
                    key={s.id}
                    active={severityFilter === s.id}
                    onClick={() => setSeverityFilter(s.id)}
                  >
                    {s.label}
                  </FilterChip>
                ))}
              </div>
            </div>
          </div>

          <div className="flex-1 min-h-0 overflow-y-auto scroll-thin">
            {allFindings.length === 0 ? (
              <p className="text-xs text-muted-foreground text-center py-10 px-3">No risk findings.</p>
            ) : filtered.length === 0 ? (
              <p className="text-xs text-muted-foreground text-center py-10 px-3">No findings match your filters.</p>
            ) : (
              <div className="divide-y divide-border/50">
                {filtered.map((f) => (
                  <div key={f.id} className="px-3 py-2 hover:bg-primary/5 transition-colors">
                    <div className="flex items-center gap-1.5 mb-1 flex-wrap">
                      <Badge variant={SEV[f.severity] || "secondary"} className="text-[9px] capitalize px-1.5">
                        {f.severity}
                      </Badge>
                      <Badge variant="outline" className="text-[9px] capitalize px-1.5">
                        {f.agent}
                      </Badge>
                      {clauseById[f.clause_id]?.label && (
                        <span className="text-[9px] text-muted-foreground truncate">
                          {clauseById[f.clause_id].label}
                        </span>
                      )}
                      {f.is_missing_clause && (
                        <span className="text-[9px] text-amber-600 dark:text-amber-400">Missing clause</span>
                      )}
                      {f.is_weak_clause && (
                        <span className="text-[9px] text-orange-600 dark:text-orange-400">Weak clause</span>
                      )}
                    </div>
                    <p className="text-[11px] leading-snug">{f.rationale}</p>
                    {f.recommendation && (
                      <p className="text-[10px] text-primary/80 mt-1 leading-snug">
                        Recommendation: {f.recommendation}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
