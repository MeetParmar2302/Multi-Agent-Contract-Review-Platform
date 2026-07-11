import { useState } from "react";
import { Button } from "../ui/button";
import { Label } from "../ui/label";
import { Loader2 } from "lucide-react";
import { formatSimilarityPct } from "../../lib/formatSimilarity";

export default function TypeConfirmCard({ contract, contractTypes, onConfirm }) {
  const defaultType =
    contract?.suggested_contract_type || contract?.user_selected_contract_type || "";
  const [selected, setSelected] = useState(defaultType);
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState("");

  const handleConfirm = async () => {
    if (!selected) {
      setErr("Please select a contract type.");
      return;
    }
    setSubmitting(true);
    setErr("");
    try {
      await onConfirm(selected);
    } catch (e) {
      setErr(e.message);
    } finally {
      setSubmitting(false);
    }
  };

  const pct = formatSimilarityPct(contract?.template_similarity);

  return (
    <div className="rounded-lg border border-primary/30 bg-primary/5 p-4 space-y-3">
      <div>
        <h3 className="font-semibold text-sm">Confirm contract type</h3>
        <p className="text-xs text-muted-foreground mt-1">
          Missing-clause checks use the checklist for the type you choose.
        </p>
        {contract?.suggested_contract_type && (
          <p className="text-xs mt-2">
            Suggested: <strong>{contract.suggested_contract_type}</strong>
            {pct != null && ` (${pct}%)`}
          </p>
        )}
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <div className="flex-1 min-w-[160px] space-y-1">
          <Label className="text-xs">Contract type</Label>
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
            className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          >
            <option value="">Select type…</option>
            {contractTypes.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <Button onClick={handleConfirm} disabled={submitting} size="sm">
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : "Continue"}
        </Button>
      </div>
      {err && <p className="text-xs text-destructive">{err}</p>}
    </div>
  );
}
