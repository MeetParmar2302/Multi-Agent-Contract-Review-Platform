import { useEffect, useRef, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Button, Card, Spinner, SeverityBadge } from "../components/ui";

const STATUS_LABEL = {
  uploaded: "Queued",
  extracting: "Extracting",
  split: "Splitting",
  awaiting_type: "Confirm type",
  classified: "Classifying",
  analyzing: "Analyzing",
  done: "Done",
  error: "Error",
  cancelled: "Cancelled",
};

const TERMINAL = new Set(["done", "error", "cancelled", "awaiting_type"]);
const isRunning = (status) => !TERMINAL.has(status);

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [contracts, setContracts] = useState([]);
  const [contractTypes, setContractTypes] = useState([]);
  const [selectedType, setSelectedType] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [cancellingId, setCancellingId] = useState(null);
  const fileRef = useRef();

  const load = async () => {
    try {
      setContracts(await api("/api/contracts"));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    api("/api/policy/contract-types")
      .then((res) => setContractTypes(res.types || []))
      .catch(() => {});
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  const onUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (selectedType) fd.append("contract_type", selectedType);
      const res = await api("/api/contracts/upload", { method: "POST", body: fd });
      navigate(`/old/contracts/${res.contract_id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const onCancel = async (contractId) => {
    setCancellingId(contractId);
    setError("");
    try {
      await api(`/api/contracts/${contractId}/cancel`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setCancellingId(null);
    }
  };

  const templatePending = user?.template_status !== "submitted";

  return (
    <div className="space-y-6">
      {templatePending && (
        <div className="bg-amber-50 border border-amber-200 text-amber-800 rounded-xl px-4 py-3 text-sm flex items-center justify-between">
          <span>
            Your company policy template isn't submitted yet — findings are flagged
            against it. Fill it in the Policy Portal for accurate risk scoring.
          </span>
          <Link to="/old/policy" className="font-medium underline">Open Policy Portal →</Link>
        </div>
      )}

      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Contracts</h1>
          <p className="text-slate-500 text-sm">
            Upload a contract — you’ll confirm the type on the next screen after we suggest one.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <select
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="text-sm border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-700"
            aria-label="Contract type"
          >
            <option value="">Expected type (optional hint)</option>
            {contractTypes.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <input ref={fileRef} type="file" accept=".pdf,.docx,.txt,.md" hidden onChange={onUpload} />
          <Button onClick={() => fileRef.current?.click()} disabled={uploading}>
            {uploading ? <Spinner /> : "＋"} Upload contract
          </Button>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      <Card>
        {loading ? (
          <div className="p-8 text-center text-slate-400"><Spinner className="inline" /> Loading…</div>
        ) : contracts.length === 0 ? (
          <div className="p-10 text-center text-slate-400">
            No contracts yet. Upload a PDF/DOCX to begin.
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-left text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-4 py-3 font-medium">Contract</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Overall risk</th>
                <th className="px-4 py-3 font-medium">Risks</th>
                <th className="px-4 py-3 font-medium">Extraction</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {contracts.map((c) => (
                <tr key={c.id} className="border-b border-slate-50 hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-800">{c.filename}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center gap-1.5 text-slate-600">
                      {TERMINAL.has(c.status) ? null : (
                        <span className="w-1.5 h-1.5 rounded-full bg-brand-500 thinking-dot" />
                      )}
                      {STATUS_LABEL[c.status] || c.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {c.overall_risk ? <SeverityBadge severity={c.overall_risk} /> : <span className="text-slate-300">—</span>}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{c.total_risks ?? "—"}</td>
                  <td className="px-4 py-3 text-slate-500">{c.extraction_method || "—"}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-3">
                      {isRunning(c.status) && (
                        <button
                          type="button"
                          onClick={() => onCancel(c.id)}
                          disabled={cancellingId === c.id}
                          className="text-red-600 font-medium hover:underline disabled:opacity-50"
                        >
                          {cancellingId === c.id ? <Spinner className="inline" /> : "Stop"}
                        </button>
                      )}
                      <Link to={`/old/contracts/${c.id}`} className="text-brand-600 font-medium hover:underline">
                        Open →
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
