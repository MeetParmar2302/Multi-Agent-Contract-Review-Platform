import { useEffect, useRef } from "react";
import {
  FileText,
  Scissors,
  Tags,
  Layers,
  Database,
  LayoutTemplate,
  Scale,
  Shield,
  DollarSign,
  Sparkles,
  CheckCircle2,
  Loader2,
  Circle,
  MinusCircle,
} from "lucide-react";
import { cn } from "../../lib/cn";
import { buildAgentFlowState, layoutAgentFlowNodes } from "../../lib/agentFlow";

const ICONS = {
  extract: FileText,
  split: Scissors,
  type_suggest: Tags,
  classifier: Layers,
  embed: Database,
  missing_clause: LayoutTemplate,
  template_match: LayoutTemplate,
  legal: Scale,
  compliance: Shield,
  financial: DollarSign,
  executive: Sparkles,
  complete: CheckCircle2,
};

const AGENT_COLORS = {
  system: "border-slate-400/50 bg-slate-500/10 text-slate-700 dark:text-slate-300",
  classifier: "border-violet-400/50 bg-violet-500/10 text-violet-700 dark:text-violet-300",
  missing_clause: "border-cyan-400/50 bg-cyan-500/10 text-cyan-800 dark:text-cyan-300",
  template_match: "border-cyan-400/50 bg-cyan-500/10 text-cyan-800 dark:text-cyan-300",
  legal: "border-indigo-400/50 bg-indigo-500/10 text-indigo-700 dark:text-indigo-300",
  compliance: "border-amber-400/50 bg-amber-500/10 text-amber-800 dark:text-amber-300",
  financial: "border-emerald-400/50 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  executive: "border-primary/50 bg-primary/10 text-primary",
};

function StatusIcon({ status }) {
  if (status === "active") {
    return <Loader2 className="h-3.5 w-3.5 animate-spin text-primary shrink-0" />;
  }
  if (status === "done") {
    return <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" />;
  }
  if (status === "stopped" || status === "error") {
    return <MinusCircle className="h-3.5 w-3.5 text-destructive shrink-0" />;
  }
  if (status === "skipped") {
    return <Circle className="h-3 w-3 text-muted-foreground/40 shrink-0" />;
  }
  return <Circle className="h-3 w-3 text-muted-foreground/30 shrink-0" />;
}

function FlowConnector({ active }) {
  return (
    <div className="flex justify-center py-0.5" aria-hidden>
      <div className={cn("w-px h-3", active ? "bg-primary/60" : "bg-border/80")} />
    </div>
  );
}

function AgentNode({ node, compact = false }) {
  const Icon = ICONS[node.id] || Circle;
  const color = AGENT_COLORS[node.agent] || AGENT_COLORS.system;
  const isActive = node.status === "active";

  return (
    <div
      data-agent-flow-node={node.id}
      data-agent-flow-active={isActive ? "true" : undefined}
      className={cn(
        "rounded-lg border px-2.5 py-2 transition-all duration-300",
        color,
        isActive && "ring-2 ring-primary/30 shadow-sm agent-flow-node-active",
        node.status === "pending" && "opacity-45",
        node.status === "skipped" && "opacity-35 border-dashed"
      )}
    >
      <div className="flex items-start gap-2">
        <StatusIcon status={node.status} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <Icon className="h-3.5 w-3.5 shrink-0 opacity-80" />
            <p className={cn("text-[11px] font-semibold leading-tight", compact && "text-[10px]")}>
              {node.label}
            </p>
          </div>
          {!compact && node.description && (
            <p className="text-[9px] text-muted-foreground mt-0.5 leading-snug">{node.description}</p>
          )}
          {node.detail && (
            <p className="text-[9px] mt-1 leading-snug text-foreground/75 line-clamp-2">{node.detail}</p>
          )}
        </div>
      </div>
    </div>
  );
}

function FlowSection({ nodes, showConnectors = true }) {
  return (
    <>
      {nodes.map((node, i) => (
        <div key={node.id}>
          <AgentNode node={node} compact={node.parallel} />
          {showConnectors && i < nodes.length - 1 && (
            <FlowConnector active={node.status === "done" || node.status === "active"} />
          )}
        </div>
      ))}
    </>
  );
}

export default function AgentFlowPanel({ events, stopped }) {
  const scrollRef = useRef(null);
  const nodes = buildAgentFlowState(events, { stopped });
  const { before, parallel, after } = layoutAgentFlowNodes(nodes);
  const anyActive = nodes.some((n) => n.status === "active");
  const hasStarted = nodes.some((n) => n.status !== "pending");

  useEffect(() => {
    if (!scrollRef.current || !anyActive) return;
    const activeEl = scrollRef.current.querySelector('[data-agent-flow-active="true"]');
    activeEl?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [nodes, anyActive]);

  if (!hasStarted) {
    return (
      <div className="flex-1 min-h-0 flex items-center justify-center p-4 bg-background/30">
        <p className="text-[11px] text-muted-foreground text-center leading-relaxed">
          Agent pipeline will appear here when analysis starts.
        </p>
      </div>
    );
  }

  return (
    <div
      ref={scrollRef}
      className="flex-1 min-h-0 overflow-y-auto scroll-thin overscroll-contain bg-background/20 p-3"
    >
      <div className="max-w-[240px] mx-auto">
        <FlowSection nodes={before} />

        {parallel.length > 0 && (
          <>
            <FlowConnector active={before.at(-1)?.status === "done" || anyActive} />
            <div className="rounded-lg border border-dashed border-primary/25 bg-primary/5 p-2 space-y-1.5">
              <p className="text-[9px] font-semibold uppercase tracking-wider text-primary/80 text-center px-1">
                Analysis agents · parallel
              </p>
              {parallel.map((node, i) => (
                <div key={node.id}>
                  <AgentNode node={node} compact />
                  {i < parallel.length - 1 && (
                    <div className="flex justify-center py-0.5" aria-hidden>
                      <div className="w-4 border-t border-dashed border-border/60" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}

        {after.length > 0 && (
          <>
            <FlowConnector
              active={
                parallel.some((n) => n.status === "done" || n.status === "active") ||
                before.at(-1)?.status === "done"
              }
            />
            <FlowSection nodes={after} />
          </>
        )}
      </div>
    </div>
  );
}
