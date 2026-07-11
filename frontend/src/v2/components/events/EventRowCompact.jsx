import { cn } from "../../lib/cn";

const SEV = { critical: "critical", high: "high", medium: "medium", low: "low" };

export default function EventRowCompact({ event }) {
  const isFinding = event.type === "finding";
  const isRisk = isFinding && event.data?.is_risk;
  const time = event.ts ? new Date(event.ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "";

  return (
    <div
      className={cn(
        "px-2 py-1.5 rounded-md text-[11px] leading-snug border-l-2",
        event.type === "error" && "border-l-destructive bg-destructive/5",
        isRisk && "border-l-orange-500 bg-orange-500/5",
        !isRisk && event.type !== "error" && "border-l-border bg-muted/20"
      )}
    >
      <div className="flex items-center gap-1.5 mb-0.5">
        <span className="text-muted-foreground truncate max-w-[60px]">{event.agent || "sys"}</span>
        {isFinding && event.data?.severity && (
          <span
            className={cn(
              "text-[9px] font-medium uppercase",
              event.data.severity === "critical" ? "text-red-600 dark:text-red-400" : "text-muted-foreground"
            )}
          >
            {event.data.severity}
          </span>
        )}
        <span className="ml-auto text-[9px] text-muted-foreground tabular-nums shrink-0">{time}</span>
      </div>
      <p className="text-foreground/85 line-clamp-2">{event.message}</p>
    </div>
  );
}
