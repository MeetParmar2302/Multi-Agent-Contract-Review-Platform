import { useState } from "react";
import { Badge } from "../ui/badge";
import { cn } from "../../lib/cn";

const AGENT_COLORS = {
  legal: "bg-indigo-100 text-indigo-800",
  compliance: "bg-amber-100 text-amber-800",
  financial: "bg-emerald-100 text-emerald-800",
  classifier: "bg-sky-100 text-sky-800",
  executive: "bg-violet-100 text-violet-800",
  system: "bg-slate-100 text-slate-600",
  missing_clause: "bg-teal-100 text-teal-800",
  template_match: "bg-teal-100 text-teal-800",
};

const TYPE_ICON = {
  status: "●",
  thought: "…",
  clause: "§",
  finding: "⚑",
  template_match: "◎",
  summary: "✓",
  error: "✕",
  done: "✓",
};

const SEVERITY_VARIANT = {
  critical: "critical",
  high: "high",
  medium: "medium",
  low: "low",
};

function AgentBadge({ agent }) {
  return (
    <span className={cn("text-[10px] font-medium px-1.5 py-0.5 rounded", AGENT_COLORS[agent] || AGENT_COLORS.system)}>
      {agent || "system"}
    </span>
  );
}

export default function EventRow({ event, expanded, onToggle }) {
  const isFinding = event.type === "finding";
  const isRisk = isFinding && event.data?.is_risk;

  return (
    <div
      className={cn(
        "rounded-md border px-3 py-2 text-sm cursor-pointer transition-colors",
        event.type === "error" && "border-destructive/30 bg-destructive/5",
        isRisk && "border-orange-200 bg-orange-50/50",
        !isRisk && event.type !== "error" && "border-border bg-muted/30 hover:bg-muted/50"
      )}
      onClick={onToggle}
    >
      <div className="flex items-center gap-2 mb-0.5">
        <span className="text-muted-foreground text-xs">{TYPE_ICON[event.type] || "·"}</span>
        <AgentBadge agent={event.agent} />
        {isFinding && event.data?.severity && (
          <Badge variant={SEVERITY_VARIANT[event.data.severity] || "secondary"} className="text-[10px] py-0">
            {event.data.severity}
          </Badge>
        )}
        <span className="ml-auto text-[10px] text-muted-foreground">
          {event.ts ? new Date(event.ts * 1000).toLocaleTimeString() : ""}
        </span>
      </div>
      <p className="text-foreground/90 text-xs leading-relaxed">{event.message}</p>
      {event.type === "clause" && event.data?.preview && (
        <p className="mt-1 text-[10px] text-muted-foreground line-clamp-2 italic">
          &ldquo;{event.data.preview}&rdquo;
        </p>
      )}
      {isFinding && event.data?.rationale && (
        <p className="mt-1 text-[10px] text-muted-foreground">{event.data.rationale}</p>
      )}
      {expanded && event.data && (
        <pre className="mt-2 text-[10px] bg-background rounded p-2 overflow-x-auto max-h-32">
          {JSON.stringify(event.data, null, 2)}
        </pre>
      )}
    </div>
  );
}
