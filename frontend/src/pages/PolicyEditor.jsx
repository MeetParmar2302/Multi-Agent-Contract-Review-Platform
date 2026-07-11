import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Button, Card, Spinner } from "../components/ui";
import { AUTOFILL } from "../lib/policyAutofill";

const SECTIONS = [
  { key: "legal", title: "Legal", desc: "One field per CUAD label routed to the legal agent (29 labels). Use Auto to fill recommended buyer-side positions.", dot: "bg-indigo-500" },
  { key: "compliance", title: "Compliance", desc: "Restrictive covenants, audit, data, anti-corruption, change of control, assignment, insurance, governing law, deadlines.", dot: "bg-amber-500" },
  { key: "financial", title: "Financial", desc: "Pricing, commitments, caps, liquidated damages, auto-renewal.", dot: "bg-emerald-500" },
];

const CONTRACT_TYPES = [
  "NDA", "MSA", "SaaS Agreement", "Employment Agreement",
  "Service Agreement", "Lease Agreement", "License Agreement", "Vendor Agreement",
  "Sponsorship Agreement",
];

const DEFAULT_REQ = { use_general: true, custom_template_id: null, custom_text: "" };

function ensureFieldShape(field) {
  if (!field || typeof field !== "object") return field;
  return {
    ...field,
    by_contract_type:
      field.by_contract_type && typeof field.by_contract_type === "object"
        ? field.by_contract_type
        : {},
  };
}

function ensureSectionFields(section) {
  if (!section || typeof section !== "object") return section;
  return Object.fromEntries(
    Object.entries(section).map(([k, f]) => [k, ensureFieldShape(f)])
  );
}

function normalizeSections(sections) {
  const reqs = {};
  for (const t of CONTRACT_TYPES) {
    reqs[t] = { ...DEFAULT_REQ, ...(sections?.contract_requirements?.[t] || {}) };
  }
  const out = { ...sections, contract_requirements: reqs };
  for (const key of ["legal", "compliance", "financial"]) {
    if (out[key]) out[key] = ensureSectionFields(out[key]);
  }
  return out;
}

function countOverrides(field) {
  const bct = field.by_contract_type || {};
  return Object.values(bct).filter(
    (ov) => (ov?.description || "").trim() || (ov?.meaning || "").trim()
  ).length;
}

function isFieldFilled(field) {
  const f = ensureFieldShape(field);
  if ((f.value || "").trim()) return true;
  return Object.values(f.by_contract_type || {}).some(
    (ov) => (ov?.description || "").trim() || (ov?.meaning || "").trim()
  );
}

function patchContractReq(prev, contractType, patch) {
  const reqs = { ...(prev.contract_requirements || {}) };
  for (const t of CONTRACT_TYPES) {
    if (!reqs[t]) reqs[t] = { ...DEFAULT_REQ };
  }
  reqs[contractType] = { ...DEFAULT_REQ, ...(reqs[contractType] || {}), ...patch };
  return { ...prev, contract_requirements: reqs };
}

function ContractTypeOverrides({ field, sectionKey, fieldKey, onChange, onRemove, onAdd }) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickType, setPickType] = useState("");
  const overrides = field.by_contract_type || {};
  const usedTypes = new Set(Object.keys(overrides));
  const availableTypes = CONTRACT_TYPES.filter((t) => !usedTypes.has(t));

  const confirmAdd = () => {
    if (!pickType) return;
    onAdd(sectionKey, fieldKey, pickType);
    setPickType("");
    setPickerOpen(false);
  };

  return (
    <div className="mt-2 space-y-3">
      {Object.entries(overrides).map(([ctype, ov]) => (
        <div
          key={ctype}
          className="rounded-lg border border-brand-100 bg-brand-50/40 p-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-brand-800">{ctype}</span>
            <button
              type="button"
              onClick={() => onRemove(sectionKey, fieldKey, ctype)}
              className="text-xs text-slate-400 hover:text-red-600"
              aria-label={`Remove ${ctype} override`}
            >
              Remove
            </button>
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Meaning for {ctype}
            </label>
            <input
              type="text"
              value={ov?.meaning || ""}
              placeholder={`What this field means for a ${ctype}`}
              onChange={(e) =>
                onChange(sectionKey, fieldKey, ctype, { meaning: e.target.value })
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
            />
          </div>
          <div>
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Policy position for {ctype}
            </label>
            <textarea
              rows={2}
              value={ov?.description || ""}
              placeholder={`Your acceptable position when reviewing a ${ctype}`}
              onChange={(e) =>
                onChange(sectionKey, fieldKey, ctype, { description: e.target.value })
              }
              className="w-full resize-y rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
            />
          </div>
        </div>
      ))}

      {availableTypes.length > 0 && !pickerOpen && (
        <button
          type="button"
          onClick={() => {
            setPickType(availableTypes[0]);
            setPickerOpen(true);
          }}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-700 hover:text-brand-900"
          title="Add contract-type-specific meaning and policy position"
        >
          <span className="flex h-5 w-5 items-center justify-center rounded-full border border-brand-300 bg-white text-sm leading-none">
            +
          </span>
          Add position for a specific contract type
        </button>
      )}

      {pickerOpen && availableTypes.length > 0 && (
        <div className="flex flex-wrap items-end gap-2 rounded-lg border border-dashed border-brand-200 bg-white p-3">
          <div className="min-w-[10rem] flex-1">
            <label className="mb-1 block text-[11px] font-medium text-slate-500">
              Contract type
            </label>
            <select
              value={pickType}
              onChange={(e) => setPickType(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
            >
              {availableTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={confirmAdd}
            className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
          >
            Add
          </button>
          <button
            type="button"
            onClick={() => {
              setPickerOpen(false);
              setPickType("");
            }}
            className="rounded-lg px-3 py-1.5 text-xs text-slate-500 hover:text-slate-700"
          >
            Cancel
          </button>
        </div>
      )}
    </div>
  );
}

function Toggle({ checked, onChange, label, hint }) {
  return (
    <button
      type="button"
      onClick={onChange}
      role="switch"
      aria-checked={checked}
      className="group inline-flex items-center gap-2.5 select-none"
    >
      <span
        className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors ${
          checked ? "bg-brand-600" : "bg-slate-300"
        }`}
      >
        <span
          className={`inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform ${
            checked ? "translate-x-5" : "translate-x-0.5"
          }`}
        />
      </span>
      <span className="text-left">
        <span className={`block text-sm font-semibold ${checked ? "text-brand-700" : "text-slate-700"}`}>
          {label}
        </span>
        {hint && <span className="block text-xs text-slate-400">{hint}</span>}
      </span>
    </button>
  );
}

export default function PolicyEditor() {
  const { refreshTemplateStatus } = useAuth();
  const [sections, setSections] = useState(null);
  const [status, setStatus] = useState("draft");
  const [active, setActive] = useState("legal");
  const [contractType, setContractType] = useState("NDA");
  const [clausePreview, setClausePreview] = useState(null);
  const [previewError, setPreviewError] = useState("");
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [msg, setMsg] = useState("");
  // Per-section "Auto" toggle state, e.g. { financial: true }.
  const [auto, setAuto] = useState({});
  // Per-section snapshot of values taken before autofill, to restore on toggle-off.
  const autoSnapshots = useRef({});

  useEffect(() => {
    api("/api/policy/template").then((t) => {
      setSections(normalizeSections(t.sections));
      setStatus(t.status);
    });
  }, []);

  const req = sections?.contract_requirements?.[contractType] || DEFAULT_REQ;
  const useGeneral = req.use_general !== false;

  useEffect(() => {
    if (!useGeneral) {
      setClausePreview(null);
      setPreviewError("");
      return;
    }
    setPreviewError("");
    api(`/api/policy/contract-types/${encodeURIComponent(contractType)}/clauses`)
      .then(setClausePreview)
      .catch(() => {
        setClausePreview(null);
        setPreviewError("Could not load general clauses for this contract type.");
      });
  }, [contractType, useGeneral]);

  const setValue = (section, field, value) => {
    setSections((prev) => ({
      ...prev,
      [section]: {
        ...prev[section],
        [field]: { ...ensureFieldShape(prev[section][field]), value },
      },
    }));
    if (auto[section]) setAuto((a) => ({ ...a, [section]: false }));
  };

  const setOverride = (section, fieldKey, contractType, patch) => {
    setSections((prev) => {
      const field = ensureFieldShape(prev[section][fieldKey]);
      const bct = { ...(field.by_contract_type || {}) };
      bct[contractType] = { meaning: "", description: "", ...(bct[contractType] || {}), ...patch };
      return {
        ...prev,
        [section]: {
          ...prev[section],
          [fieldKey]: { ...field, by_contract_type: bct },
        },
      };
    });
    if (auto[section]) setAuto((a) => ({ ...a, [section]: false }));
  };

  const addOverride = (section, fieldKey, contractType) => {
    setOverride(section, fieldKey, contractType, { meaning: "", description: "" });
  };

  const removeOverride = (section, fieldKey, contractType) => {
    setSections((prev) => {
      const field = ensureFieldShape(prev[section][fieldKey]);
      const bct = { ...(field.by_contract_type || {}) };
      delete bct[contractType];
      return {
        ...prev,
        [section]: {
          ...prev[section],
          [fieldKey]: { ...field, by_contract_type: bct },
        },
      };
    });
  };

  const toggleAuto = (section) => {
    if (!sections) return;
    const isOn = !!auto[section];
    const map = AUTOFILL[section] || {};
    setSections((prev) => {
      const sec = prev[section] || {};
      if (!isOn) {
        autoSnapshots.current[section] = Object.fromEntries(
          Object.entries(sec).map(([k, f]) => [k, f.value || ""])
        );
        const filled = Object.fromEntries(
          Object.entries(sec).map(([k, f]) => {
            if ((f.value || "").trim()) return [k, f];
            return [k, { ...f, value: map[k] ?? "" }];
          })
        );
        return { ...prev, [section]: filled };
      }
      const snap = autoSnapshots.current[section] || {};
      const restored = Object.fromEntries(
        Object.entries(sec).map(([k, f]) => [k, { ...f, value: snap[k] ?? "" }])
      );
      return { ...prev, [section]: restored };
    });
    setAuto((a) => ({ ...a, [section]: !isOn }));
  };

  const clearSection = (section) => {
    if (!sections) return;
    setSections((prev) => {
      const sec = prev[section] || {};
      const cleared = Object.fromEntries(
        Object.entries(sec).map(([k, f]) => [k, { ...f, value: "" }])
      );
      return { ...prev, [section]: cleared };
    });
    delete autoSnapshots.current[section];
    setAuto((a) => ({ ...a, [section]: false }));
  };

  const setUseGeneral = (val) =>
    setSections((prev) => patchContractReq(prev, contractType, { use_general: val }));

  const setCustomText = (text) =>
    setSections((prev) => patchContractReq(prev, contractType, { custom_text: text, use_general: false }));

  const setCustomTemplateId = (id) =>
    setSections((prev) => patchContractReq(prev, contractType, {
      use_general: false,
      custom_template_id: id,
    }));

  const uploadCustom = async (file) => {
    if (!file) return;
    setUploading(true);
    setMsg("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("name", `Custom ${contractType}`);
      fd.append("contract_type", contractType);
      const token = localStorage.getItem("cra_token");
      const res = await fetch("/api/templates", {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!res.ok) throw new Error(await res.text());
      const summary = await res.json();
      setSections((prev) => patchContractReq(prev, contractType, {
        use_general: false,
        custom_template_id: summary.id,
      }));
      setMsg(`Custom template uploaded (${summary.clause_count} clauses). Save to apply.`);
    } catch (e) {
      setMsg(e.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const save = async (submit) => {
    setSaving(true);
    setMsg("");
    try {
      const t = await api("/api/policy/template", {
        method: "PUT",
        body: { sections, submit },
      });
      setSections(normalizeSections(t.sections));
      setStatus(t.status);
      refreshTemplateStatus(t.status);
      setMsg(submit ? "Policy submitted." : "Draft saved.");
    } catch (e) {
      setMsg(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (!sections)
    return (
      <div className="text-slate-400">
        <Spinner className="inline" /> Loading template…
      </div>
    );

  const countFilled = (key) =>
    Object.values(sections[key] || {}).filter((f) => isFieldFilled(f)).length;
  const totalFor = (key) => Object.keys(sections[key] || {}).length;

  const fields = sections[active] || {};
  const filledCount = countFilled(active);
  const total = totalFor(active);
  const pct = total ? Math.round((filledCount / total) * 100) : 0;
  const activeMeta = SECTIONS.find((s) => s.key === active);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Policy Portal</h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-500">
            Company risk policies plus standard contract templates for missing-clause
            checks. The legal, compliance, and financial agents flag clauses against these.
          </p>
        </div>
        <span
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
            status === "submitted"
              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
              : "border-amber-200 bg-amber-50 text-amber-700"
          }`}
        >
          <span className={`h-1.5 w-1.5 rounded-full ${status === "submitted" ? "bg-emerald-500" : "bg-amber-500"}`} />
          {status === "submitted" ? "Submitted" : "Draft"}
        </span>
      </div>

      <h2 className="text-sm font-semibold text-slate-700">Company risk policies</h2>
      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        {SECTIONS.map((s) => {
          const isActive = active === s.key;
          const filled = countFilled(s.key);
          const tot = totalFor(s.key);
          return (
            <button
              key={s.key}
              onClick={() => setActive(s.key)}
              className={`flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition ${
                isActive
                  ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <span className={`h-2 w-2 rounded-full ${s.dot}`} />
              {s.title}
              <span
                className={`ml-1 rounded-full px-1.5 py-0.5 text-[11px] font-semibold ${
                  isActive ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500"
                }`}
              >
                {filled}/{tot}
              </span>
            </button>
          );
        })}
      </div>

      {/* Editor card */}
      <Card className="overflow-hidden">
        {/* Card header */}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-slate-100 bg-slate-50/60 px-6 py-4">
          <p className="text-sm text-slate-500">{activeMeta?.desc}</p>
          <Toggle
            checked={!!auto[active]}
            onChange={() => toggleAuto(active)}
            label="Auto"
            hint={
              Object.keys(AUTOFILL[active] || {}).length
                ? `Fill with recommended ${activeMeta?.title?.toLowerCase()} positions`
                : "Recommended positions coming soon"
            }
          />
          <Button
            type="button"
            variant="ghost"
            className="text-sm text-slate-600"
            onClick={() => clearSection(active)}
            disabled={filledCount === 0}
          >
            Clear all
          </Button>
        </div>

        {/* Progress */}
        <div className="px-6 pt-5">
          <div className="mb-1.5 flex items-center justify-between text-xs">
            <span className="font-medium text-slate-500">
              {filledCount} of {total} fields filled
            </span>
            <span className="text-slate-400">{pct}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-brand-600 transition-all duration-300"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>

        {/* Fields */}
        <div className="space-y-4 p-6">
          {Object.entries(fields).map(([key, field]) => {
            const shaped = ensureFieldShape(field);
            const isFilled = isFieldFilled(shaped);
            const isAuto =
              !!auto[active] &&
              AUTOFILL[active]?.[key] !== undefined &&
              AUTOFILL[active][key] === shaped.value;
            const overrideCount = countOverrides(shaped);
            return (
              <div
                key={key}
                className={`rounded-xl border p-4 transition ${
                  isFilled ? "border-slate-200 bg-white" : "border-dashed border-slate-200 bg-slate-50/40"
                }`}
              >
                <div className="mb-1 flex items-center justify-between gap-2">
                  <label className="text-sm font-semibold text-slate-800">{shaped.label}</label>
                  <div className="flex items-center gap-2">
                    {overrideCount > 0 && (
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600">
                        {overrideCount} contract type{overrideCount > 1 ? "s" : ""}
                      </span>
                    )}
                    {isAuto && (
                      <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
                        Auto
                      </span>
                    )}
                  </div>
                </div>
                <p className="mb-1 text-xs leading-relaxed text-slate-400">{shaped.guidance}</p>
                <p className="mb-2 text-[11px] font-medium text-slate-500">General position (all contract types)</p>
                <textarea
                  rows={3}
                  value={shaped.value || ""}
                  placeholder={shaped.placeholder}
                  onChange={(e) => setValue(active, key, e.target.value)}
                  className="w-full resize-y rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-100"
                />
                <ContractTypeOverrides
                  field={shaped}
                  sectionKey={active}
                  fieldKey={key}
                  onChange={setOverride}
                  onRemove={removeOverride}
                  onAdd={addOverride}
                />
              </div>
            );
          })}
        </div>
      </Card>

      <h2 className="text-sm font-semibold text-slate-700">Required clauses by contract type</h2>
      <Card className="p-6 space-y-4">
        <p className="text-xs text-slate-500">
          At analysis time your contract is matched to the closest standard template.
          Missing clauses are those in the standard but not found in your upload.
        </p>
        <div className="flex flex-wrap gap-4 items-end">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Contract type</label>
            <select
              value={contractType}
              onChange={(e) => setContractType(e.target.value)}
              className="border border-slate-200 rounded-lg px-3 py-2 text-sm"
            >
              {CONTRACT_TYPES.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={useGeneral}
              onChange={(e) => setUseGeneral(e.target.checked)}
              className="rounded border-slate-300"
            />
            Use general clauses
          </label>
        </div>

        {useGeneral && clausePreview && (
          <div className="border border-slate-100 rounded-lg p-4 bg-slate-50/50 max-h-64 overflow-y-auto">
            <p className="text-xs font-medium text-slate-500 mb-2">
              General template: {clausePreview.name} ({clausePreview.clauses?.length || 0} clauses)
            </p>
            <ul className="space-y-2">
              {(clausePreview.clauses || []).map((c) => (
                <li key={c.index} className="text-sm">
                  <span className="font-medium text-slate-800">{c.heading || `Clause ${c.index + 1}`}</span>
                  <p className="text-xs text-slate-500 line-clamp-2">{c.text}</p>
                </li>
              ))}
            </ul>
          </div>
        )}

        {useGeneral && !clausePreview && previewError && (
          <p className="text-xs text-amber-700 bg-amber-50 border border-amber-100 rounded-lg px-3 py-2">
            {previewError}
          </p>
        )}

        {!useGeneral && (
          <div className="space-y-4 border border-slate-100 rounded-lg p-4 bg-slate-50/30">
            <p className="text-sm text-slate-600">
              Provide your company&apos;s standard <strong>{contractType}</strong> contract.
              Missing-clause checks will compare uploads against this instead of the general template.
            </p>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Paste or write your standard contract
              </label>
              <p className="text-xs text-slate-400 mb-1.5">
                Include numbered sections (e.g. 1. CONFIDENTIALITY). Save draft to register the template.
              </p>
              <textarea
                rows={8}
                value={req.custom_text || ""}
                placeholder={`Example:\n\n1. SCOPE OF SERVICES\nThe Provider shall deliver...\n\n2. PAYMENT TERMS\nClient shall pay within 30 days...`}
                onChange={(e) => setCustomText(e.target.value)}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm font-mono focus:border-brand-500 focus:ring-2 focus:ring-brand-100 outline-none"
              />
            </div>
            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-slate-200" />
              </div>
              <div className="relative flex justify-center text-xs">
                <span className="bg-white px-2 text-slate-400">or upload a file</span>
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Upload standard contract file</label>
              <input
                type="file"
                accept=".txt,.md,.pdf,.docx"
                disabled={uploading}
                onChange={(e) => uploadCustom(e.target.files?.[0])}
                className="text-sm"
              />
            </div>
            {req.custom_template_id && (
              <p className="text-xs text-emerald-700">
                Registered custom template: {req.custom_template_id}
              </p>
            )}
          </div>
        )}
      </Card>

      {/* Sticky action bar */}
      <div className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white/90 px-4 py-3 shadow-sm backdrop-blur">
        <Button variant="ghost" onClick={() => save(false)} disabled={saving}>
          {saving && <Spinner />} Save draft
        </Button>
        <Button onClick={() => save(true)} disabled={saving}>
          {saving && <Spinner />} Submit policy
        </Button>
        {msg && <span className="text-sm text-slate-500">{msg}</span>}
      </div>
    </div>
  );
}
