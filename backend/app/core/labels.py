"""The 41 CUAD clause labels and their routing to the domain agents.

`primary` is the agent that owns the clause; `also` agents receive it as a
secondary flag. This is a direct transcription of the routing table the
product owner supplied. A 42nd virtual label, ``UNCLASSIFIED``, is used by the
clause-extraction agent when a clause matches none of the CUAD categories.
"""
from __future__ import annotations

from dataclasses import dataclass, field

LEGAL = "legal"
COMPLIANCE = "compliance"
FINANCIAL = "financial"
METADATA = "metadata"

AGENTS = (LEGAL, COMPLIANCE, FINANCIAL)


@dataclass(frozen=True)
class LabelSpec:
    id: int
    name: str
    primary: str
    also: tuple[str, ...] = field(default_factory=tuple)
    note: str = ""  # the parenthetical qualifier from the routing table


# id, name, primary agent, also-flag agents, note
_RAW: list[tuple[int, str, str, tuple[str, ...], str]] = [
    (1, "Document Name", METADATA, (), ""),
    (2, "Parties", METADATA, (), ""),
    (3, "Agreement Date", METADATA, (), ""),
    (4, "Effective Date", METADATA, (), ""),
    (5, "Expiration Date", FINANCIAL, (COMPLIANCE,), "term lifecycle / deadline"),
    (6, "Renewal Term", FINANCIAL, (COMPLIANCE,), "auto-renew cost trap"),
    (7, "Notice to Terminate Renewal", FINANCIAL, (COMPLIANCE,), "miss-it-and-you-pay / deadline"),
    (8, "Governing Law", COMPLIANCE, (LEGAL,), ""),
    (9, "Most Favored Nation", FINANCIAL, (LEGAL,), "pricing exposure"),
    (10, "Non-Compete", COMPLIANCE, (LEGAL,), "antitrust/enforceability"),
    (11, "Exclusivity", COMPLIANCE, (LEGAL,), ""),
    (12, "No-Solicit of Customers", COMPLIANCE, (LEGAL,), ""),
    (13, "Competitive Restriction Exception", COMPLIANCE, (LEGAL,), ""),
    (14, "No-Solicit of Employees", COMPLIANCE, (LEGAL,), ""),
    (15, "Non-Disparagement", COMPLIANCE, (LEGAL,), ""),
    (16, "Termination for Convenience", LEGAL, (FINANCIAL,), "revenue loss"),
    (17, "ROFR/ROFO/ROFN", LEGAL, (FINANCIAL,), ""),
    (18, "Change of Control", LEGAL, (COMPLIANCE,), ""),
    (19, "Anti-Assignment", LEGAL, (COMPLIANCE,), ""),
    (20, "Revenue/Profit Sharing", FINANCIAL, (), ""),
    (21, "Price Restriction", FINANCIAL, (), ""),
    (22, "Minimum Commitment", FINANCIAL, (), ""),
    (23, "Volume Restriction", FINANCIAL, (), ""),
    (24, "IP Ownership Assignment", LEGAL, (), ""),
    (25, "Joint IP Ownership", LEGAL, (), ""),
    (26, "License Grant", LEGAL, (FINANCIAL,), ""),
    (27, "Non-Transferable License", LEGAL, (), ""),
    (28, "Affiliate IP License - Licensor", LEGAL, (), ""),
    (29, "Affiliate IP License - Licensee", LEGAL, (), ""),
    (30, "Unlimited/All-You-Can-Eat License", FINANCIAL, (LEGAL,), "value/cost"),
    (31, "Irrevocable or Perpetual License", LEGAL, (FINANCIAL,), ""),
    (32, "Source Code Escrow", LEGAL, (COMPLIANCE,), "operational"),
    (33, "Post-Termination Services", LEGAL, (FINANCIAL,), ""),
    (34, "Audit Rights", COMPLIANCE, (LEGAL,), ""),
    (35, "Uncapped Liability", LEGAL, (FINANCIAL,), "primary + financial"),
    (36, "Cap on Liability", FINANCIAL, (LEGAL,), "primary + legal"),
    (37, "Liquidated Damages", FINANCIAL, (LEGAL,), ""),
    (38, "Warranty Duration", FINANCIAL, (LEGAL,), ""),
    (39, "Insurance", FINANCIAL, (COMPLIANCE,), ""),
    (40, "Covenant Not to Sue", LEGAL, (), ""),
    (41, "Third Party Beneficiary", LEGAL, (), ""),
]

LABELS: list[LabelSpec] = [
    LabelSpec(id=i, name=n, primary=p, also=a, note=note) for (i, n, p, a, note) in _RAW
]

UNCLASSIFIED = "Unclassified"

_BY_NAME: dict[str, LabelSpec] = {spec.name.lower(): spec for spec in LABELS}
LABEL_NAMES: list[str] = [spec.name for spec in LABELS]


def get_label(name: str) -> LabelSpec | None:
    return _BY_NAME.get((name or "").strip().lower())


def agents_for_label(name: str) -> list[str]:
    """Return the domain agents (legal/compliance/financial) a label routes to.

    Metadata labels route to no analysis agent. Unknown / unclassified labels
    fan out to all three so nothing is silently dropped.
    """
    spec = get_label(name)
    if spec is None:
        return list(AGENTS)
    if spec.primary == METADATA:
        return []
    out = [spec.primary]
    for a in spec.also:
        if a not in out and a in AGENTS:
            out.append(a)
    return out
