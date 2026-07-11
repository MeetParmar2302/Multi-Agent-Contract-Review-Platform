import { formatSimilarityPct } from "./formatSimilarity";

/** Pipeline agent nodes — order matches orchestrator execution. */
export const AGENT_FLOW_NODES = [
  {
    id: "extract",
    label: "Document Extractor",
    agent: "system",
    description: "OCR and text extraction",
  },
  {
    id: "split",
    label: "Clause Splitter",
    agent: "system",
    description: "Split document into clauses",
  },
  {
    id: "type_suggest",
    label: "Type Matcher",
    agent: "missing_clause",
    description: "Suggest contract type",
    optional: true,
  },
  {
    id: "classifier",
    label: "CUAD Classifier",
    agent: "classifier",
    description: "Label clauses and route agents",
  },
  {
    id: "embed",
    label: "Clause Embedder",
    agent: "missing_clause",
    description: "Embed clauses for template match",
  },
  {
    id: "missing_clause",
    label: "Missing Clause Agent",
    agent: "missing_clause",
    description: "Missing & weak clause checks",
    parallel: true,
  },
  {
    id: "legal",
    label: "Legal Agent",
    agent: "legal",
    parallel: true,
    description: "Legal policy risk review",
  },
  {
    id: "compliance",
    label: "Compliance Agent",
    agent: "compliance",
    parallel: true,
    description: "Compliance policy review",
  },
  {
    id: "financial",
    label: "Financial Agent",
    agent: "financial",
    parallel: true,
    description: "Financial policy review",
  },
  {
    id: "executive",
    label: "Executive Agent",
    agent: "executive",
    description: "Executive summary synthesis",
  },
  {
    id: "complete",
    label: "Complete",
    agent: "system",
    description: "Analysis finished",
  },
];

const NODE_ORDER = AGENT_FLOW_NODES.map((n) => n.id);
const DOMAIN_PARALLEL_IDS = new Set(["legal", "compliance", "financial"]);
const ANALYSIS_PARALLEL_IDS = new Set(["missing_clause", "legal", "compliance", "financial"]);
const OPTIONAL_IDS = new Set(["type_suggest"]);
const PARALLEL_START_ID = "missing_clause";

function trimDetail(message) {
  if (!message) return "";
  const m = String(message).trim();
  return m.length > 72 ? `${m.slice(0, 69)}…` : m;
}

function dedupeEvents(events) {
  const seen = new Set();
  const out = [];
  for (const ev of events) {
    if (ev?.seq != null) {
      const key = `seq:${ev.seq}`;
      if (seen.has(key)) continue;
      seen.add(key);
    }
    out.push(ev);
  }
  return out;
}

function countDetailForNode(nodeId, count) {
  if (count <= 0) return null;
  if (nodeId === "classifier") {
    return `${count} clause${count !== 1 ? "s" : ""} classified`;
  }
  if (nodeId === "missing_clause") {
    return `${count} finding${count !== 1 ? "s" : ""} flagged`;
  }
  if (DOMAIN_PARALLEL_IDS.has(nodeId)) {
    return `${count} risk${count !== 1 ? "s" : ""} flagged`;
  }
  return null;
}

function applyCountDetail(node) {
  const detail = countDetailForNode(node.id, node.count);
  if (detail) node.detail = detail;
}

function formatTypeSuggestionDetail(ev) {
  const type = ev.data?.suggested_contract_type;
  if (!type) return ev.message ? trimDetail(ev.message) : null;
  const pct = formatSimilarityPct(ev.data?.similarity);
  const base =
    pct != null
      ? `Suggested: ${type} (${pct}%) — confirm or change before continuing`
      : `Suggested: ${type} — confirm or change before continuing`;
  return trimDetail(base);
}

/** Skip granular per-clause finding lines on flow nodes — those stay in the event log. */
function eventDetailForNode(ev) {
  if (ev.type === "finding" || ev.type === "clause") return null;
  if (ev.type === "type_suggestion") return formatTypeSuggestionDetail(ev);
  if (ev.type === "thought" || ev.type === "status" || ev.type === "template_match" || ev.type === "summary") {
    return trimDetail(ev.message);
  }
  return ev.message ? trimDetail(ev.message) : null;
}

function summarizeParallelDetails(byId) {
  for (const id of ANALYSIS_PARALLEL_IDS) {
    const node = byId[id];
    if (!node) continue;
    if (node.count > 0) {
      applyCountDetail(node);
    } else if (node.status === "done" && !node.detail) {
      node.detail = "Complete";
    }
  }
  const classifier = byId.classifier;
  if (classifier?.count > 0) {
    applyCountDetail(classifier);
  }
}

function nodeIdForEvent(ev) {
  if (ev.type === "done" || (ev.agent === "system" && ev.phase === "done")) return "complete";
  if (ev.agent === "executive" || ev.phase === "summary" || ev.type === "summary") return "executive";

  if (ev.agent === "classifier" || ev.type === "clause") return "classifier";

  // missing_clause agent spans three sequential phases — resolve phase before parallel routing
  if (ev.agent === "missing_clause" || ev.agent === "template_match") {
    if (ev.phase === "type_suggest" || ev.type === "type_suggestion") return "type_suggest";
    if (ev.phase === "embed") return "embed";
    if (
      ev.phase === "template_match" ||
      ev.type === "template_match" ||
      (ev.type === "finding" && ev.phase === "template_match")
    ) {
      return "missing_clause";
    }
    return null;
  }

  if (DOMAIN_PARALLEL_IDS.has(ev.agent)) {
    if (ev.phase === "analyze" || ev.type === "finding" || ev.type === "thought") return ev.agent;
  }

  if (ev.agent === "system") {
    if (ev.phase === "split") return "split";
    if (ev.phase === "extract" || ev.phase === "start") return "extract";
  }

  return null;
}

function initNodes() {
  return AGENT_FLOW_NODES.map((n) => ({
    ...n,
    status: "pending",
    detail: "",
    count: 0,
  }));
}

function markPriorDone(byId, targetId, sawTypeSuggest) {
  const idx = NODE_ORDER.indexOf(targetId);
  for (let i = 0; i < idx; i++) {
    const id = NODE_ORDER[i];
    const node = byId[id];
    if (!node || node.status === "done" || node.status === "skipped") continue;
    if (OPTIONAL_IDS.has(id) && !sawTypeSuggest) {
      node.status = "skipped";
      node.detail = "Not needed";
      continue;
    }
    if (node.status === "active" || node.status === "pending") {
      node.status = "done";
    }
  }
}

function finishParallelAgents(byId) {
  for (const id of ANALYSIS_PARALLEL_IDS) {
    const node = byId[id];
    if (node?.status === "active") node.status = "done";
  }
}

/** Derive live status for each pipeline agent node from SSE events. */
export function buildAgentFlowState(events, { stopped = false } = {}) {
  const nodes = initNodes();
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));
  let lastActiveId = null;
  let sawTypeSuggest = false;
  let hasError = false;

  for (const ev of dedupeEvents(events)) {
    if (ev.type === "error") {
      hasError = true;
      if (lastActiveId && byId[lastActiveId]) {
        byId[lastActiveId].status = stopped ? "stopped" : "error";
        byId[lastActiveId].detail = trimDetail(ev.message) || "Error";
      }
      continue;
    }

    const nid = nodeIdForEvent(ev);
    if (!nid) continue;

    if (nid === "type_suggest") sawTypeSuggest = true;

    if (ANALYSIS_PARALLEL_IDS.has(nid)) {
      markPriorDone(byId, PARALLEL_START_ID, sawTypeSuggest);
      const node = byId[nid];
      node.status = "active";
      lastActiveId = nid;
      if (ev.type === "finding" && ev.data?.is_risk) {
        node.count += 1;
        applyCountDetail(node);
      } else {
        const detail = eventDetailForNode(ev);
        if (detail && node.count === 0) node.detail = detail;
      }
      continue;
    }

    markPriorDone(byId, nid, sawTypeSuggest);
    const node = byId[nid];
    node.status = "active";
    lastActiveId = nid;

    if (nid === "classifier" && ev.type === "clause") {
      node.count += 1;
      applyCountDetail(node);
    } else if (nid === "missing_clause" && ev.type === "finding" && ev.data?.is_risk) {
      node.count += 1;
      applyCountDetail(node);
    } else {
      const detail = eventDetailForNode(ev);
      if (detail) node.detail = detail;
    }

    if (nid === "executive") finishParallelAgents(byId);
    if (nid === "complete") {
      finishParallelAgents(byId);
      nodes.forEach((n) => {
        if (n.status !== "error" && n.status !== "stopped") n.status = "done";
      });
      byId.complete.detail = "Analysis complete";
    }
  }

  const isDone = events.some((e) => e.type === "done");

  if (isDone && !hasError) {
    nodes.forEach((n) => {
      if (n.status !== "error") n.status = "done";
    });
    summarizeParallelDetails(byId);
  } else if (stopped) {
    nodes.forEach((n) => {
      if (n.status === "active") {
        n.status = "stopped";
        n.detail = "Stopped";
      } else if (n.status === "pending") {
        n.status = "skipped";
        n.detail = "Skipped";
      }
    });
  } else if (lastActiveId) {
    const idx = NODE_ORDER.indexOf(lastActiveId);
    for (let i = 0; i < idx; i++) {
      const n = byId[NODE_ORDER[i]];
      if (!n) continue;
      if (OPTIONAL_IDS.has(n.id) && !sawTypeSuggest && n.status === "pending") {
        n.status = "skipped";
        n.detail = "Not needed";
      } else if (n.status === "active") {
        if (ANALYSIS_PARALLEL_IDS.has(lastActiveId) && ANALYSIS_PARALLEL_IDS.has(n.id)) continue;
        n.status = "done";
      }
    }
  }

  return nodes;
}

/** Split nodes into sequential sections for vertical layout (parallel group mid-pipeline). */
export function layoutAgentFlowNodes(nodes) {
  const parallelStart = NODE_ORDER.indexOf(PARALLEL_START_ID);
  const parallel = nodes.filter((n) => ANALYSIS_PARALLEL_IDS.has(n.id));
  const before = nodes.filter((n) => !ANALYSIS_PARALLEL_IDS.has(n.id) && NODE_ORDER.indexOf(n.id) < parallelStart);
  const after = nodes.filter((n) => !ANALYSIS_PARALLEL_IDS.has(n.id) && NODE_ORDER.indexOf(n.id) > parallelStart);
  return { before, parallel, after };
}
