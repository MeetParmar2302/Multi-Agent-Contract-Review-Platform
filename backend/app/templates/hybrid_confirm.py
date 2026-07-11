"""Keyword helpers for hybrid missing-clause confirmation."""

from __future__ import annotations

import re

# Minimal keyword map for common template clause headings.
CLAUSE_KEYWORDS: dict[str, list[str]] = {
    "Confidentiality": ["confidential", "non-disclosure", "nda", "proprietary"],
    "Term": ["term", "duration", "effective date", "expir"],
    "Return of Materials": ["return", "destroy", "certif"],
    "Governing Law": ["governing law", "jurisdiction", "venue"],
    "Remedies": ["remed", "injunct", "equitable"],
    "Limitation of Liability": ["limitation of liability", "liability cap", "cap on liability"],
    "Indemnification": ["indemnif", "hold harmless", "defend"],
    "Termination": ["terminat", "cancel"],
    "Payment Terms": ["payment", "invoice", "net ", "fees"],
    "Data Protection": ["data protection", "privacy", "personal data", "gdpr"],
    "Warranty": ["warrant", "guarantee"],
    "Intellectual Property": ["intellectual property", " ip ", "ownership", "license grant"],
    "Dispute Resolution": ["dispute", "arbitration", "mediation"],
    "Service Level Agreement": ["service level", " sla ", "uptime"],
    "Scope of Services": ["scope of service", "services to be", "deliverable"],
    "Rent": ["rent", "rental"],
    "Maintenance": ["mainten", "repair"],
    "Grant of License": ["grant of license", "licensor grants"],
    "Restrictions": ["restrict", "prohibited"],
    "Fees": ["fee", "royalt", "payment"],
    "Delivery": ["deliver", "shipment", "lead time"],
    "Compensation": ["compensation", "salary", "wage"],
}


def _keyword_re(keyword: str) -> re.Pattern[str]:
    return re.compile(r"\b" + re.escape(keyword), re.IGNORECASE)


def text_contains(text: str, keyword: str) -> bool:
    return _keyword_re(keyword).search(text) is not None


def heading_keywords(heading: str | None) -> list[str]:
    if not heading:
        return []
    h = heading.strip()
    for name, kws in CLAUSE_KEYWORDS.items():
        if name.lower() in h.lower():
            return kws
    return [h.lower()]


def structural_match(template_heading: str | None, template_text: str, upload_clauses: list) -> bool:
    """Return True if any upload clause structurally satisfies the template clause."""
    kws = heading_keywords(template_heading)
    if not kws and template_heading:
        kws = [template_heading.lower()[:20]]
    for clause in upload_clauses:
        hay = " ".join(
            filter(None, [clause.heading or "", clause.label or "", clause.text[:400]])
        ).lower()
        if any(text_contains(hay, kw) for kw in kws):
            return True
        label = (clause.label or "").lower()
        th = (template_heading or "").lower()
        if th and len(th) > 4 and th in label:
            return True
    full = " ".join(c.text[:200] for c in upload_clauses).lower()
    return any(text_contains(full, kw) for kw in kws[:3]) if kws else False
