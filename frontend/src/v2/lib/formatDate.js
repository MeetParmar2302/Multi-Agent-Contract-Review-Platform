/** Backend stores UTC; naive ISO strings without offset are treated as UTC. */
export function parseApiDate(iso) {
  if (iso == null || iso === "") return null;
  const s = typeof iso === "string" ? iso.trim() : iso;
  if (typeof s === "string") {
    const normalized = s.includes(" ") && !s.includes("T") ? s.replace(" ", "T") : s;
    const naiveIso =
      /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(normalized) &&
      !normalized.endsWith("Z") &&
      !/[+-]\d{2}:\d{2}$/.test(normalized);
    const d = new Date(naiveIso ? `${normalized}Z` : normalized);
    return Number.isNaN(d.getTime()) ? null : d;
  }
  const d = new Date(s);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function formatDateTime(iso) {
  const d = parseApiDate(iso);
  if (!d) return "—";
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatDate(iso) {
  const d = parseApiDate(iso);
  if (!d) return "—";
  return d.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
