"""Company policy template.

Three sections — legal, compliance, financial — each a set of fields with
guidance and a placeholder the company fills in. Findings from each domain
agent are evaluated against the corresponding filled section.

The field set is derived from the standard risk areas covered by the CUAD
taxonomy and common corporate contracting standards.
"""
from __future__ import annotations

from copy import deepcopy

from .contract_requirements import blank_contract_requirements


def _field(label: str, guidance: str, placeholder: str) -> dict:
    return {
        "label": label,
        "guidance": guidance,
        "placeholder": placeholder,
        "value": "",
        "by_contract_type": {},
    }


DEFAULT_TEMPLATE: dict[str, dict[str, dict]] = {
    "legal": {
        # CUAD #36 (+ legal also) / #35
        "cap_on_liability": _field(
            "Cap on Liability (CUAD)",
            "CUAD: Cap on Liability — ceiling on total liability. Primary financial; legal also reviews.",
            "e.g. Each party's aggregate liability capped at 12 months' fees with mutual carve-outs for confidentiality, IP, and willful misconduct.",
        ),
        "uncapped_liability": _field(
            "Uncapped Liability (CUAD)",
            "CUAD: Uncapped Liability — liability with no ceiling. Primary legal.",
            "e.g. No uncapped general-breach liability; uncapped only for narrow mutual carve-outs (IP, confidentiality, willful misconduct).",
        ),
        "liquidated_damages": _field(
            "Liquidated Damages (CUAD)",
            "CUAD: Liquidated Damages — pre-agreed sum on breach. Primary financial; legal also reviews.",
            "e.g. Mutual, reasonable pre-estimate of loss; sole remedy for the defined breach; no punitive amounts.",
        ),
        # CUAD #16
        "termination_for_convenience": _field(
            "Termination for Convenience (CUAD)",
            "CUAD: Termination for Convenience — end without cause. Primary legal.",
            "e.g. Customer may terminate on 30 days' notice with pro-rata refund of prepaid unused fees.",
        ),
        # CUAD #33
        "post_termination_services": _field(
            "Post-Termination Services (CUAD)",
            "CUAD: Post-Termination Services — transition and data return after exit. Primary legal.",
            "e.g. Vendor provides up to 90 days' transition assistance and returns all data within 30 days.",
        ),
        # CUAD #17
        "rofr_rofo_rofn": _field(
            "ROFR / ROFO / ROFN (CUAD)",
            "CUAD: Rights of first refusal/offer/negotiation. Primary legal.",
            "e.g. No ROFR/ROFO/ROFN binding Customer; if unavoidable, narrow scope and fair-market pricing.",
        ),
        # CUAD #19
        "anti_assignment": _field(
            "Anti-Assignment (CUAD)",
            "CUAD: Anti-Assignment — restrictions on transferring the agreement. Primary legal.",
            "e.g. Vendor may not assign without Customer's prior written consent; Customer may assign to affiliates/M&A successors.",
        ),
        # CUAD #18
        "change_of_control": _field(
            "Change of Control (CUAD)",
            "CUAD: Change of Control — rights when ownership changes. Primary legal.",
            "e.g. Change of control of vendor giving Customer termination for convenience with pro-rata refund.",
        ),
        # CUAD #24
        "ip_ownership_assignment": _field(
            "IP Ownership Assignment (CUAD)",
            "CUAD: IP Ownership Assignment — who owns created IP. Primary legal.",
            "e.g. Customer owns all bespoke deliverables and work product; vendor retains pre-existing IP only.",
        ),
        # CUAD #25
        "joint_ip_ownership": _field(
            "Joint IP Ownership (CUAD)",
            "CUAD: Joint IP Ownership — shared ownership of IP. Primary legal.",
            "e.g. Joint IP ownership is not acceptable; Customer must own bespoke work product exclusively.",
        ),
        # CUAD #26
        "license_grant": _field(
            "License Grant (CUAD)",
            "CUAD: License Grant — scope of rights granted. Primary legal.",
            "e.g. License scope must match fees paid; no hidden usage fees or retroactive true-ups.",
        ),
        # CUAD #27
        "non_transferable_license": _field(
            "Non-Transferable License (CUAD)",
            "CUAD: Non-Transferable License — license cannot be assigned. Primary legal.",
            "e.g. License transferable to affiliates and successors without vendor consent; reject vendor veto on internal reorganizations.",
        ),
        # CUAD #28
        "affiliate_ip_license_licensor": _field(
            "Affiliate IP License — Licensor (CUAD)",
            "CUAD: Affiliate IP License (Licensor) — licensor grants rights to affiliates. Primary legal.",
            "e.g. Licensor affiliate grants must be limited to operation of licensed products; no expansion of licensor rights against Customer.",
        ),
        # CUAD #29
        "affiliate_ip_license_licensee": _field(
            "Affiliate IP License — Licensee (CUAD)",
            "CUAD: Affiliate IP License (Licensee) — licensee may use through affiliates. Primary legal.",
            "e.g. Customer and affiliates may use licensed IP for internal business purposes without per-affiliate fees.",
        ),
        # CUAD #31
        "irrevocable_perpetual_license": _field(
            "Irrevocable or Perpetual License (CUAD)",
            "CUAD: Irrevocable or Perpetual License. Primary legal.",
            "e.g. As licensee, perpetual rights for fees paid; escrow required. As licensor, avoid perpetual grants without ongoing fees.",
        ),
        # CUAD #32
        "source_code_escrow": _field(
            "Source Code Escrow (CUAD)",
            "CUAD: Source Code Escrow — deposit of source on insolvency. Primary legal.",
            "e.g. Source code escrow with release on vendor insolvency, cessation of support, or material breach.",
        ),
        # CUAD #30
        "unlimited_license": _field(
            "Unlimited / All-You-Can-Eat License (CUAD)",
            "CUAD: Unlimited License — fixed fee for unlimited use. Primary financial; legal also reviews.",
            "e.g. Unlimited means fixed capped fee for the term; no retroactive true-up or vague fair-use audits.",
        ),
        # CUAD #9
        "most_favored_nation": _field(
            "Most Favored Nation (CUAD)",
            "CUAD: Most Favored Nation — pricing parity obligation. Primary financial; legal also reviews.",
            "e.g. No MFN on Customer; if unavoidable, limit to identical scope/volume, prospective only.",
        ),
        # CUAD #8
        "governing_law": _field(
            "Governing Law (CUAD)",
            "CUAD: Governing Law — choice of law and jurisdiction. Primary compliance; legal also reviews.",
            "e.g. Governing law in a jurisdiction where Customer operates; courts available for IP/confidentiality injunctions.",
        ),
        # CUAD #10
        "non_compete": _field(
            "Non-Compete (CUAD)",
            "CUAD: Non-Compete — restriction on competing activity. Primary compliance; legal also reviews.",
            "e.g. No non-compete exceeding 12 months or broader than the specific services purchased.",
        ),
        # CUAD #11
        "exclusivity": _field(
            "Exclusivity (CUAD)",
            "CUAD: Exclusivity — exclusive dealing obligations. Primary compliance; legal also reviews.",
            "e.g. Default non-exclusive; any exclusivity requires business justification and reciprocal obligations.",
        ),
        # CUAD #12
        "no_solicit_customers": _field(
            "No-Solicit of Customers (CUAD)",
            "CUAD: No-Solicit of Customers. Primary compliance; legal also reviews.",
            "e.g. Customer no-solicit must be mutual and limited to customers directly introduced under the agreement.",
        ),
        # CUAD #13
        "competitive_restriction_exception": _field(
            "Competitive Restriction Exception (CUAD)",
            "CUAD: Competitive Restriction Exception — carve-out from restrictive covenants. Primary compliance; legal also reviews.",
            "e.g. Carve-outs must allow Customer to compete generally; exceptions narrowly drafted and mutual.",
        ),
        # CUAD #14
        "no_solicit_employees": _field(
            "No-Solicit of Employees (CUAD)",
            "CUAD: No-Solicit of Employees. Primary compliance; legal also reviews.",
            "e.g. Employee no-solicit up to 12 months, mutual, limited to employees directly involved in the engagement.",
        ),
        # CUAD #15
        "non_disparagement": _field(
            "Non-Disparagement (CUAD)",
            "CUAD: Non-Disparagement. Primary compliance; legal also reviews.",
            "e.g. Non-disparagement must be mutual; no restriction on truthful regulatory or legal disclosures.",
        ),
        # CUAD #34
        "audit_rights": _field(
            "Audit Rights (CUAD)",
            "CUAD: Audit Rights — right to inspect records. Primary compliance; legal also reviews.",
            "e.g. Customer may audit vendor compliance annually on 30 days' notice; vendor audit rights over Customer must be mutual and equally limited.",
        ),
        # CUAD #40
        "covenant_not_to_sue": _field(
            "Covenant Not to Sue (CUAD)",
            "CUAD: Covenant Not to Sue — agreement not to bring claims. Primary legal.",
            "e.g. No broad covenant not to sue; any release mutual, scoped to defined disputes, and with carve-outs for IP and regulatory claims.",
        ),
        # CUAD #41
        "third_party_beneficiary": _field(
            "Third Party Beneficiary (CUAD)",
            "CUAD: Third Party Beneficiary — non-parties with enforceable rights. Primary legal.",
            "e.g. No third-party beneficiaries except expressly identified affiliates for limited benefit; reject open-ended beneficiary classes.",
        ),
        # CUAD #38
        "warranty_duration": _field(
            "Warranty Duration (CUAD)",
            "CUAD: Warranty Duration — how long warranties last. Primary financial; legal also reviews.",
            "e.g. Minimum 12-month conformance warranty (90 days floor) with repair, replace, or refund remedy.",
        ),
    },
    "compliance": {
        "non_compete": _field(
            "Non-Compete / Exclusivity",
            "Limits on restrictive covenants you can accept.",
            "e.g. No non-compete exceeding 12 months or beyond the contract scope; no broad exclusivity.",
        ),
        "audit_rights": _field(
            "Audit Rights",
            "Audit frequency, notice, scope, and access limits from a compliance and "
            "regulatory oversight perspective. Audits should be proportionate, scheduled "
            "with adequate notice, limited to records directly relevant to the agreement, "
            "and conducted during business hours without undue disruption; remote or "
            "unrestricted system access requires prior written approval "
            "(see common third-party audit and SOC 2 / ISO 27001 assurance practice).",
            "e.g. Audits limited to once per year with 30 days' notice during business hours.",
        ),
        "data_protection": _field(
            "Data Protection",
            "Required data-protection and privacy obligations.",
            "e.g. GDPR-compliant DPA required; no transfer of personal data outside approved regions.",
        ),
        "anti_corruption": _field(
            "Anti-Corruption / Sanctions",
            "Anti-bribery, sanctions, and ethics requirements.",
            "e.g. Counterparty must warrant compliance with FCPA/UK Bribery Act and sanctions laws.",
        ),
        "reporting_deadlines": _field(
            "Reporting & Deadlines",
            "Notice and reporting obligations and deadline tolerances.",
            "e.g. Any non-renewal/termination notice window under 60 days must be flagged.",
        ),
        "no_solicit": _field(
            "No-Solicit",
            "Acceptable no-solicit of customers/employees scope.",
            "e.g. Employee no-solicit acceptable up to 12 months; customer no-solicit must be mutual.",
        ),
        "governing_law": _field(
            "Governing Law",
            "Acceptable governing law and forum from a compliance/regulatory lens. "
            "Parties may choose the law that interprets the contract, but the choice should "
            "bear a reasonable connection to the transaction or a party, align with jurisdictions "
            "where you operate, and not impede regulatory reporting or mandatory local obligations "
            "(see Icertis, Sirion, Freshfields on choice-of-law clauses).",
            "e.g. Governing law must be England & Wales, Singapore, or an Indian jurisdiction; "
            "US state law or exclusive foreign courts require prior compliance approval.",
        ),
        "non_disparagement": _field(
            "Non-Disparagement",
            "Limits on one-sided or overbroad restrictions on negative statements. "
            "Enforceable clauses are typically mutual, time-limited, narrowly scoped to "
            "business-related reputational harm, and must not block whistleblowing, "
            "regulatory complaints, or truthful statements required by law "
            "(see Practical Law / Lexology guidance on non-disparagement provisions).",
            "e.g. Mutual non-disparagement for up to 12 months, limited to false or reckless "
            "statements that harm reputation; no restriction on reports to regulators or "
            "truthful testimony.",
        ),
        "competitive_restriction_exception": _field(
            "Competitive Restriction Exception",
            "When carve-outs from non-compete or exclusivity are acceptable under "
            "competition-law compliance. Exceptions should be narrow, objectively defined, "
            "and not undermine the overall restraint; indefinite or overbroad exceptions "
            "may fall outside block-exemption safe harbours under UK VABEO and EU vertical "
            "restraints guidelines (see CMA VABEO guidance, LexisNexis on non-compete clauses).",
            "e.g. Competitive-restriction exceptions limited to pre-existing products and "
            "named competitors; no exception that permits general unrestricted competition.",
        ),
        "change_of_control": _field(
            "Change of Control",
            "Compliance requirements when ownership or control of a party changes. "
            "Define acceptable triggers (share transfer, board control, M&A), notice "
            "obligations, and whether consent or termination rights apply; ensure "
            "continued regulatory compliance, data-protection continuity, and audit "
            "trail of consents (see FCA/PRA change-in-control guidance, sector CoC practice).",
            "e.g. Change of control requires 30 days' prior written notice; counterparty "
            "may terminate only if the acquirer is on a sanctions list or lacks required licences.",
        ),
        "anti_assignment": _field(
            "Anti-Assignment",
            "Restrictions on assigning rights or delegating obligations without consent, "
            "from a compliance and continuity standpoint. Assignment without consent can "
            "transfer regulated obligations, confidential data, or subcontractor controls "
            "to unvetted parties; consent should be in writing and not unreasonably withheld "
            "(see OlenderFeldman, Morgan Lewis on anti-assignment and regulatory continuity).",
            "e.g. No assignment without prior written consent; consent not unreasonably "
            "withheld for affiliates; assignment in breach is void.",
        ),
        "insurance": _field(
            "Insurance",
            "Minimum insurance coverage and proof-of-coverage requirements for counterparties. "
            "Contracts should specify required lines (e.g. CGL, workers' compensation, "
            "professional/cyber), minimum limits, certificate-of-insurance (ACORD 25) "
            "submission, additional-insured status, and ongoing renewal monitoring "
            "(see NY CCA insurance-in-contracts guidelines, Alliant IRIC manual).",
            "e.g. CGL USD 2M per occurrence / USD 4M aggregate, workers' comp as required "
            "by law, cyber USD 1M where personal data is processed; COI due before start.",
        ),
    },
    "financial": {
        "expiration_date": _field(
            "Expiration Date",
            "The fixed date the agreement term ends. Preferred: specific end date, no fees or obligations survive expiry. Acceptable: defined end date with limited, bounded wind-down obligations. Walk-away: ambiguous/open-ended end date, or charges continue after expiry.",
            "e.g. This Agreement expires on [DATE]; no further fees accrue after expiry absent a signed renewal.",
        ),
        "auto_renewal": _field(
            "Auto-Renewal Term",
            "How and for how long the contract renews. Preferred: opt-in renewal (express written agreement). Acceptable: auto-renewal capped to one period with a clear opt-out window and a renewal price cap. Walk-away: evergreen auto-renewal with no price cap and/or no realistic opt-out.",
            "e.g. Auto-renews for one 12-month term unless either party gives 60 days' notice; renewal fees capped at CPI or 5%.",
        ),
        "notice_to_terminate_renewal": _field(
            "Notice to Terminate Renewal",
            "The deadline by which you must act to stop a renewal (miss-it-and-you-pay). Preferred: 30-60 days' notice with a vendor reminder before the window. Acceptable: up to ~90 days' notice, clearly stated. Walk-away: very long/early notice (>90 days), buried, or notice required by hard-copy mail only.",
            "e.g. Either party may prevent renewal with 60 days' written notice; provider sends a reminder 90 days before the deadline.",
        ),
        "most_favored_nation": _field(
            "Most Favored Nation",
            "A promise to give the counterparty terms/pricing at least as good as anyone else's. Preferred: no MFN obligation on us, or MFN runs in our favor. Acceptable: narrow MFN limited to identical products/volumes, time-boxed, with audit limits. Walk-away: broad MFN forcing automatic price matching across all customers/products with retroactive true-ups.",
            "e.g. MFN limited to substantially identical scope and volume, applies prospectively only, and excludes promotional or one-off pricing.",
        ),
        "revenue_share": _field(
            "Revenue / Profit Sharing",
            "Sharing a percentage of revenue or profit with the counterparty. Preferred: clearly defined share on net revenue with a defined base and cap. Acceptable: gross-revenue share at a moderate, fixed rate with audit rights. Walk-away: open-ended or escalating share, undefined revenue base, or share of gross with no cost deductions.",
            "e.g. Revenue share is X% of net revenue (gross less defined deductions), reconciled quarterly, with audit rights.",
        ),
        "pricing": _field(
            "Price Restriction",
            "Limits on how/whether prices can change. Preferred: prices fixed for the term; increases capped at CPI/5% at renewal with notice. Acceptable: annual increase capped to a defined benchmark with >=60 days' notice. Walk-away: unilateral increases at the counterparty's discretion, uncapped or with minimal notice.",
            "e.g. Fees fixed during the Initial Term; at renewal, increases limited to the lesser of CPI or 5% with 60 days' notice.",
        ),
        "payment_terms": _field(
            "Payment Terms",
            "Required payment terms.",
            "e.g. Net-45 payment terms; no upfront payment exceeding 25% of contract value.",
        ),
        "minimum_commitment": _field(
            "Minimum Commitment",
            "Obligation to buy/pay for a minimum volume or value (take-or-pay). Preferred: no minimum, or a modest minimum with carry-forward of unused volume. Acceptable: defined minimum with true-down at renewal and carry-forward of prepaid amounts. Walk-away: large minimum with no off-ramp, auto-escalating each term, use-it-or-lose-it.",
            "e.g. Unused prepaid volume carries forward 12 months; minimums may be adjusted at each renewal.",
        ),
        "volume_restriction": _field(
            "Volume Restriction",
            "Caps or floors on quantities you may buy/sell/use. Preferred: no restrictive caps; flexible scaling up or down. Acceptable: reasonable caps with a defined process (and pricing) to exceed them. Walk-away: hard caps with punitive overage fees, or floors that force over-purchase.",
            "e.g. Volumes may be exceeded at the same unit price; no overage penalty beyond the agreed rate.",
        ),
        "unlimited_license": _field(
            "Unlimited / All-You-Can-Eat License",
            "A license priced as unlimited use/seats/consumption. Preferred: truly unlimited use for a fixed, capped fee with no true-up. Acceptable: 'unlimited' with reasonable, defined fair-use limits stated up front. Walk-away: 'unlimited' subject to vague fair-use that enables retroactive true-up charges or penalty audits.",
            "e.g. Fee is fixed and covers all use during the term; any usage limits are quantified here and carry no retroactive charge.",
        ),
        "liability_cap_amount": _field(
            "Cap on Liability",
            "The ceiling on a party's total liability. Preferred: mutual cap >= greater of 12 months' fees or 1x contract value, with uncapped carve-outs for confidentiality, IP, and willful misconduct. Acceptable: mutual cap at 12 months' fees with limited carve-outs. Walk-away: cap far below contract value, one-sided, or our indemnities sit outside the cap while theirs are capped.",
            "e.g. Each party's aggregate liability is capped at the fees paid in the trailing 12 months, with mutual uncapped carve-outs for confidentiality, IP, and willful misconduct.",
        ),
        "uncapped_liability": _field(
            "Uncapped Liability",
            "Liability with no ceiling at all. Preferred: no uncapped liability except narrow, mutual carve-outs (IP, confidentiality, willful misconduct). Acceptable: uncapped only for those mutual carve-outs. Walk-away: broad uncapped liability for general breach, or uncapped only against us.",
            "e.g. Replace uncapped general liability with a 12-month-fees cap; keep only mutual carve-outs uncapped.",
        ),
        "liquidated_damages": _field(
            "Liquidated Damages",
            "A pre-agreed sum payable on breach instead of proving actual loss. Preferred: mutual, a genuine pre-estimate of loss, stated as the sole remedy. Acceptable: reasonable amount tied to actual impact, for defined breaches. Walk-away: punitive amount, one-sided, or payable on top of other remedies.",
            "e.g. Liquidated damages are a genuine pre-estimate of loss, apply mutually, and are the sole and exclusive remedy for the relevant breach.",
        ),
        "warranty_duration": _field(
            "Warranty Duration",
            "How long warranties (and remedy obligations) last. Preferred: warranty period appropriate to the deliverable (e.g. 12+ months) with a clear remedy. Acceptable: 90 days-12 months with a defined remedy and cure. Walk-away: 'as-is'/no warranty, a warranty so short it is meaningless, or all warranties disclaimed.",
            "e.g. Provider warrants conformity for twelve (12) months and will repair, replace, or refund non-conforming deliverables.",
        ),
        "insurance": _field(
            "Insurance",
            "Required insurance coverage types and limits. Preferred: coverage and limits proportional to risk (e.g. cyber, professional, general liability) with us as additional insured. Acceptable: standard coverage at commercially reasonable limits. Walk-away: no insurance required for a high-risk engagement, or limits far below potential exposure.",
            "e.g. Provider maintains [cyber / professional / general] liability of at least $[X] and names Customer as additional insured.",
        ),
        "termination_for_convenience": _field(
            "Termination for Convenience",
            "Right to end the contract without cause. Preferred: mutual right with reasonable notice; pro-rated refund of prepaid fees. Acceptable: counterparty right with notice plus transition assistance and refund of prepaid, unused fees. Walk-away: counterparty may terminate at will with no refund, or we owe early-termination penalties.",
            "e.g. On termination for convenience, provider refunds prepaid, unused fees and provides 60 days' transition assistance.",
        ),
        "rofr_rofo_rofn": _field(
            "ROFR / ROFO / ROFN",
            "Rights of first refusal/offer/negotiation that can bind future deals/pricing. Preferred: no such right binding us. Acceptable: narrow, time-boxed right with a clear, market-based pricing mechanism. Walk-away: broad right that freezes us out of better deals or forces below-market pricing.",
            "e.g. Limit the right to a defined scope and window, with pricing at fair market value.",
        ),
        "license_grant": _field(
            "License Grant",
            "What rights are granted and at what cost. Preferred: scope matches what we pay for; no hidden usage-based fees. Acceptable: defined scope with clearly priced expansion options. Walk-away: narrow grant relative to fee, or usage that triggers undefined extra charges.",
            "e.g. Grant covers [defined use]; any expansion is at the rates in the order form, with no retroactive fees.",
        ),
        "perpetual_license": _field(
            "Irrevocable or Perpetual License",
            "A license that cannot be revoked or never expires. Preferred (as licensee): perpetual/irrevocable rights for fees paid. Acceptable: perpetual with reasonable, separately-priced support/maintenance. Walk-away (as licensor): granting perpetual/irrevocable rights for a one-time fee with no ongoing value capture, or losing the ability to terminate on breach.",
            "e.g. License is perpetual for delivered versions; support/updates require an annual fee and may be terminated for non-payment.",
        ),
        "post_termination_services": _field(
            "Post-Termination Services",
            "Services/obligations that continue after termination (e.g. data export, transition). Preferred: defined transition services at pre-agreed rates with a data-return SLA. Acceptable: transition assistance for a set period at reasonable rates. Walk-away: open-ended post-termination obligations on us, or no exit/data-return support at all.",
            "e.g. Provider supplies transition services for up to 90 days at the contract rate and returns all data within 30 days.",
        ),
    },
}


def blank_template() -> dict:
    tmpl = deepcopy(DEFAULT_TEMPLATE)
    tmpl["contract_requirements"] = blank_contract_requirements()
    return tmpl


def merge_with_default(stored: dict | None) -> tuple[dict, bool]:
    """Backfill stored sections with DEFAULT_TEMPLATE fields, keeping filled values.

    Each section is rebuilt to match the default schema exactly (e.g. legal = 29 CUAD
    fields). Unknown or retired keys are dropped.
    """
    merged = deepcopy(stored) if isinstance(stored, dict) else {}
    changed = not isinstance(stored, dict)
    for section_key, fields in DEFAULT_TEMPLATE.items():
        section = merged.get(section_key)
        if not isinstance(section, dict):
            merged[section_key] = deepcopy(fields)
            changed = True
            continue
        rebuilt: dict[str, dict] = {}
        for field_key, field in fields.items():
            existing = section.get(field_key)
            value = existing.get("value", "") if isinstance(existing, dict) else ""
            by_contract_type = (
                existing.get("by_contract_type") if isinstance(existing, dict) else {}
            )
            if not isinstance(by_contract_type, dict):
                by_contract_type = {}
            rebuilt[field_key] = {
                **deepcopy(field),
                "value": value,
                "by_contract_type": by_contract_type,
            }
        if rebuilt != section:
            merged[section_key] = rebuilt
            changed = True
    return merged, changed


def _field_policy_lines(field: dict, contract_type: str | None) -> list[str]:
    """Policy bullets for one field.

    - Matching filled override → only that override (skip general).
    - No matching override → general only if filled.
    - Empty rules are omitted.
    """
    if not isinstance(field, dict):
        return []
    label = field.get("label", "Policy")

    if contract_type:
        overrides = field.get("by_contract_type")
        if isinstance(overrides, dict):
            override = overrides.get(contract_type)
            if isinstance(override, dict):
                meaning = (override.get("meaning") or "").strip()
                description = (override.get("description") or "").strip()
                if meaning or description:
                    line = f"- {label} [{contract_type}]"
                    if meaning:
                        line += f" — {meaning}"
                    if description:
                        line += f": {description}"
                    return [line]

    value = (field.get("value") or "").strip()
    if value:
        return [f"- {label} [General]: {value}"]
    return []


def section_to_policy_text(section: dict | None, contract_type: str | None = None) -> str:
    """Flatten a filled section to prose the domain agent can reason over.

    Per field: a filled override for the analyzed contract type replaces general.
    If no matching override, general is used when filled. Empty fields are skipped.
    """
    if not section:
        return ""
    lines: list[str] = []
    for field in section.values():
        lines.extend(_field_policy_lines(field, contract_type))
    return "\n".join(lines)
