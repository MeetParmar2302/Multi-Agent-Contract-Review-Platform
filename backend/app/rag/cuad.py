"""CUAD seed corpus.

A compact, representative clause example for each of the 41 CUAD labels so the
vector store is useful out-of-the-box with no multi-GB download. The full CUAD
dataset can be ingested on top of this via `load_full_cuad()` if the optional
`datasets` package and the dataset are available.
"""
from __future__ import annotations

from ..core.labels import LABEL_NAMES

# label -> list of example clause snippets
SEED_CLAUSES: dict[str, list[str]] = {
    "Document Name": ["Master Services Agreement", "This Software License Agreement"],
    "Parties": [
        "This Agreement is entered into by and between Acme Corp. and Beta LLC.",
    ],
    "Agreement Date": ["This Agreement is dated as of January 1, 2024."],
    "Effective Date": ["This Agreement shall become effective on the Effective Date."],
    "Expiration Date": [
        "This Agreement shall expire on December 31, 2026 unless earlier terminated.",
    ],
    "Renewal Term": [
        "This Agreement will automatically renew for successive one-year terms unless "
        "either party gives notice of non-renewal.",
    ],
    "Notice to Terminate Renewal": [
        "Either party may prevent renewal by providing written notice at least 90 days "
        "prior to the end of the then-current term.",
    ],
    "Governing Law": [
        "This Agreement shall be governed by and construed in accordance with the laws "
        "of the State of New York.",
    ],
    "Most Favored Nation": [
        "Vendor shall offer Customer pricing no less favorable than that offered to any "
        "other customer for comparable products.",
    ],
    "Non-Compete": [
        "During the term, the Receiving Party shall not engage in any business that "
        "competes with the Disclosing Party within the Territory.",
    ],
    "Exclusivity": [
        "Customer agrees to purchase the Products exclusively from Supplier during the "
        "term of this Agreement.",
    ],
    "No-Solicit of Customers": [
        "Each party agrees not to solicit the customers of the other party for a period "
        "of two years following termination.",
    ],
    "Competitive Restriction Exception": [
        "Notwithstanding the foregoing restrictions, a party may acquire up to 2% of a "
        "publicly traded competitor without breaching this Section.",
    ],
    "No-Solicit of Employees": [
        "Neither party shall solicit for employment any employee of the other party "
        "during the term and for one year thereafter.",
    ],
    "Non-Disparagement": [
        "Neither party shall make any public statement that disparages the other party "
        "or its products and services.",
    ],
    "Termination for Convenience": [
        "Customer may terminate this Agreement for convenience upon 30 days' prior "
        "written notice to Vendor.",
    ],
    "ROFR/ROFO/ROFN": [
        "Before selling the assets to a third party, the Seller shall first offer them "
        "to the Buyer on the same terms (right of first refusal).",
    ],
    "Change of Control": [
        "In the event of a change of control of either party, the other party may "
        "terminate this Agreement upon written notice.",
    ],
    "Anti-Assignment": [
        "Neither party may assign this Agreement without the prior written consent of "
        "the other party.",
    ],
    "Revenue/Profit Sharing": [
        "The parties shall share net revenue derived from the Product on a 60/40 basis.",
    ],
    "Price Restriction": [
        "Vendor shall not increase the fees by more than 3% in any twelve-month period.",
    ],
    "Minimum Commitment": [
        "Customer commits to purchase a minimum of 10,000 units per calendar year.",
    ],
    "Volume Restriction": [
        "Customer shall not order more than 5,000 units in any single month without "
        "Vendor's consent.",
    ],
    "IP Ownership Assignment": [
        "Contractor hereby assigns to Company all right, title, and interest in the "
        "Work Product and related intellectual property.",
    ],
    "Joint IP Ownership": [
        "Any jointly developed inventions shall be owned jointly by both parties.",
    ],
    "License Grant": [
        "Licensor grants Licensee a non-exclusive, worldwide license to use the "
        "Software during the term.",
    ],
    "Non-Transferable License": [
        "The license granted hereunder is personal to Licensee and may not be "
        "transferred or sublicensed.",
    ],
    "Affiliate IP License - Licensor": [
        "Licensor's Affiliates are deemed to grant the licenses set forth herein to "
        "Licensee on the same terms.",
    ],
    "Affiliate IP License - Licensee": [
        "Licensee may extend the licenses granted hereunder to its Affiliates for their "
        "internal use.",
    ],
    "Unlimited/All-You-Can-Eat License": [
        "Licensee may make unlimited use and an unlimited number of copies of the "
        "Software across the enterprise for a fixed annual fee.",
    ],
    "Irrevocable or Perpetual License": [
        "Licensor grants a perpetual, irrevocable license to use the deliverables.",
    ],
    "Source Code Escrow": [
        "Vendor shall deposit the source code with an escrow agent, to be released to "
        "Customer upon a release event.",
    ],
    "Post-Termination Services": [
        "Upon termination, Vendor shall provide transition assistance for up to 90 days "
        "at the then-current rates.",
    ],
    "Audit Rights": [
        "Customer may, upon reasonable notice, audit Vendor's records to verify "
        "compliance with this Agreement once per year.",
    ],
    "Uncapped Liability": [
        "Nothing in this Agreement shall limit either party's liability for breach of "
        "confidentiality, which shall be unlimited.",
    ],
    "Cap on Liability": [
        "Each party's aggregate liability under this Agreement shall not exceed the "
        "fees paid in the preceding twelve months.",
    ],
    "Liquidated Damages": [
        "In the event of late delivery, Vendor shall pay liquidated damages of $1,000 "
        "per day of delay.",
    ],
    "Warranty Duration": [
        "Vendor warrants the Services for a period of ninety (90) days from acceptance.",
    ],
    "Insurance": [
        "Vendor shall maintain commercial general liability insurance of at least "
        "$2,000,000 per occurrence during the term.",
    ],
    "Covenant Not to Sue": [
        "Each party covenants not to sue the other for any claim arising from the "
        "permitted use of the licensed materials.",
    ],
    "Third Party Beneficiary": [
        "The Affiliates of Customer are intended third-party beneficiaries of this "
        "Agreement and may enforce its terms.",
    ],
}


def seed_documents() -> list[dict]:
    docs: list[dict] = []
    for label in LABEL_NAMES:
        for i, text in enumerate(SEED_CLAUSES.get(label, [])):
            docs.append({"id": f"seed::{label}::{i}", "label": label, "text": text})
    return docs


import re

# CUAD's official category names differ slightly from our routing-table labels.
# Most align after normalisation; these are the ones that don't.
_CUAD_ALIASES: dict[str, str] = {
    "notice period to terminate renewal": "Notice to Terminate Renewal",
    "price restrictions": "Price Restriction",
    "affiliate license-licensor": "Affiliate IP License - Licensor",
    "affiliate license-licensee": "Affiliate IP License - Licensee",
    "unlimited/all-you-can-eat-license": "Unlimited/All-You-Can-Eat License",
    "rofr/rofo/rofn": "ROFR/ROFO/ROFN",
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _build_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for name in LABEL_NAMES:
        lookup[_norm(name)] = name
    for cuad_name, our in _CUAD_ALIASES.items():
        lookup[_norm(cuad_name)] = our
    return lookup


_LOOKUP = _build_lookup()


def _category_from_question(question: str) -> str:
    # CUAD-QA questions embed the category in the first pair of double quotes.
    m = re.search(r'"([^"]+)"', question or "")
    return m.group(1) if m else (question or "")


def _category_to_label(category: str) -> str | None:
    return _LOOKUP.get(_norm(category))


def load_full_cuad(dataset: str = "theatticusproject/cuad-qa") -> list[dict]:
    """Load the COMPLETE CUAD dataset via HuggingFace `datasets`.

    Each CUAD-QA row poses one category question against a contract; the answer
    spans are the labelled clause text. We map the category to our taxonomy and
    de-duplicate identical (label, span) pairs. Returns [] if unavailable.
    """
    try:
        from datasets import load_dataset
    except Exception as e:
        raise RuntimeError(f"`datasets` package not installed: {e}")

    last_err: Exception | None = None
    ds = None
    for name in (dataset, "cuad", "theatticusproject/cuad-qa"):
        try:
            ds = load_dataset(name, split="train", trust_remote_code=True)
            break
        except Exception as e:
            last_err = e
            continue
    if ds is None:
        raise RuntimeError(f"could not load CUAD dataset: {last_err}")

    docs: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, row in enumerate(ds):
        label = _category_to_label(_category_from_question(row.get("question", "")))
        if not label:
            continue
        for span in (row.get("answers", {}) or {}).get("text", []) or []:
            span = (span or "").strip()
            if len(span) < 25:
                continue
            key = (label, span)
            if key in seen:
                continue
            seen.add(key)
            docs.append({"id": f"cuad::{len(docs)}", "label": label, "text": span})
    return docs
