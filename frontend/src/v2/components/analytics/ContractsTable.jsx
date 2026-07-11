import { useState, useMemo, useEffect } from "react";
import { Link } from "react-router-dom";
import { Badge } from "../ui/badge";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import StatusPill, { STATUS_LABEL } from "./StatusPill";
import { formatDateTime } from "../../lib/formatDate";
import { cn } from "../../lib/cn";
import { BarChart3, ChevronLeft, ChevronRight, Search, X } from "lucide-react";

const PAGE_SIZE = 10;

const RISK_VARIANT = {
  critical: "critical",
  high: "high",
  medium: "medium",
  low: "low",
  none: "secondary",
};

const RISK_OPTIONS = [
  { value: "all", label: "All risks" },
  { value: "critical", label: "Critical" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
  { value: "none", label: "None" },
];

const STATUS_OPTIONS = [{ value: "all", label: "All statuses" }, ...Object.entries(STATUS_LABEL).map(([value, label]) => ({ value, label }))];

const selectClass =
  "h-8 rounded-md border border-border/60 bg-background px-2 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-primary/40";

export default function ContractsTable({ contracts }) {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return contracts.filter((c) => {
      if (q && !c.filename?.toLowerCase().includes(q)) return false;
      if (statusFilter !== "all" && c.status !== statusFilter) return false;
      if (riskFilter !== "all") {
        if (riskFilter === "none") {
          if (c.overall_risk) return false;
        } else if (c.overall_risk !== riskFilter) {
          return false;
        }
      }
      return true;
    });
  }, [contracts, search, statusFilter, riskFilter]);

  const hasFilters = search.trim() || statusFilter !== "all" || riskFilter !== "all";

  useEffect(() => {
    setPage(1);
  }, [search, statusFilter, riskFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);

  useEffect(() => {
    if (page > totalPages) setPage(1);
  }, [filtered.length, totalPages, page]);

  const pageContracts = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filtered.slice(start, start + PAGE_SIZE);
  }, [filtered, safePage]);

  const clearFilters = () => {
    setSearch("");
    setStatusFilter("all");
    setRiskFilter("all");
  };

  if (contracts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground text-center py-8">
        No contracts yet. Upload one from the chat workspace.
      </p>
    );
  }

  const from = filtered.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1;
  const to = Math.min(safePage * PAGE_SIZE, filtered.length);

  return (
    <div>
      <div className="px-4 py-3 border-b border-border/50 bg-muted/10 flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[140px] max-w-xs">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by file name…"
            className="h-8 pl-8 text-xs"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className={selectClass}
          aria-label="Filter by status"
        >
          {STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className={selectClass}
          aria-label="Filter by risk"
        >
          {RISK_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        {hasFilters && (
          <Button variant="ghost" size="sm" className="h-8 text-xs gap-1 px-2" onClick={clearFilters}>
            <X className="h-3.5 w-3.5" /> Clear
          </Button>
        )}
        {hasFilters && (
          <span className="text-[11px] text-muted-foreground ml-auto">
            {filtered.length} match{filtered.length !== 1 ? "es" : ""}
          </span>
        )}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b bg-muted/30 text-left text-[10px] uppercase tracking-wide text-muted-foreground">
              <th className="px-4 py-2 font-medium">File</th>
              <th className="px-4 py-2 font-medium">Status</th>
              <th className="px-4 py-2 font-medium">Risk</th>
              <th className="px-4 py-2 font-medium w-14">Risks</th>
              <th className="px-4 py-2 font-medium">Reviewed</th>
              <th className="px-4 py-2 font-medium w-24">Analytics</th>
            </tr>
          </thead>
          <tbody>
            {pageContracts.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-muted-foreground">
                  No contracts match your filters.
                </td>
              </tr>
            ) : (
              pageContracts.map((c, i) => (
                <tr
                  key={c.id}
                  className={cn(
                    "border-b last:border-0 transition-colors hover:bg-primary/5",
                    i % 2 === 1 && "bg-muted/10"
                  )}
                >
                  <td className="px-4 py-2">
                    <Link
                      to={`/chat/${c.id}`}
                      className="font-medium text-primary hover:underline truncate block max-w-[200px] lg:max-w-md"
                    >
                      {c.filename}
                    </Link>
                  </td>
                  <td className="px-4 py-2">
                    <StatusPill status={c.status} />
                  </td>
                  <td className="px-4 py-2">
                    {c.overall_risk ? (
                      <Badge variant={RISK_VARIANT[c.overall_risk] || "secondary"} className="capitalize text-[10px]">
                        {c.overall_risk}
                      </Badge>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </td>
                  <td className="px-4 py-2 tabular-nums font-medium">{c.total_risks ?? "—"}</td>
                  <td className="px-4 py-2 text-muted-foreground whitespace-nowrap text-[11px]">
                    {formatDateTime(c.created_at)}
                  </td>
                  <td className="px-4 py-2">
                    {c.status === "done" ? (
                      <Button
                        variant="outline"
                        size="sm"
                        className="h-7 text-[10px] gap-1 px-2 border-primary/40 text-primary hover:bg-primary hover:text-primary-foreground"
                        asChild
                      >
                        <Link to={`/analytics/${c.id}`}>
                          <BarChart3 className="h-3 w-3" />
                          Analytics
                        </Link>
                      </Button>
                    ) : (
                      <span className="text-muted-foreground text-[10px]">—</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between gap-3 px-4 py-3 border-t border-border/50 bg-muted/10">
        <p className="text-xs text-muted-foreground">
          {filtered.length === 0
            ? "No results"
            : `Showing ${from}–${to} of ${filtered.length}${hasFilters ? ` (filtered from ${contracts.length})` : ""}`}
        </p>
        <div className="flex items-center gap-1">
          <Button
            variant="outline"
            size="sm"
            className="h-8 w-8 p-0"
            disabled={safePage <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          {Array.from({ length: totalPages }, (_, i) => i + 1)
            .filter((p) => p === 1 || p === totalPages || Math.abs(p - safePage) <= 1)
            .reduce((acc, p, idx, arr) => {
              if (idx > 0 && p - arr[idx - 1] > 1) acc.push("…");
              acc.push(p);
              return acc;
            }, [])
            .map((p, i) =>
              p === "…" ? (
                <span key={`ellipsis-${i}`} className="px-1 text-xs text-muted-foreground">
                  …
                </span>
              ) : (
                <Button
                  key={p}
                  variant={safePage === p ? "default" : "outline"}
                  size="sm"
                  className="h-8 min-w-8 px-2 text-xs"
                  onClick={() => setPage(p)}
                >
                  {p}
                </Button>
              )
            )}
          <Button
            variant="outline"
            size="sm"
            className="h-8 w-8 p-0"
            disabled={safePage >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
