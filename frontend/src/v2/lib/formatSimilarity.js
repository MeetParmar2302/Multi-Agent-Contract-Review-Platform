/** Match JavaScript Math.round for positive similarity scores (0–1). */
export function formatSimilarityPct(similarity) {
  if (similarity == null || Number.isNaN(Number(similarity))) return null;
  return Math.round(Number(similarity) * 100);
}

export function formatTypeSuggestionLabel(contractType, similarity) {
  const pct = formatSimilarityPct(similarity);
  if (!contractType) return null;
  return pct != null ? `${contractType} (${pct}%)` : contractType;
}
