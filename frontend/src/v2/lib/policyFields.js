export function ensureFieldShape(field) {
  if (!field || typeof field !== "object") return field;
  return {
    ...field,
    by_contract_type:
      field.by_contract_type && typeof field.by_contract_type === "object"
        ? field.by_contract_type
        : {},
  };
}

export function getFilledOverrideEntries(field) {
  const bct = ensureFieldShape(field).by_contract_type || {};
  return Object.entries(bct).filter(([, ov]) => (ov?.description || "").trim());
}

export function countOverrides(field) {
  return getFilledOverrideEntries(field).length;
}

export function isFieldFilled(field) {
  const f = ensureFieldShape(field);
  if ((f.value || "").trim()) return true;
  return Object.values(f.by_contract_type || {}).some((ov) => (ov?.description || "").trim());
}
