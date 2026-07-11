import { useEffect, useRef } from "react";
import { AgentBadge, SeverityBadge } from "./ui";

const TYPE_ICON = {
  status: "●",
  thought: "…",
  clause: "🏷",
  finding: "⚑",
  template_match: "◎",
  summary: "✓",
  error: "✕",
  done: "✓",
};

export default function ThoughtStream({ events, running }) {
  const endRef = useRef(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events.length]);

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-slate-100 flex items-center gap-2">
        <h2 className="font-medium text-slate-800">Agent activity</h2>
        {running && (
          <span className="inline-flex items-center gap-1 text-xs text-brand-600">
            <span className="w-1.5 h-1.5 rounded-full bg-brand-500 thinking-dot" />
            thinking…
          </span>
        )}
      </div>
      <div className="flex-1 overflow-y-auto scroll-thin p-4 space-y-2.5">
        {events.length === 0 && (
          <p className="text-sm text-slate-400">Waiting for the first event…</p>
        )}
        {events.map((e) => (
          <EventRow key={e.seq ?? `${e.ts}-${e.type}-${e.message}`} e={e} />
        ))}
        <div ref={endRef} />
      </div>
    </div>
  );
}

function EventRow({ e }) {
  const isFinding = e.type === "finding";
  const isRisk = isFinding && e.data?.is_risk;
  return (
    <div
      className={`rounded-lg border px-3 py-2 text-sm ${
        e.type === "error"
          ? "border-red-200 bg-red-50"
          : isRisk
          ? "border-orange-200 bg-orange-50"
          : "border-slate-100 bg-slate-50/60"
      }`}
    >
      <div className="flex items-center gap-2 mb-0.5">
        <span className="text-slate-400">{TYPE_ICON[e.type] || "·"}</span>
        <AgentBadge agent={e.agent || "system"} />
        {isFinding && e.data?.severity && <SeverityBadge severity={e.data.severity} />}
        <span className="ml-auto text-[10px] text-slate-400">
          {new Date(e.ts * 1000).toLocaleTimeString()}
        </span>
      </div>
      <div className="text-slate-700">{e.message}</div>
      {e.type === "clause" && e.data?.preview && (
        <div className="mt-1 text-xs text-slate-400 line-clamp-2 italic">"{e.data.preview}"</div>
      )}
      {isFinding && e.data?.rationale && (
        <div className="mt-1 text-xs text-slate-500">{e.data.rationale}</div>
      )}
      {isFinding && e.data?.contract_sections?.length > 0 && (
        <div className="mt-1 text-xs text-slate-500">
          <span className="font-medium">Sections:</span> {e.data.contract_sections.join(" · ")}
        </div>
      )}
      {isFinding && e.data?.coverage_evidence && (
        <div className="mt-1 text-xs text-slate-500">
          <span className="font-medium">Evidence:</span> {e.data.coverage_evidence}
        </div>
      )}
    </div>
  );
}
