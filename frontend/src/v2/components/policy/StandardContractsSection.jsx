import { useEffect, useState } from "react";
import { api } from "../../../lib/api";
import { Button } from "../ui/button";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { Badge } from "../ui/badge";
import { Loader2, FileText, Info, CheckCircle2 } from "lucide-react";
import { cn } from "../../lib/cn";

export const CONTRACT_TYPES = [
  "NDA",
  "MSA",
  "SaaS Agreement",
  "Employment Agreement",
  "Service Agreement",
  "Lease Agreement",
  "License Agreement",
  "Vendor Agreement",
  "Sponsorship Agreement",
];

export const DEFAULT_REQ = { use_general: true, custom_template_id: null, custom_text: "" };

export function patchContractReq(prev, contractType, patch) {
  const reqs = { ...(prev.contract_requirements || {}) };
  for (const t of CONTRACT_TYPES) {
    if (!reqs[t]) reqs[t] = { ...DEFAULT_REQ };
  }
  reqs[contractType] = { ...DEFAULT_REQ, ...(reqs[contractType] || {}), ...patch };
  return { ...prev, contract_requirements: reqs };
}

/** Preserve server policy sections; only backfill missing contract type configs. */
export function mergeSectionsFromServer(sections) {
  if (!sections) return null;
  const merged = { ...sections };
  const reqs = {};
  for (const t of CONTRACT_TYPES) {
    const existing = sections.contract_requirements?.[t];
    reqs[t] = {
      use_general: existing?.use_general !== false,
      custom_template_id: existing?.custom_template_id ?? null,
      custom_text: existing?.custom_text ?? "",
    };
  }
  merged.contract_requirements = reqs;
  return merged;
}

/** @deprecated use mergeSectionsFromServer */
export const normalizeSections = mergeSectionsFromServer;

export default function StandardContractsSection({ sections, setSections, onMsg, readOnly = false }) {
  const [selected, setSelected] = useState(CONTRACT_TYPES[0]);
  const [clausePreview, setClausePreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [uploading, setUploading] = useState(false);

  const req = sections?.contract_requirements?.[selected] || DEFAULT_REQ;
  const useGeneral = req.use_general !== false;

  useEffect(() => {
    if (!useGeneral) {
      setClausePreview(null);
      setPreviewError("");
      return;
    }
    setPreviewLoading(true);
    setPreviewError("");
    api(`/api/policy/contract-types/${encodeURIComponent(selected)}/clauses`)
      .then(setClausePreview)
      .catch(() => {
        setClausePreview(null);
        setPreviewError("Could not load predefined clauses for this contract type.");
      })
      .finally(() => setPreviewLoading(false));
  }, [selected, useGeneral]);

  const setUseGeneral = (contractType, val) => {
    if (readOnly) return;
    setSections((prev) => patchContractReq(prev, contractType, { use_general: val }));
  };

  const setCustomText = (text) => {
    if (readOnly) return;
    setSections((prev) =>
      patchContractReq(prev, selected, { custom_text: text, use_general: false })
    );
  };

  const uploadCustom = async (file) => {
    if (!file || readOnly) return;
    setUploading(true);
    onMsg?.("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("name", `Custom ${selected}`);
      fd.append("contract_type", selected);
      const token = localStorage.getItem("cra_token");
      const res = await fetch("/api/templates", {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!res.ok) throw new Error(await res.text());
      const summary = await res.json();
      setSections((prev) =>
        patchContractReq(prev, selected, {
          use_general: false,
          custom_template_id: summary.id,
        })
      );
      onMsg?.(`Custom template uploaded (${summary.clause_count} clauses). Save draft to apply.`);
    } catch (e) {
      onMsg?.(e.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const customCount = CONTRACT_TYPES.filter(
    (t) => sections?.contract_requirements?.[t]?.use_general === false
  ).length;

  return (
    <div className="space-y-4">
      <div className="policy-callout border-primary/25 bg-primary/8 flex gap-3">
        <Info className="h-4 w-4 text-primary shrink-0 mt-0.5" />
        <div className="text-xs text-muted-foreground leading-relaxed">
          <p className="font-semibold text-foreground mb-1">All contract types use predefined standards</p>
          <p>
            Built-in clause templates are <strong className="text-foreground">already active</strong> for every type
            listed below. Click a type to preview its clauses. Use &quot;Customize&quot; only for your own company
            standard.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Badge variant="success" className="font-normal gap-1">
          <CheckCircle2 className="h-3 w-3" />
          {CONTRACT_TYPES.length - customCount} predefined
        </Badge>
        {customCount > 0 && (
          <Badge variant="warning" className="font-normal">
            {customCount} custom
          </Badge>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(260px,320px)_1fr] gap-4 min-h-[420px]">
        <div className="policy-contract-panel flex flex-col bg-card">
          <div className="px-3 py-2.5 border-b border-border bg-muted/50">
            <p className="text-xs font-semibold text-foreground">Contract types</p>
            <p className="text-[10px] text-muted-foreground">Click to preview</p>
          </div>
          <div className="flex-1 overflow-y-auto scroll-thin divide-y divide-border/60 bg-background/50">
            {CONTRACT_TYPES.map((type) => {
              const typeReq = sections?.contract_requirements?.[type] || DEFAULT_REQ;
              const isPredefined = typeReq.use_general !== false;
              const isSelected = selected === type;

              return (
                <button
                  key={type}
                  type="button"
                  className={cn(
                    "w-full text-left px-3 py-2.5 transition-colors",
                    isSelected
                      ? "bg-primary/10 border-l-[3px] border-l-primary"
                      : "hover:bg-muted/50 border-l-[3px] border-l-transparent"
                  )}
                  onClick={() => setSelected(type)}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className={cn("text-xs font-medium truncate", isSelected && "text-primary")}>
                      {type}
                    </p>
                    <Badge
                      variant={isPredefined ? "success" : "warning"}
                      className="text-[9px] font-normal shrink-0 px-1.5"
                    >
                      {isPredefined ? "Predefined" : "Custom"}
                    </Badge>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="policy-contract-panel flex flex-col min-h-[320px] bg-card">
          <div className="px-4 py-3 border-b border-border bg-muted/40 space-y-2">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="flex items-center gap-2 min-w-0">
                <FileText className="h-4 w-4 text-primary shrink-0" />
                <h3 className="text-sm font-semibold truncate">{selected}</h3>
              </div>
              <Badge variant={useGeneral ? "success" : "warning"} className="text-[10px] font-normal shrink-0">
                {useGeneral ? "Predefined" : "Custom"}
              </Badge>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {useGeneral ? (
                <>
                  <Badge variant="success" className="text-[10px] font-normal gap-1">
                    <CheckCircle2 className="h-3 w-3" />
                    Predefined template active
                  </Badge>
                  {!readOnly && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="h-7 text-[10px] ml-auto"
                      onClick={() => setUseGeneral(selected, false)}
                    >
                      Customize this type
                    </Button>
                  )}
                </>
              ) : (
                !readOnly && (
                  <Button
                    variant="default"
                    size="sm"
                    className="h-7 text-[10px]"
                    onClick={() => setUseGeneral(selected, true)}
                  >
                    Use predefined template
                  </Button>
                )
              )}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto scroll-thin p-4 bg-muted/10">
            {useGeneral ? (
              <>
                {previewLoading && (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground py-8 justify-center">
                    <Loader2 className="h-4 w-4 animate-spin" /> Loading clauses…
                  </div>
                )}
                {!previewLoading && clausePreview && (
                  <div>
                    <p className="text-xs text-muted-foreground mb-3">
                      {clausePreview.name} · {clausePreview.clauses?.length || 0} standard clauses
                    </p>
                    <ul className="space-y-2">
                      {(clausePreview.clauses || []).map((c) => (
                        <li key={c.index} className="policy-field p-2.5">
                          <span className="text-xs font-medium">
                            {c.heading || `Clause ${c.index + 1}`}
                          </span>
                          <p className="text-[11px] text-muted-foreground line-clamp-3 mt-0.5 leading-snug">
                            {c.text}
                          </p>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {!previewLoading && !clausePreview && previewError && (
                  <p className="text-xs text-amber-700 dark:text-amber-300 bg-amber-500/10 rounded-lg px-3 py-2">
                    {previewError}
                  </p>
                )}
              </>
            ) : (
              <div className="space-y-3">
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Your custom standard for <strong>{selected}</strong> will be used for missing-clause checks
                  instead of the built-in template.
                </p>
                <div className="space-y-1.5">
                  <Label className="text-xs">Paste standard clauses</Label>
                  <Textarea
                    rows={8}
                    value={req.custom_text || ""}
                    placeholder="Paste numbered sections, e.g. 1. CONFIDENTIALITY..."
                    onChange={(e) => setCustomText(e.target.value)}
                    readOnly={readOnly}
                    className={cn(
                      "text-xs font-mono min-h-[160px] bg-card border-border/80",
                      readOnly && "opacity-75 bg-muted/30 cursor-default"
                    )}
                  />
                </div>
                <div>
                  <Label className="text-xs mb-1.5 block">Or upload standard file</Label>
                  <input
                    type="file"
                    accept=".txt,.md,.pdf,.docx"
                    disabled={uploading || readOnly}
                    onChange={(e) => uploadCustom(e.target.files?.[0])}
                    className="text-xs w-full"
                  />
                  {uploading && (
                    <span className="text-xs text-muted-foreground flex items-center gap-1 mt-1">
                      <Loader2 className="h-3 w-3 animate-spin" /> Uploading…
                    </span>
                  )}
                </div>
                {req.custom_template_id && (
                  <p className="text-xs text-emerald-600 dark:text-emerald-400">
                    Registered template: {req.custom_template_id}
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
