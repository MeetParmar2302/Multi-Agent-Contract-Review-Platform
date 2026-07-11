import { useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "../ui/button";
import { Label } from "../ui/label";
import { Textarea } from "../ui/textarea";
import { Badge } from "../ui/badge";
import { CONTRACT_TYPES } from "./StandardContractsSection";
import { ensureFieldShape, getFilledOverrideEntries } from "../../lib/policyFields";

export default function ContractTypeOverrides({
  field,
  fieldKey,
  readOnly = false,
  onChange,
  onRemove,
  onAdd,
}) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const [pickType, setPickType] = useState("");

  const shaped = ensureFieldShape(field);
  const overrides = shaped.by_contract_type || {};
  const usedTypes = new Set(Object.keys(overrides));
  const availableTypes = CONTRACT_TYPES.filter((t) => !usedTypes.has(t));

  const confirmAdd = () => {
    if (!pickType) return;
    onAdd(fieldKey, pickType);
    setPickType("");
    setPickerOpen(false);
  };

  const entries = readOnly ? getFilledOverrideEntries(shaped) : Object.entries(overrides);
  if (entries.length === 0 && readOnly) return null;

  return (
    <div className="mt-2 space-y-2.5">
      {entries.map(([ctype, ov]) => (
        <div
          key={ctype}
          className="rounded-lg border border-primary/25 bg-primary/5 p-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <Badge variant="outline" className="text-[10px] font-medium">
              {ctype}
            </Badge>
            {!readOnly && (
              <button
                type="button"
                onClick={() => onRemove(fieldKey, ctype)}
                className="text-[10px] text-muted-foreground hover:text-destructive transition-colors"
                aria-label={`Remove ${ctype} override`}
              >
                Remove
              </button>
            )}
          </div>
          <div className="space-y-1.5">
            <Label className="text-[10px] text-muted-foreground">Policy position for {ctype}</Label>
            {readOnly ? (
              <p className="text-xs leading-snug text-foreground/90 whitespace-pre-wrap">{ov.description}</p>
            ) : (
              <Textarea
                rows={2}
                value={ov?.description || ""}
                placeholder={`Your acceptable position when reviewing a ${ctype}`}
                onChange={(e) => onChange(fieldKey, ctype, { description: e.target.value })}
                className="text-xs min-h-[52px] bg-card border-border/80 resize-y"
              />
            )}
          </div>
        </div>
      ))}

      {!readOnly && availableTypes.length > 0 && !pickerOpen && (
        <button
          type="button"
          onClick={() => {
            setPickType(availableTypes[0]);
            setPickerOpen(true);
          }}
          className="inline-flex items-center gap-1.5 text-[11px] font-medium text-primary hover:text-primary/80 transition-colors"
          title="Add a contract-type-specific policy position"
        >
          <span className="flex h-5 w-5 items-center justify-center rounded-full border border-primary/40 bg-background text-sm leading-none">
            <Plus className="h-3 w-3" />
          </span>
          Add position for a specific contract type
        </button>
      )}

      {!readOnly && pickerOpen && availableTypes.length > 0 && (
        <div className="flex flex-wrap items-end gap-2 rounded-lg border border-dashed border-primary/30 bg-muted/20 p-3">
          <div className="min-w-[10rem] flex-1">
            <Label className="text-[10px] text-muted-foreground mb-1 block">Contract type</Label>
            <select
              value={pickType}
              onChange={(e) => setPickType(e.target.value)}
              className="w-full h-8 rounded-md border border-border bg-card px-2.5 text-xs"
            >
              {availableTypes.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <Button type="button" size="sm" className="h-8 text-xs" onClick={confirmAdd}>
            Add
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="h-8 text-xs"
            onClick={() => {
              setPickerOpen(false);
              setPickType("");
            }}
          >
            Cancel
          </Button>
        </div>
      )}
    </div>
  );
}
