"""Playbook hints: map standard template clause headings to CUAD labels.

Used in the gray similarity band to confirm presence when the classifier already
assigned a matching CUAD label to an upload clause (no keyword matching).
"""

from __future__ import annotations

# Normalised heading substring -> CUAD label names (from core.labels).
HEADING_CUAD_LABELS: dict[str, tuple[str, ...]] = {
    "governing law": ("Governing Law",),
    "limitation of liability": ("Cap on Liability", "Uncapped Liability"),
    "liability": ("Cap on Liability", "Uncapped Liability"),
    "termination": ("Termination for Convenience", "Expiration Date", "Notice to Terminate Renewal"),
    "term and termination": ("Termination for Convenience", "Expiration Date"),
    "renewal": ("Renewal Term", "Notice to Terminate Renewal"),
    "payment": ("Minimum Commitment", "Price Restriction"),
    "fees": ("Minimum Commitment", "Price Restriction"),
    "warranty": ("Warranty Duration",),
    "indemnif": ("Uncapped Liability",),
    "intellectual property": ("IP Ownership Assignment", "License Grant", "Joint IP Ownership"),
    "license": ("License Grant", "Non-Transferable License"),
    "assignment": ("Anti-Assignment",),
    "audit": ("Audit Rights",),
    "insurance": ("Insurance",),
    "non-compete": ("Non-Compete",),
    "exclusivity": ("Exclusivity",),
    "data protection": ("Audit Rights",),  # weak proxy; gray-band LLM handles most cases
    "confidential": ("Non-Disparagement",),  # no pure Confidentiality in CUAD-41
    "service level": ("Post-Termination Services",),  # no SLA in CUAD-41; LLM preferred
}


def expected_cuad_labels(template_heading: str | None) -> tuple[str, ...]:
    """Return CUAD labels that may satisfy this template clause heading."""
    if not template_heading:
        return ()
    h = template_heading.strip().lower()
    for key, labels in HEADING_CUAD_LABELS.items():
        if key in h:
            return labels
    return ()
