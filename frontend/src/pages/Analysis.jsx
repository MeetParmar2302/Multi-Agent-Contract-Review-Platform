import { useEffect, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api, streamSSE } from "../lib/api";
import { Card, Spinner, SeverityBadge, AgentBadge, Button } from "../components/ui";
import ThoughtStream from "../components/ThoughtStream";
import ChatPanel from "../components/ChatPanel";

const TERMINAL = (s) => s === "done" || s === "error" || s === "cancelled";

export default function Analysis() {
  const { id } = useParams();
  const [contract, setContract] = useState(null);
  const [events, setEvents] = useState([]);
  const [tab, setTab] = useState("summary");
  const [contractTypes, setContractTypes] = useState([]);
  const abortRef = useRef(null);
  const kickedRef = useRef(false);
  const [runEpoch, setRunEpoch] = useState(0);
  const [cancelling, setCancelling] = useState(false);

  const fetchDetail = async () => {
    const c = await api(`/api/contracts/${id}`);
    setContract(c);
    return c;
  };

  useEffect(() => {
    api("/api/policy/contract-types")
      .then((res) => setContractTypes(res.types || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let stopped = false;
    (async () => {
      const c = await fetchDetail();
      if (stopped || TERMINAL(c.status)) {
        // Still try to replay buffered events if present.
      }
      abortRef.current = streamSSE(`/api/contracts/events/contract-${id}`, {
        onEvent: (ev) => {
          setEvents((prev) => {
            if (ev.seq != null && prev.some((p) => p.seq === ev.seq)) return prev;
            return [...prev, ev];
          });
          if (ev.type === "done" || ev.type === "error" || ev.type === "summary" || ev.type === "type_suggestion") {
            fetchDetail();
          }
        },
      });
    })();
    return () => {
      stopped = true;
      abortRef.current && abortRef.current();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, runEpoch]);

  useEffect(() => {
    kickedRef.current = false;
  }, [id]);

  // Recover contracts stuck at uploaded (backend crash / stale process).
  useEffect(() => {
    if (!contract || contract.status !== "uploaded" || events.length > 0 || kickedRef.current) return;
    const t = setTimeout(async () => {
      try {
        const res = await api(`/api/contracts/${id}/kick`, { method: "POST" });
        if (res?.started) {
          kickedRef.current = true;
          setRunEpoch((n) => n + 1);
          await fetchDetail();
        }
      } catch {
        /* ignore */
      }
    }, 5000);
    return () => clearTimeout(t);
  }, [contract, events.length, id]);

  if (!contract) return <div className="text-slate-400"><Spinner className="inline" /> Loading…</div>;

  const running = !TERMINAL(contract.status) && contract.status !== "awaiting_type";
  const summary = contract.executive_summary;
  const suggestedPct =
    contract.template_similarity != null
      ? Math.round(contract.template_similarity * 100)
      : null;

  const onStop = async () => {
    setCancelling(true);
    try {
      await api(`/api/contracts/${id}/cancel`, { method: "POST" });
      await fetchDetail();
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Link to="/old" className="text-sm text-slate-400 hover:text-slate-600">← Contracts</Link>
          <h1 className="text-xl font-semibold text-slate-900">{contract.filename}</h1>
          <p className="text-sm text-slate-500">
            Status: <span className="font-medium">{contract.status}</span>
            {contract.extraction_method && ` · extracted via ${contract.extraction_method}`}
            {contract.contract_type && (
              <> · type <span className="font-medium">{contract.contract_type}</span></>
            )}
          </p>
          {contract.suggested_contract_type && contract.status !== "awaiting_type" && (
            <p className="text-xs text-indigo-700 mt-1">
              Suggested: {contract.suggested_contract_type}
              {suggestedPct != null && ` (${suggestedPct}%)`}
              {contract.contract_type && ` · confirmed as ${contract.contract_type}`}
            </p>
          )}
          {contract.template_match_name && (
            <p className="text-xs text-teal-700 mt-1">
              Checklist template: {contract.template_match_name}
              {contract.template_similarity != null && ` (${(contract.template_similarity * 100).toFixed(0)}% similar)`}
              {contract.template_match_low_confidence && " — low confidence"}
            </p>
          )}
        </div>
        <div className="flex items-center gap-3 shrink-0">
          {running && (
            <Button variant="danger" onClick={onStop} disabled={cancelling}>
              {cancelling ? <Spinner /> : "Stop"}
            </Button>
          )}
          {summary?.overall_risk && (
            <div className="text-right">
              <div className="text-xs text-slate-400 mb-1">Overall risk</div>
              <SeverityBadge severity={summary.overall_risk} />
            </div>
          )}
        </div>
      </div>

      {contract.error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg px-4 py-3 text-sm">
          {contract.error}
        </div>
      )}

      {contract.status === "awaiting_type" && (
        <TypeConfirmPanel
          contract={contract}
          contractTypes={contractTypes}
          onConfirmed={() => {
            setRunEpoch((n) => n + 1);
            fetchDetail();
          }}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        {/* Left: live agent activity */}
        <Card className="lg:col-span-2 h-[640px] overflow-hidden">
          <ThoughtStream events={events} running={running} />
        </Card>

        {/* Right: tabbed results */}
        <Card className="lg:col-span-3 h-[640px] overflow-hidden flex flex-col">
          <div className="flex gap-1 px-3 pt-3 border-b border-slate-100">
            {[
              ["summary", "Executive Summary"],
              ["clauses", `Clauses (${contract.clauses.length})`],
              ["findings", `Findings (${contract.findings.filter((f) => f.is_risk).length})`],
              ["chat", "Chat"],
            ].map(([k, label]) => (
              <button
                key={k}
                onClick={() => setTab(k)}
                className={`px-3 py-2 text-sm font-medium rounded-t-lg ${
                  tab === k ? "bg-white text-brand-700 border-b-2 border-brand-600" : "text-slate-500 hover:text-slate-700"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="flex-1 overflow-hidden">
            {tab === "summary" && <SummaryView summary={summary} running={running} />}
            {tab === "clauses" && <ClausesView clauses={contract.clauses} />}
            {tab === "findings" && <FindingsView contract={contract} />}
            {/* Chat stays mounted so the conversation and any in-flight answer
                are preserved when switching tabs. */}
            <div className={tab === "chat" ? "h-full" : "hidden"}>
              <ChatPanel contractId={id} ready={!running} />
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function TypeConfirmPanel({ contract, contractTypes, onConfirmed }) {
  const defaultType =
    contract.suggested_contract_type || contract.user_selected_contract_type || "";
  const [selected, setSelected] = useState(defaultType);
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState("");
  const pct =
    contract.template_similarity != null
      ? Math.round(contract.template_similarity * 100)
      : null;
  const uploadHint = contract.user_selected_contract_type;
  const hintDiffers =
    uploadHint &&
    contract.suggested_contract_type &&
    uploadHint !== contract.suggested_contract_type;

  const onConfirm = async () => {
    if (!selected) {
      setErr("Please select a contract type.");
      return;
    }
    setSubmitting(true);
    setErr("");
    try {
      await api(`/api/contracts/${contract.id}/confirm-type`, {
        method: "POST",
        body: { contract_type: selected },
      });
      onConfirmed();
    } catch (e) {
      setErr(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-indigo-50 border border-indigo-200 rounded-xl px-4 py-4 space-y-3">
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h2 className="text-sm font-semibold text-indigo-900">Confirm contract type</h2>
          <p className="text-sm text-indigo-800 mt-1">
            We analyzed your upload and suggest a type below. Confirm or change it — missing-clause
            checks use the checklist for the type you choose.
          </p>
          <div className="flex flex-wrap gap-2 mt-2">
            {contract.suggested_contract_type && (
              <span className="inline-flex items-center gap-1 text-xs font-medium bg-indigo-100 text-indigo-800 border border-indigo-200 rounded-full px-2.5 py-1">
                Suggested: {contract.suggested_contract_type}
                {pct != null && ` (${pct}%)`}
              </span>
            )}
            {uploadHint && (
              <span className="inline-flex items-center gap-1 text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200 rounded-full px-2.5 py-1">
                Upload hint: {uploadHint}
                {hintDiffers ? " (differs from suggestion)" : null}
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
            className="text-sm border border-indigo-200 rounded-lg px-3 py-2 bg-white"
          >
            <option value="">Select type…</option>
            {contractTypes.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <Button onClick={onConfirm} disabled={submitting}>
            {submitting ? <Spinner /> : "Continue analysis"}
          </Button>
        </div>
      </div>
      {err && <p className="text-sm text-red-600">{err}</p>}
    </div>
  );
}

function SummaryView({ summary, running }) {
  if (!summary) {
    return (
      <div className="p-6 text-slate-400 text-sm">
        {running ? "The executive summary will appear when analysis completes." : "No summary available."}
      </div>
    );
  }
  const counts = summary.counts_by_severity || {};
  return (
    <div className="p-5 overflow-y-auto scroll-thin h-full space-y-5">
      <div className="grid grid-cols-4 gap-2">
        {["critical", "high", "medium", "low"].map((s) => (
          <div key={s} className="text-center border border-slate-100 rounded-lg py-3">
            <div className="text-2xl font-semibold text-slate-800">{counts[s] ?? 0}</div>
            <div className="text-xs uppercase tracking-wide text-slate-400">{s}</div>
          </div>
        ))}
      </div>
      <p className="text-sm text-slate-700 leading-relaxed">{summary.overview}</p>

      {summary.key_risks?.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Key risks</h3>
          <div className="space-y-2">
            {summary.key_risks.map((r, i) => (
              <div key={i} className="border border-slate-100 rounded-lg p-3">
                <div className="flex items-center gap-2 mb-1">
                  <AgentBadge agent={r.agent} />
                  <SeverityBadge severity={r.severity} />
                  <span className="text-xs text-slate-400">{r.clause_label}</span>
                </div>
                <div className="text-sm font-medium text-slate-800">{r.title}</div>
                <div className="text-sm text-slate-500">{r.summary}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {summary.recommendations?.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Recommendations</h3>
          <ul className="list-disc pl-5 space-y-1 text-sm text-slate-600">
            {summary.recommendations.map((r, i) => <li key={i}>{r}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

function ClausesView({ clauses }) {
  return (
    <div className="overflow-y-auto scroll-thin h-full divide-y divide-slate-50">
      {clauses.map((c) => (
        <div key={c.id} className="p-4">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-xs font-mono text-slate-400">#{c.idx + 1}</span>
            <span className="text-sm font-semibold text-slate-800">{c.heading || "Clause"}</span>
            <span className="px-2 py-0.5 text-xs rounded bg-sky-50 text-sky-700 border border-sky-200">
              {c.label}
            </span>
            {c.label_confidence != null && (
              <span className="text-xs text-slate-400">conf {c.label_confidence.toFixed(2)} · {c.label_method}</span>
            )}
            {(c.routed_agents || []).map((a) => <AgentBadge key={a} agent={a} />)}
          </div>
          <p className="text-sm text-slate-600 line-clamp-3">{c.text}</p>
        </div>
      ))}
    </div>
  );
}

function CoverageMeta({ finding }) {
  const sections = finding.contract_sections?.filter(Boolean) ?? [];
  const evidence = finding.coverage_evidence?.trim();
  if (!sections.length && !evidence) return null;
  return (
    <div className="mt-2 space-y-1.5 rounded-md bg-slate-50 border border-slate-100 px-2.5 py-2">
      {sections.length > 0 && (
        <p className="text-xs text-slate-600">
          <span className="font-medium text-slate-700">Contract sections:</span>{" "}
          {sections.join(" · ")}
        </p>
      )}
      {evidence && (
        <p className="text-xs text-slate-600">
          <span className="font-medium text-slate-700">Evidence:</span> {evidence}
        </p>
      )}
    </div>
  );
}

function FindingsView({ contract }) {
  const risks = contract.findings.filter((f) => f.is_risk);
  const missing = risks.filter((f) => f.is_missing_clause);
  const weak = risks.filter((f) => f.is_weak_clause);
  const clauseRisks = risks.filter((f) => !f.is_missing_clause && !f.is_weak_clause);
  const clauseById = Object.fromEntries(contract.clauses.map((c) => [c.id, c]));
  const order = { critical: 0, high: 1, medium: 2, low: 3, none: 4 };
  const sortFn = (a, b) => (order[a.severity] ?? 9) - (order[b.severity] ?? 9);
  clauseRisks.sort(sortFn);
  missing.sort(sortFn);
  weak.sort(sortFn);

  if (risks.length === 0) {
    return <div className="p-6 text-slate-400 text-sm">No risks flagged.</div>;
  }
  return (
    <div className="overflow-y-auto scroll-thin h-full divide-y divide-slate-50">
      {missing.length > 0 && (
        <div className="p-4 bg-teal-50/40">
          <h3 className="text-sm font-semibold text-teal-800 mb-2">Missing clauses ({missing.length})</h3>
          {missing.map((f) => (
            <div key={f.id} className="mb-3 last:mb-0 border border-teal-100 rounded-lg p-3 bg-white">
              <div className="flex items-center gap-2 flex-wrap mb-1">
                <AgentBadge agent={f.agent} />
                <SeverityBadge severity={f.severity} />
                <span className="text-xs text-slate-400">structural gap</span>
              </div>
              <p className="text-sm text-slate-700">{f.rationale}</p>
              <CoverageMeta finding={f} />
              {f.standard_reference && (
                <p className="text-xs text-slate-500 mt-1">
                  <span className="font-medium">Expected:</span> {f.standard_reference}
                </p>
              )}
              {f.recommendation && (
                <p className="text-xs text-emerald-700 mt-1">
                  <span className="font-medium">Recommendation:</span> {f.recommendation}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
      {weak.length > 0 && (
        <div className="p-4 bg-amber-50/50">
          <h3 className="text-sm font-semibold text-amber-900 mb-2">Weak coverage ({weak.length})</h3>
          {weak.map((f) => (
            <div key={f.id} className="mb-3 last:mb-0 border border-amber-100 rounded-lg p-3 bg-white">
              <div className="flex items-center gap-2 flex-wrap mb-1">
                <AgentBadge agent={f.agent} />
                <SeverityBadge severity={f.severity} />
                <span className="text-xs text-slate-400">thin vs standard</span>
              </div>
              <p className="text-sm text-slate-700">{f.rationale}</p>
              <CoverageMeta finding={f} />
              {f.standard_reference && (
                <p className="text-xs text-slate-500 mt-1">
                  <span className="font-medium">Standard:</span> {f.standard_reference}
                </p>
              )}
              {f.recommendation && (
                <p className="text-xs text-emerald-700 mt-1">
                  <span className="font-medium">Recommendation:</span> {f.recommendation}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
      {clauseRisks.map((f) => {
        const c = clauseById[f.clause_id];
        return (
          <div key={f.id} className="p-4">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <AgentBadge agent={f.agent} />
              <SeverityBadge severity={f.severity} />
              <span className="text-xs text-slate-400">
                #{(c?.idx ?? 0) + 1} · {c?.label}
              </span>
            </div>
            <p className="text-sm text-slate-700">{f.rationale}</p>
            {f.policy_reference && (
              <p className="text-xs text-slate-500 mt-1"><span className="font-medium">Policy:</span> {f.policy_reference}</p>
            )}
            {f.recommendation && (
              <div className="text-xs text-emerald-700 mt-1 space-y-1">
                <span className="font-medium">Recommendation:</span>
                {f.agent === "legal" ? (
                  f.recommendation.split("\n").map((line, j) => (
                    <p key={j} className="pl-0">{line}</p>
                  ))
                ) : (
                  <p>{f.recommendation}</p>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
