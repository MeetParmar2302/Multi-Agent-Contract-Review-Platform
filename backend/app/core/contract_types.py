"""Canonical contract types for template matching and policy configuration."""

from __future__ import annotations

CONTRACT_TYPES: tuple[str, ...] = (
    "NDA",
    "MSA",
    "SaaS Agreement",
    "Employment Agreement",
    "Service Agreement",
    "Lease Agreement",
    "License Agreement",
    "Vendor Agreement",
    "Sponsorship Agreement",
)

BUILTIN_TEMPLATE_FILES: dict[str, str] = {
    "standard_nda.txt": "NDA",
    "standard_msa.txt": "MSA",
    "standard_saas_agreement.txt": "SaaS Agreement",
    "standard_employment_agreement.txt": "Employment Agreement",
    "standard_service_agreement.txt": "Service Agreement",
    "standard_lease_agreement.txt": "Lease Agreement",
    "standard_license_agreement.txt": "License Agreement",
    "standard_vendor_agreement.txt": "Vendor Agreement",
    "standard_sponsorship_agreement.txt": "Sponsorship Agreement",
}
