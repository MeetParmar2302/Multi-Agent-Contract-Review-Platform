import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import { Button } from "../components/ui/button";
import {
  Activity,
  Loader2,
  RefreshCw,
  ChevronRight,
  ChevronDown,
  Copy,
  Check,
} from "lucide-react";

// 147244 -> "147.2k", 1_240_000 -> "1.2M"
function compact(n) {
  if (n == null || isNaN(n)) return "—";
  const abs = Math.abs(n);
  if (abs >= 1_000_000) return (n / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (abs >= 1_000) return (n / 1_000).toFixed(1).replace(/\.0$/, "") + "k";
  return String(n);
}

const LEVEL_STYLES = {
  ERROR: "bg-destructive/10 text-destructive",
  WARNING: "bg-amber-500/10 text-amber-600",
  DEFAULT: "bg-muted text-muted-foreground",
};

function Metric({ label, value, sub, title, accent }) {
  return (
    <div
      className={`rounded-lg border bg-card p-4 shadow-sm ${
        accent === "danger" ? "border-destructive/40 bg-destructive/5" : "border-border/60"
      }`}
      title={title}
    >
      <div
        className={`text-2xl font-semibold tracking-tight ${
          accent === "danger" ? "text-destructive" : "text-foreground"
        }`}
      >
        {value}
      </div>
      <div className="text-[11px] uppercase tracking-wide text-muted-foreground mt-1">{label}</div>
      {sub && <div className="text-xs text-muted-foreground/80 mt-0.5">{sub}</div>}
    </div>
  );
}

function BarList({ title, subtitle, data }) {
  const entries = Object.entries(data || {});
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <section className="rounded-lg border border-border/60 bg-card p-4 shadow-sm">
      <h2 className="text-sm font-semibold">{title}</h2>
      {subtitle && <p className="text-xs text-muted-foreground mt-0.5 mb-3">{subtitle}</p>}
      {entries.length === 0 ? (
        <p className="text-sm text-muted-foreground">No data yet.</p>
      ) : (
        <div className={`space-y-2.5 ${subtitle ? "" : "mt-3"}`}>
          {entries.map(([k, v]) => (
            <div key={k}>
              <div className="flex justify-between text-xs text-muted-foreground mb-1">
                <span className="truncate mr-2">{k}</span>
                <span className="font-medium text-foreground tabular-nums">{v}</span>
              </div>
              <div className="h-2 rounded-full bg-muted overflow-hidden">
                <div className="h-full rounded-full bg-primary" style={{ width: `${(v / max) * 100}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function Stat({ label, value, ok }) {
  return (
    <div className="flex items-center justify-between py-2 border-b border-border/40 last:border-0">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className={`text-sm font-medium ${ok === false ? "text-amber-500" : "text-foreground"}`}>
        {value}
      </span>
    </div>
  );
}

function MetaChip({ label, value, title, tone = "default" }) {
  const toneClass = {
    default: "border-border/60 bg-background",
    model: "border-sky-500/30 bg-sky-500/10",
    latency: "border-amber-500/30 bg-amber-500/10",
    tokens: "border-emerald-500/30 bg-emerald-500/10",
    time: "border-border/50 bg-muted/50",
  }[tone];

  return (
    <span
      title={title || (label ? `${label}: ${value}` : value)}
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] leading-none ${toneClass}`}
    >
      {label && <span className="text-muted-foreground">{label}</span>}
      <span className="font-medium text-foreground tabular-nums">{value}</span>
    </span>
  );
}

/** Segmented metrics strip — time, model, latency, tokens on one row. */
function CallMetricsStrip({ startTime, model, latency, tokens }) {
  const segments = [
    startTime && {
      key: "time",
      label: "Time",
      value: new Date(startTime).toLocaleTimeString(),
      tone: "time",
    },
    model && { key: "model", label: "Model", value: model, tone: "model" },
    {
      key: "latency",
      label: "Latency",
      value: latency != null ? `${Number(latency).toFixed(2)}s` : "—",
      tone: "latency",
    },
    {
      key: "tokens",
      label: "Tokens",
      value: compact(tokens || 0),
      tone: "tokens",
    },
  ].filter(Boolean);

  return (
    <div className="inline-flex items-stretch rounded-md border border-border/60 overflow-hidden shrink-0 shadow-sm">
      {segments.map((seg, i) => {
        const toneBg = {
          time: "bg-muted/60",
          model: "bg-sky-500/10",
          latency: "bg-amber-500/10",
          tokens: "bg-emerald-500/10",
        }[seg.tone];
        const toneLabel = {
          time: "text-muted-foreground",
          model: "text-sky-700 dark:text-sky-400",
          latency: "text-amber-700 dark:text-amber-400",
          tokens: "text-emerald-700 dark:text-emerald-400",
        }[seg.tone];
        return (
          <div
            key={seg.key}
            title={`${seg.label}: ${seg.value}`}
            className={`px-2 py-1 min-w-[3.5rem] ${toneBg} ${i > 0 ? "border-l border-border/50" : ""}`}
          >
            <div className={`text-[8px] font-semibold uppercase tracking-wider leading-none mb-0.5 ${toneLabel}`}>
              {seg.label}
            </div>
            <div className="text-[10px] font-medium text-foreground tabular-nums leading-tight truncate max-w-[7rem]">
              {seg.value}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function truncatePreview(text, max = 140) {
  if (!text?.trim()) return null;
  const t = text.trim().replace(/\s+/g, " ");
  return t.length <= max ? t : `${t.slice(0, max)}…`;
}

// Scrollable text panel for input/output/metadata with copy support.
function TextPanel({ label, value, mono }) {
  const text = value || "";
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const isLong = text.length > 280;

  const copy = async (e) => {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      /* clipboard unavailable */
    }
  };

  return (
    <div className="min-w-0 rounded-lg border border-border/50 bg-background/80 overflow-hidden">
      <div className="flex items-center justify-between gap-2 px-2.5 py-1.5 border-b border-border/40 bg-muted/30">
        <span className="text-[10px] font-semibold uppercase tracking-wide text-foreground">{label}</span>
        <div className="flex items-center gap-1.5">
          {isLong && (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="text-[10px] font-medium text-primary hover:underline"
            >
              {expanded ? "Less" : "More"}
            </button>
          )}
          {text && (
            <button
              type="button"
              onClick={copy}
              title={`Copy ${label.toLowerCase()}`}
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>
      </div>
      {text ? (
        <pre
          className={`whitespace-pre-wrap break-words px-2.5 py-2 text-xs leading-relaxed text-foreground ${
            mono ? "font-mono text-[11px]" : ""
          } ${expanded ? "max-h-96 overflow-y-auto scroll-thin" : "max-h-28 overflow-y-auto scroll-thin"}`}
        >
          {text}
        </pre>
      ) : (
        <div className="px-2.5 py-2 text-xs text-muted-foreground">—</div>
      )}
    </div>
  );
}

function ObservationCard({ o, index }) {
  const [expanded, setExpanded] = useState(false);
  const level = (o.level || "DEFAULT").toUpperCase();
  const showLevel = level && level !== "DEFAULT";
  const preview = truncatePreview(o.output) || truncatePreview(o.input) || null;

  return (
    <div className="rounded border border-border/40 bg-background overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className={`w-full text-left px-2 py-1.5 transition-colors ${
          expanded ? "bg-muted/30" : "hover:bg-muted/20"
        }`}
      >
        <div className="flex items-start gap-1.5">
          <span className="mt-0.5 shrink-0 text-muted-foreground">
            {expanded ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
          </span>
          <div className="flex-1 min-w-0 space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
              <div className="flex flex-wrap items-center gap-1.5 min-w-0 flex-1">
                <span className="text-[11px] text-muted-foreground tabular-nums shrink-0">
                  #{index != null ? index + 1 : "—"}
                </span>
                <span className="font-medium text-xs text-foreground truncate">{o.name || "(unnamed step)"}</span>
                <span className="text-[10px] text-muted-foreground capitalize shrink-0">{o.type || "—"}</span>
                {showLevel && (
                  <span
                    className={`px-1 py-0.5 rounded text-[9px] font-medium shrink-0 ${LEVEL_STYLES[level] || LEVEL_STYLES.DEFAULT}`}
                  >
                    {level}
                  </span>
                )}
              </div>
              <CallMetricsStrip
                startTime={o.start_time}
                model={o.model}
                latency={o.latency}
                tokens={o.total_tokens}
              />
            </div>
            {!expanded && preview && (
              <p className="text-[10px] text-muted-foreground leading-snug line-clamp-1">{preview}</p>
            )}
          </div>
        </div>
      </button>
      {expanded && (
        <div className="px-2 pb-2 grid grid-cols-1 xl:grid-cols-3 gap-2 border-t border-border/30">
          <TextPanel label="Input" value={o.input} />
          <TextPanel label="Output" value={o.output} />
          <TextPanel label="Metadata" value={o.metadata} mono />
        </div>
      )}
    </div>
  );
}

function TraceRunRow({ trace, expanded, onToggle, children }) {
  const cost =
    trace.total_cost != null && Number(trace.total_cost) > 0
      ? `$${Number(trace.total_cost).toFixed(4)}`
      : null;
  const latency =
    trace.latency != null ? `${Number(trace.latency).toFixed(2)}s` : "—";
  const meta = [
    `${trace.observations} calls`,
    latency,
    cost,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="border-b border-border/30 last:border-0">
      <button
        type="button"
        onClick={onToggle}
        className={`w-full text-left px-3 py-2.5 flex items-start gap-2 transition-colors ${
          expanded ? "bg-muted/25" : "hover:bg-muted/15"
        }`}
      >
        <span className="mt-0.5 shrink-0 text-muted-foreground">
          {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </span>
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
            <span className="text-sm font-medium text-foreground break-words min-w-0">
              {trace.name || "(unnamed run)"}
            </span>
            <span className="text-[11px] text-muted-foreground tabular-nums shrink-0">{meta}</span>
          </div>
          <div className="mt-0.5 flex flex-wrap gap-x-2 text-[10px] text-muted-foreground/80">
            <span className="font-mono">{trace.id?.slice(0, 8)}</span>
            {trace.timestamp && (
              <span className="tabular-nums">{new Date(trace.timestamp).toLocaleString()}</span>
            )}
          </div>
        </div>
      </button>
      {expanded && <div className="pl-8 pr-3 pb-2.5 pt-0.5">{children}</div>}
    </div>
  );
}

export default function Observability() {
  const [info, setInfo] = useState(null);
  const [data, setData] = useState(null); // {traces, stats, error}
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(null);
  const [obsByTrace, setObsByTrace] = useState({});
  const [updatedAt, setUpdatedAt] = useState(null);
  const [auto, setAuto] = useState(false);
  const autoRef = useRef(null);

  const load = () => {
    setLoading(true);
    api("/api/observability/traces")
      .then((d) => {
        setData(d);
        setUpdatedAt(new Date());
      })
      .catch((e) => setData({ traces: [], stats: {}, error: e.message }))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    api("/api/observability/info").then(setInfo).catch(() => setInfo({}));
    load();
  }, []);

  // Auto-refresh every 15s while enabled.
  useEffect(() => {
    if (auto) {
      autoRef.current = setInterval(load, 15000);
      return () => clearInterval(autoRef.current);
    }
  }, [auto]);

  const toggle = async (id) => {
    if (expanded === id) {
      setExpanded(null);
      return;
    }
    setExpanded(id);
    if (!obsByTrace[id]) {
      try {
        const r = await api(`/api/observability/traces/${id}`);
        setObsByTrace((m) => ({ ...m, [id]: r.observations || [] }));
      } catch {
        setObsByTrace((m) => ({ ...m, [id]: [] }));
      }
    }
  };

  if (!info) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" /> Loading observability…
      </div>
    );
  }

  const stats = data?.stats || {};
  const traces = data?.traces || [];
  const tokens = stats.tokens || {};

  const ACTIVE_MODEL = {
    openai: info.openai_model,
    ollama: info.effective_ollama_model || info.ollama_model,
    groq: info.groq_model,
    gemini: info.gemini_model,
  };
  const activeModel = ACTIVE_MODEL[info.llm_active_provider] || "—";

  return (
    <div className="w-full px-5 lg:px-8 py-5 space-y-5">
      {/* Header */}
      <div className="flex items-center gap-3 rounded-xl border border-border/50 bg-gradient-to-r from-primary/5 via-card to-card px-4 py-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Activity className="h-5 w-5" />
        </div>
        <div className="flex-1">
          <h1 className="text-lg font-semibold tracking-tight">Observability</h1>
          <p className="text-xs text-muted-foreground">
            Live Langfuse metrics for every agent run, rendered in-app.
            {updatedAt && (
              <span className="text-muted-foreground/70"> · updated {updatedAt.toLocaleTimeString()}</span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setAuto((a) => !a)}
            title="Auto-refresh every 15 seconds"
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium border transition-colors ${
              auto
                ? "border-primary/40 bg-primary/10 text-primary"
                : "border-border bg-background text-muted-foreground hover:text-foreground"
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${auto ? "bg-primary animate-pulse" : "bg-muted-foreground/40"}`} />
            Auto
          </button>
          <Button variant="outline" size="sm" onClick={load} disabled={loading}>
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            Refresh
          </Button>
        </div>
      </div>

      {/* Top metrics */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <Metric label="Agent runs" value={stats.total_traces ?? "—"} sub="contract analyses traced" />
        <Metric label="LLM calls" value={stats.total_observations ?? "—"} sub="model calls across all runs" />
        <Metric
          label="Tokens used"
          value={compact(tokens.total ?? 0)}
          sub={`in ${compact(tokens.input ?? 0)} · out ${compact(tokens.output ?? 0)}`}
          title={`${(tokens.total ?? 0).toLocaleString()} total · ${(tokens.input ?? 0).toLocaleString()} in · ${(tokens.output ?? 0).toLocaleString()} out`}
        />
        <Metric label="Estimated cost" value={`$${(stats.total_cost ?? 0).toFixed(4)}`} sub="$0 for local models" />
        <Metric label="Avg call latency" value={`${stats.avg_observation_latency ?? 0}s`} sub="per LLM call" />
        <Metric
          label="Issues"
          value={(stats.errors ?? 0) + (stats.warnings ?? 0)}
          sub={`${stats.errors ?? 0} errors · ${stats.warnings ?? 0} warnings`}
          accent={(stats.errors ?? 0) > 0 ? "danger" : undefined}
        />
      </div>

      {/* Left: breakdowns + LLM config · Right: recent runs */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4 items-start">
        <div className="lg:col-span-1 space-y-4">
          <section className="rounded-lg border border-border/60 bg-card p-4 shadow-sm">
            <h2 className="text-sm font-semibold">LLM in use</h2>
            <p className="text-xs text-muted-foreground mt-0.5 mb-2">Model handling analysis right now</p>
            <Stat label="Provider" value={info.llm_active_provider || "—"} ok={info.llm_active_provider !== "stub"} />
            <Stat label="Model" value={activeModel} ok={info.llm_active_provider !== "stub"} />
            <Stat label="Langfuse tracing" value={info.langfuse_enabled ? "enabled" : "off"} ok={info.langfuse_enabled} />
          </section>
          <BarList title="LLM calls by agent step" subtitle="How many model calls each agent made" data={stats.by_name} />
          <BarList title="LLM calls by model" subtitle="Which models handled the calls" data={stats.by_model} />
          <BarList title="LLM calls by kind" subtitle="Generations vs spans vs events" data={stats.by_type} />
        </div>

        <section className="rounded-lg border border-border/60 bg-card overflow-hidden lg:col-span-3 lg:sticky lg:top-4">
          <div className="px-3 py-2 border-b border-border/40 flex items-center justify-between gap-2">
            <h2 className="text-sm font-medium text-foreground">Recent agent runs</h2>
            {!data?.error && traces.length > 0 && (
              <span className="text-[11px] text-muted-foreground tabular-nums">{traces.length}</span>
            )}
          </div>
          {data?.error ? (
            <div className="px-3 py-4 text-amber-600 text-sm">Could not load runs: {data.error}</div>
          ) : traces.length === 0 ? (
            <div className="px-3 py-6 text-center text-muted-foreground text-sm">
              No runs yet. Analyze a contract, wait ~20s, then Refresh.
            </div>
          ) : (
            <div>
              {traces.map((t) => (
                <TraceRunRow
                  key={t.id}
                  trace={t}
                  expanded={expanded === t.id}
                  onToggle={() => toggle(t.id)}
                >
                  {!obsByTrace[t.id] ? (
                    <div className="text-xs text-muted-foreground py-2 flex items-center gap-1.5">
                      <Loader2 className="h-3 w-3 animate-spin" /> Loading…
                    </div>
                  ) : obsByTrace[t.id].length === 0 ? (
                    <div className="text-xs text-muted-foreground py-2">No LLM calls recorded.</div>
                  ) : (
                    <div className="space-y-1.5">
                      {obsByTrace[t.id].map((o, i) => (
                        <ObservationCard key={o.id} o={o} index={i} />
                      ))}
                    </div>
                  )}
                </TraceRunRow>
              ))}
            </div>
          )}
        </section>
      </div>

      <p className="text-xs text-muted-foreground">
        This dashboard is built from the Langfuse API. Token &amp; cost populate for cloud providers and
        Ollama; local models report $0.
      </p>
    </div>
  );
}
