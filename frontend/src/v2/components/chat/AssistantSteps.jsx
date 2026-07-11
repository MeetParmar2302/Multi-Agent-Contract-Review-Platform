import { Check, Loader2, Minus, Square } from "lucide-react";
import { cn } from "../../lib/cn";
import { getVisibleSteps } from "../../lib/eventSummary";

export default function AssistantSteps({ steps, compact = false }) {
  const visible = getVisibleSteps(steps);
  if (!visible.length) return null;

  const allDone = visible.every((s) => s.status === "done" || s.status === "error" || s.status === "stopped");
  if (compact && allDone) {
    return (
      <p className="text-[11px] text-muted-foreground flex items-center gap-1.5 py-0.5">
        <Check className="h-3 w-3 text-primary/70 shrink-0" />
        <span className="truncate">{visible[visible.length - 1]?.label || "Done"}</span>
      </p>
    );
  }

  return (
    <div className={cn("py-1", compact ? "max-w-md" : "max-w-lg w-full")}>
      <ol className="relative pl-1">
        {visible.map((step, i) => {
          const isLast = i === visible.length - 1;
          const isActive = step.status === "active";
          const isDone = step.status === "done";
          const isStopped = step.status === "stopped";

          return (
            <li key={step.id} className="relative flex gap-2.5 pb-2.5 last:pb-0 animate-fade-up">
              {!isLast && (
                <span
                  className={cn(
                    "absolute left-[5px] top-3 w-px h-[calc(100%-4px)]",
                    isDone ? "bg-primary/30" : "bg-border/80"
                  )}
                />
              )}
              <div className="relative z-10 mt-1 shrink-0">
                {isActive ? (
                  <Loader2 className="h-2.5 w-2.5 text-primary animate-spin" />
                ) : isDone ? (
                  <Check className="h-2.5 w-2.5 text-primary/80" />
                ) : isStopped ? (
                  <Square className="h-2.5 w-2.5 text-muted-foreground/70" />
                ) : (
                  <Minus className="h-2.5 w-2.5 text-muted-foreground/50" />
                )}
              </div>
              <div className="min-w-0 flex-1 -mt-0.5">
                <p
                  className={cn(
                    "text-[11px] leading-snug",
                    isActive && "text-primary font-medium",
                    isDone && "text-muted-foreground",
                    step.status === "error" && "text-destructive",
                    isStopped && "text-muted-foreground"
                  )}
                >
                  {step.label}
                  {step.detail && (isActive || isStopped) && (
                    <span className="text-muted-foreground font-normal"> · {step.detail}</span>
                  )}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
