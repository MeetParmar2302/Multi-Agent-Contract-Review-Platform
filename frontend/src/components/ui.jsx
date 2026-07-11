// Small shared UI primitives, kept intentionally plain.

export const AGENT_META = {
  legal: { label: "Legal", color: "bg-indigo-100 text-indigo-700 border-indigo-200", dot: "bg-indigo-500" },
  compliance: { label: "Compliance", color: "bg-amber-100 text-amber-700 border-amber-200", dot: "bg-amber-500" },
  financial: { label: "Financial", color: "bg-emerald-100 text-emerald-700 border-emerald-200", dot: "bg-emerald-500" },
  classifier: { label: "Clause Agent", color: "bg-sky-100 text-sky-700 border-sky-200", dot: "bg-sky-500" },
  executive: { label: "Executive", color: "bg-violet-100 text-violet-700 border-violet-200", dot: "bg-violet-500" },
  missing_clause: { label: "Missing Clause", color: "bg-teal-100 text-teal-700 border-teal-200", dot: "bg-teal-500" },
  template_match: { label: "Missing Clause", color: "bg-teal-100 text-teal-700 border-teal-200", dot: "bg-teal-500" },
  system: { label: "System", color: "bg-slate-100 text-slate-600 border-slate-200", dot: "bg-slate-400" },
};

const SEV = {
  critical: "bg-red-100 text-red-700 border-red-200",
  high: "bg-orange-100 text-orange-700 border-orange-200",
  medium: "bg-amber-100 text-amber-700 border-amber-200",
  low: "bg-slate-100 text-slate-600 border-slate-200",
  none: "bg-slate-50 text-slate-400 border-slate-200",
  unknown: "bg-slate-100 text-slate-500 border-slate-200",
};

export function SeverityBadge({ severity }) {
  const s = (severity || "unknown").toLowerCase();
  return (
    <span className={`inline-block px-2 py-0.5 text-xs font-semibold rounded border ${SEV[s] || SEV.unknown}`}>
      {s.toUpperCase()}
    </span>
  );
}

export function AgentBadge({ agent }) {
  const m = AGENT_META[agent] || AGENT_META.system;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs font-medium rounded border ${m.color}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${m.dot}`} />
      {m.label}
    </span>
  );
}

export function Button({ children, variant = "primary", className = "", ...props }) {
  const base =
    "inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition disabled:opacity-50 disabled:cursor-not-allowed";
  const variants = {
    primary: "bg-brand-600 text-white hover:bg-brand-700",
    ghost: "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50",
    danger: "bg-red-50 border border-red-200 text-red-700 hover:bg-red-100",
  };
  return (
    <button className={`${base} ${variants[variant]} ${className}`} {...props}>
      {children}
    </button>
  );
}

export function Card({ children, className = "" }) {
  return (
    <div className={`bg-white border border-slate-200 rounded-xl shadow-sm ${className}`}>
      {children}
    </div>
  );
}

export function Spinner({ className = "" }) {
  return (
    <svg className={`animate-spin h-4 w-4 ${className}`} viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  );
}
