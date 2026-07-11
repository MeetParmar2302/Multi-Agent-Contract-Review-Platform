import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { AUTOFILL } from "../../lib/policyAutofill";
import { formatDateTime } from "../lib/formatDate";
import { getSectionFields } from "../lib/eventSummary";
import StandardContractsSection, { mergeSectionsFromServer } from "../components/policy/StandardContractsSection";
import ContractTypeOverrides from "../components/policy/ContractTypeOverrides";
import { ensureFieldShape, isFieldFilled, countOverrides } from "../lib/policyFields";
import { Button } from "../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Textarea } from "../components/ui/textarea";
import { Label } from "../components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";
import { Badge } from "../components/ui/badge";
import { Loader2, Wand2, Save, Eraser, Shield, FileStack, Clock, Trash2 } from "lucide-react";
import { cn } from "../lib/cn";

const POLICY_SECTIONS = [
  { key: "legal", title: "Legal", desc: "Liability, IP, termination, governing law", accent: "legal" },
  { key: "compliance", title: "Compliance", desc: "Data protection, audit, anti-corruption", accent: "compliance" },
  { key: "financial", title: "Financial", desc: "Pricing, caps, renewals, payment terms", accent: "financial" },
];

function applyResponse(t) {
  return {
    sections: mergeSectionsFromServer(t.sections),
    status: t.status,
    updatedAt: t.updated_at,
    view: t.view,
    hasPendingDraft: t.has_pending_draft,
    submittedAt: t.submitted?.updated_at ?? null,
    draftAt: t.draft?.updated_at ?? null,
  };
}

export default function PolicyPortal() {
  const { refreshTemplateStatus, user } = useAuth();
  const defaultView = user?.template_status === "submitted" ? "submitted" : "draft";
  const [sections, setSections] = useState(null);
  const [status, setStatus] = useState("draft");
  const [activeView, setActiveView] = useState(defaultView);
  const [hasPendingDraft, setHasPendingDraft] = useState(false);
  const [updatedAt, setUpdatedAt] = useState(null);
  const [submittedAt, setSubmittedAt] = useState(null);
  const [draftAt, setDraftAt] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [pageTab, setPageTab] = useState("policies");
  const [policyTab, setPolicyTab] = useState("legal");

  const loadView = async (view, keepDirty = false) => {
    const t = await api(`/api/policy/template?view=${view}`);
    const parsed = applyResponse(t);
    if (!keepDirty) {
      setSections(parsed.sections);
      setDirty(false);
    }
    setStatus(parsed.status);
    setActiveView(parsed.view);
    setHasPendingDraft(parsed.hasPendingDraft);
    setUpdatedAt(parsed.updatedAt);
    setSubmittedAt(parsed.submittedAt);
    setDraftAt(parsed.draftAt);
    return parsed;
  };

  useEffect(() => {
    const initialView = user?.template_status === "submitted" ? "submitted" : "draft";
    loadView(initialView).catch((e) => {
      if (initialView === "submitted") {
        loadView("draft").catch((e2) => setError(e2.message));
      } else {
        setError(e.message);
      }
    });
  }, [user?.template_status]);

  const markDirty = () => setDirty(true);
  const hasSubmitted = status === "submitted";
  const readOnly = hasSubmitted && activeView === "submitted";

  const setValue = (section, field, value) => {
    if (readOnly) return;
    markDirty();
    setSections((prev) => {
      const sec = prev[section] || {};
      const existing = sec[field];
      if (!existing || typeof existing !== "object") return prev;
      return {
        ...prev,
        [section]: { ...sec, [field]: { ...ensureFieldShape(existing), value } },
      };
    });
  };

  const setOverride = (section, fieldKey, contractType, patch) => {
    if (readOnly) return;
    markDirty();
    setSections((prev) => {
      const field = ensureFieldShape(prev[section]?.[fieldKey]);
      if (!field) return prev;
      const bct = { ...(field.by_contract_type || {}) };
      bct[contractType] = { description: "", ...(bct[contractType] || {}), ...patch };
      return {
        ...prev,
        [section]: {
          ...prev[section],
          [fieldKey]: { ...field, by_contract_type: bct },
        },
      };
    });
  };

  const addOverride = (section, fieldKey, contractType) => {
    setOverride(section, fieldKey, contractType, { description: "" });
  };

  const removeOverride = (section, fieldKey, contractType) => {
    if (readOnly) return;
    markDirty();
    setSections((prev) => {
      const field = ensureFieldShape(prev[section]?.[fieldKey]);
      if (!field) return prev;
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

  const autofillSection = (section) => {
    if (readOnly) return;
    markDirty();
    const map = AUTOFILL[section] || {};
    setSections((prev) => {
      const sec = prev[section] || {};
      const filled = Object.fromEntries(
        Object.entries(sec).map(([k, f]) => {
          if (!f || typeof f !== "object") return [k, f];
          if ((f.value || "").trim()) return [k, f];
          return [k, { ...f, value: map[k] ?? "" }];
        })
      );
      return { ...prev, [section]: filled };
    });
  };

  const clearSection = (section) => {
    if (readOnly) return;
    markDirty();
    setSections((prev) => {
      const sec = prev[section] || {};
      const cleared = Object.fromEntries(
        Object.entries(sec).map(([k, f]) => {
          if (!f || typeof f !== "object") return [k, f];
          return [k, { ...ensureFieldShape(f), value: "", by_contract_type: {} }];
        })
      );
      return { ...prev, [section]: cleared };
    });
  };

  const switchView = async (next) => {
    if (next === activeView) return;
    if (dirty) {
      const ok = window.confirm("You have unsaved changes. Switch anyway? Changes will be lost.");
      if (!ok) return;
    }
    setError("");
    setMsg("");
    try {
      const parsed = await loadView(next);
      setSections(parsed.sections);
      setDirty(false);
    } catch (e) {
      setError(e.message);
    }
  };

  const save = async (submit) => {
    setSaving(true);
    setError("");
    setMsg("");
    try {
      const viewParam = hasSubmitted ? "draft" : "draft";
      const t = await api(`/api/policy/template?view=${viewParam}`, {
        method: "PUT",
        body: { sections, submit: !!submit },
      });
      const parsed = applyResponse(t);
      setSections(parsed.sections);
      setStatus(parsed.status);
      setActiveView(parsed.view);
      setHasPendingDraft(parsed.hasPendingDraft);
      setUpdatedAt(parsed.updatedAt);
      setSubmittedAt(parsed.submittedAt);
      setDraftAt(parsed.draftAt);
      setDirty(false);
      refreshTemplateStatus(parsed.status);
      if (submit) {
        setActiveView("submitted");
        setMsg("Policy submitted. Agents will use this configuration for reviews.");
      } else {
        setActiveView("draft");
        setMsg("Draft saved. Switch to Submitted to compare with the active policy.");
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const discardDraft = async () => {
    if (!hasPendingDraft) return;
    const ok = window.confirm("Discard the pending draft? The submitted policy will stay active.");
    if (!ok) return;
    setSaving(true);
    setError("");
    setMsg("");
    try {
      const t = await api("/api/policy/template/draft", { method: "DELETE" });
      const parsed = applyResponse(t);
      setSections(parsed.sections);
      setStatus(parsed.status);
      setActiveView("submitted");
      setHasPendingDraft(false);
      setUpdatedAt(parsed.updatedAt);
      setSubmittedAt(parsed.submittedAt);
      setDraftAt(null);
      setDirty(false);
      setMsg("Draft discarded. Showing active submitted policy.");
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (!sections) {
    return (
      <div className="flex items-center justify-center py-24 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" /> Loading policy…
      </div>
    );
  }

  const fields = getSectionFields(sections[policyTab]);
  const filledCount = fields.filter(([, f]) => isFieldFilled(f)).length;

  return (
    <div className="policy-page w-full px-5 lg:px-8 py-6 pb-28 space-y-5">
      <div className="policy-hero flex flex-wrap items-start justify-between gap-4">
        <div className="flex gap-4 min-w-0">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-primary/12 text-primary ring-1 ring-primary/20">
            <Shield className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h1 className="text-lg font-semibold tracking-tight text-foreground">Policy Portal</h1>
            <p className="text-xs text-muted-foreground mt-0.5 max-w-2xl leading-relaxed">
              One submitted policy per company. Save a single draft while editing, then submit to apply.
            </p>
            {(submittedAt || draftAt || updatedAt) && (
              <div className="text-[11px] text-muted-foreground mt-2 flex flex-col gap-1">
                {hasSubmitted && submittedAt && (
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 px-2 py-0.5 w-fit">
                    <Clock className="h-3 w-3 shrink-0" />
                    Submitted {formatDateTime(submittedAt)}
                  </span>
                )}
                {hasSubmitted && activeView === "draft" && draftAt && (
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-amber-500/10 text-amber-800 dark:text-amber-300 px-2 py-0.5 w-fit">
                    <Clock className="h-3 w-3 shrink-0" />
                    Draft updated {formatDateTime(draftAt)}
                  </span>
                )}
                {!hasSubmitted && updatedAt && (
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-muted px-2 py-0.5 w-fit">
                    <Clock className="h-3 w-3 shrink-0" />
                    Last updated {formatDateTime(updatedAt)}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
        <div className="flex flex-col items-end gap-2 shrink-0">
          {hasSubmitted ? (
            <div className="flex rounded-lg border border-border bg-muted/50 p-1 shadow-inner">
              <button
                type="button"
                onClick={() => switchView("submitted")}
                className={cn(
                  "px-2.5 py-1 text-[10px] font-medium rounded-md transition-colors",
                  activeView === "submitted"
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                Submitted
              </button>
              <button
                type="button"
                onClick={() => switchView("draft")}
                className={cn(
                  "px-2.5 py-1 text-[10px] font-medium rounded-md transition-colors",
                  activeView === "draft"
                    ? "bg-amber-500 text-white shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                Draft{hasPendingDraft ? " •" : ""}
              </button>
            </div>
          ) : (
            <Badge variant="warning">Draft</Badge>
          )}
          {dirty && (
            <span className="text-[10px] text-amber-600 dark:text-amber-400">Unsaved changes</span>
          )}
        </div>
      </div>

      {hasSubmitted && activeView === "submitted" && (
        <div className="policy-callout border-emerald-500/30 bg-emerald-500/10 text-muted-foreground">
          Viewing the <strong className="text-foreground">active submitted</strong> policy used for contract reviews.
          Switch to <strong className="text-foreground">Draft</strong> to edit — only one draft is kept at a time.
        </div>
      )}

      {hasSubmitted && activeView === "draft" && (
        <div className="policy-callout border-amber-500/30 bg-amber-500/10 text-muted-foreground">
          Editing your <strong className="text-foreground">draft</strong>. Save draft to keep changes without affecting
          the submitted policy until you re-submit.
        </div>
      )}

      {error && (
        <div className="policy-callout border-destructive/30 bg-destructive/10 text-destructive">
          {error}
        </div>
      )}

      <div className="policy-main-panel">
      <Tabs value={pageTab} onValueChange={setPageTab}>
        <div className="policy-tabs-bar">
          <TabsList className="policy-page-tabs h-9 w-full grid grid-cols-2 bg-background border border-border shadow-sm">
            <TabsTrigger value="policies" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <Shield className="h-3.5 w-3.5" />
              Company policies
            </TabsTrigger>
            <TabsTrigger value="templates" className="text-xs gap-1.5 data-[state=active]:bg-primary data-[state=active]:text-primary-foreground">
              <FileStack className="h-3.5 w-3.5" />
              Contract templates
            </TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="policies" className="policy-tab-content mt-0 space-y-4">
          <Tabs value={policyTab} onValueChange={setPolicyTab}>
            <TabsList className="grid w-full max-w-lg grid-cols-3 h-9 bg-muted/60 border border-border p-1">
              {POLICY_SECTIONS.map((s) => (
                <TabsTrigger key={s.key} value={s.key} className="text-xs data-[state=active]:bg-card data-[state=active]:shadow-sm">
                  {s.title}
                </TabsTrigger>
              ))}
            </TabsList>

            {POLICY_SECTIONS.map((s) => {
              const sectionFields = getSectionFields(sections[s.key]);
              const sectionFilled = sectionFields.filter(([, f]) => isFieldFilled(f)).length;
              return (
                <TabsContent key={s.key} value={s.key} className="mt-4">
                  <Card className={cn("policy-section-card policy-section-card--" + s.accent, "border shadow-sm")}>
                    <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-3 bg-muted/30 border-b border-border/60">
                      <div>
                        <CardTitle className="text-sm font-semibold">{s.title}</CardTitle>
                        <CardDescription className="text-xs mt-0.5">{s.desc}</CardDescription>
                        <p className="text-[10px] text-muted-foreground mt-1.5 tabular-nums">
                          {sectionFilled} of {sectionFields.length} fields filled
                        </p>
                      </div>
                      {!readOnly && (
                        <div className="flex gap-1.5 shrink-0">
                          <Button
                            variant="outline"
                            size="sm"
                            className="h-8 text-xs bg-background"
                            onClick={() => clearSection(s.key)}
                            disabled={sectionFilled === 0}
                          >
                            <Eraser className="h-3.5 w-3.5" /> Clear
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            className="h-8 text-xs"
                            onClick={() => autofillSection(s.key)}
                          >
                            <Wand2 className="h-3.5 w-3.5" /> Auto-fill empty
                          </Button>
                        </div>
                      )}
                    </CardHeader>
                    <CardContent className="space-y-3 max-h-[440px] overflow-y-auto scroll-thin p-4 bg-muted/15">
                      {sectionFields.map(([key, field]) => {
                        const shaped = ensureFieldShape(field);
                        const overrideCount = countOverrides(shaped);
                        return (
                        <div key={key} className="policy-field space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <Label className="text-xs font-semibold text-foreground/90">
                              {shaped.label || key.replace(/_/g, " ")}
                            </Label>
                            {overrideCount > 0 && !readOnly && (
                              <Badge variant="secondary" className="text-[9px] font-normal shrink-0">
                                {overrideCount} contract type{overrideCount > 1 ? "s" : ""}
                              </Badge>
                            )}
                          </div>
                          {shaped.guidance && (
                            <p className="text-[10px] text-muted-foreground leading-snug">{shaped.guidance}</p>
                          )}
                          <p className="text-[10px] font-medium text-muted-foreground">
                            General position (all contract types)
                          </p>
                          <Textarea
                            rows={2}
                            value={shaped.value || ""}
                            onChange={(e) => setValue(s.key, key, e.target.value)}
                            placeholder={shaped.placeholder || "Enter your policy position…"}
                            readOnly={readOnly}
                            className={cn(
                              "text-xs min-h-[60px] bg-card border-border/80 resize-y",
                              readOnly && "opacity-75 bg-muted/30 cursor-default"
                            )}
                          />
                          {(!readOnly || overrideCount > 0) && (
                            <ContractTypeOverrides
                              field={shaped}
                              fieldKey={key}
                              readOnly={readOnly}
                              onChange={(fieldKey, contractType, patch) =>
                                setOverride(s.key, fieldKey, contractType, patch)
                              }
                              onRemove={(fieldKey, contractType) =>
                                removeOverride(s.key, fieldKey, contractType)
                              }
                              onAdd={(fieldKey, contractType) =>
                                addOverride(s.key, fieldKey, contractType)
                              }
                            />
                          )}
                        </div>
                        );
                      })}
                    </CardContent>
                  </Card>
                </TabsContent>
              );
            })}
          </Tabs>
        </TabsContent>

        <TabsContent value="templates" className="policy-tab-content mt-0">
          <StandardContractsSection
            sections={sections}
            readOnly={readOnly}
            setSections={(updater) => {
              if (readOnly) return;
              markDirty();
              setSections(updater);
            }}
            onMsg={setMsg}
          />
        </TabsContent>
      </Tabs>
      </div>

      <div className="policy-footer fixed bottom-0 left-0 right-0 z-20 px-5 lg:px-8 py-3.5">
        <div className="flex flex-wrap items-center gap-3 max-w-full mx-auto">
          {!readOnly && (
            <Button variant="outline" onClick={() => save(false)} disabled={saving} size="sm" className="h-8 text-xs">
              <Save className="h-3.5 w-3.5" /> Save draft
            </Button>
          )}
          {!readOnly && (
            <Button onClick={() => save(true)} disabled={saving} size="sm" className="h-8 text-xs">
              {saving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : hasSubmitted ? (
                "Submit draft"
              ) : (
                "Submit policy"
              )}
            </Button>
          )}
          {hasPendingDraft && activeView === "draft" && (
            <Button
              variant="ghost"
              onClick={discardDraft}
              disabled={saving}
              size="sm"
              className="h-8 text-xs text-destructive hover:text-destructive"
            >
              <Trash2 className="h-3.5 w-3.5" /> Discard draft
            </Button>
          )}
          {msg && <span className="text-xs text-muted-foreground">{msg}</span>}
          {pageTab === "policies" && !readOnly && (
            <span className="text-xs text-muted-foreground ml-auto hidden sm:inline">
              {policyTab}: {filledCount}/{fields.length} fields filled
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
