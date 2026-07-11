// Recommended ("preferred"-stance) policy language, keyed by the backend field
// key. Used by the Policy Portal's "Auto" toggle to one-click populate the
// company's standard position for each clause in a section.
//
// Legal section: one field per CUAD label routed to the legal agent (primary or also).

export const AUTOFILL_LEGAL = {
  cap_on_liability:
    "Each party's aggregate liability capped at the greater of 12 months' fees paid or payable or 1x contract value. Mutual uncapped carve-outs only for confidentiality breach, IP infringement, gross negligence, willful misconduct, and data protection violations. Reject sub-cap liability, one-sided caps, or caps far below contract value.",
  uncapped_liability:
    "No uncapped liability for ordinary breach. Uncapped exposure acceptable only for narrow, mutual carve-outs: IP infringement, confidentiality breach, willful misconduct, and data protection violations. Replace broad uncapped general liability with a 12-month-fees cap.",
  liquidated_damages:
    "Liquidated damages must be mutual, a genuine pre-estimate of loss, and the sole remedy for the defined breach. Capped at 5% of annual contract value unless tied to specific SLA metrics. Reject punitive, one-sided, or stacked remedies.",
  termination_for_convenience:
    "Customer may terminate for convenience on 30 days' written notice after the initial term, with pro-rata refund of prepaid unused fees. Mutual convenience termination preferred. Reject vendor at-will termination against Customer or early-termination penalties on Customer.",
  post_termination_services:
    "Vendor provides transition assistance for up to 90 days at contract rates, exports Customer data in machine-readable format within 30 days, and certifies deletion within 60 days. Reject open-ended post-termination obligations on Customer.",
  rofr_rofo_rofn:
    "No ROFR, ROFO, or ROFN binding Customer. If unavoidable, limit to defined scope, time-boxed window, and fair-market pricing. Reject rights that block better deals or force below-market terms.",

  anti_assignment:
    "Vendor may not assign or delegate without Customer's prior written consent (not unreasonably withheld for non-competitor successors). Customer may assign to affiliates and M&A successors without consent. Vendor remains liable for subcontractors.",
  change_of_control:
    "Change of control of vendor that materially impairs service, security, or support gives Customer termination for convenience with pro-rata refund. Customer change of control does not require vendor consent for internal reorganizations.",

  ip_ownership_assignment:
    "Customer owns all bespoke deliverables, customizations, and work product created under the agreement. Vendor retains pre-existing and background IP only, with a limited license to Customer as needed to use deliverables.",
  joint_ip_ownership:
    "Joint IP ownership is not acceptable. Customer must own bespoke work product exclusively. Reject shared ownership of deliverables or inventions created for Customer.",
  license_grant:
    "License scope must match fees paid; no hidden usage-based fees. Expansion priced per the order form with no retroactive charges. Reject narrow grants that trigger undefined extra fees.",
  non_transferable_license:
    "License must be transferable to Customer affiliates and successors without vendor consent for internal reorganizations. Reject non-transferable licenses that block M&A or group restructuring.",
  affiliate_ip_license_licensor:
    "Licensor affiliate grants must not expand licensor's rights against Customer or impose additional fees. Affiliate scope limited to operation of the licensed product as documented.",
  affiliate_ip_license_licensee:
    "Customer and its affiliates may use licensed IP for internal business purposes without per-affiliate fees. Affiliate use must not extend to unrelated third parties without consent.",
  irrevocable_perpetual_license:
    "As licensee: perpetual/irrevocable rights for fees paid; support terminable for non-payment; escrow on insolvency. As licensor: avoid perpetual irrevocable grants for one-time fees without ongoing revenue or termination rights.",
  source_code_escrow:
    "Source code escrow required for material software dependencies, with release on vendor insolvency, cessation of support, or material breach. Escrow agent must be independent and release conditions clearly defined.",
  unlimited_license:
    "'Unlimited' use must be a fixed capped fee for the term with no true-up. Any fair-use limits quantified upfront. Reject vague unlimited language enabling retroactive audits or penalty charges.",
  most_favored_nation:
    "No MFN obligation on Customer. If unavoidable, limit to substantially identical scope and volume, prospective only, exclude promotional pricing, and no retroactive true-ups.",

  governing_law:
    "Governing law in a jurisdiction where Customer operates (e.g. Delaware, New York, England & Wales, Singapore, India). Courts available for injunctive relief on IP, confidentiality, and data disputes. Neutral arbitration only with court relief preserved.",
  non_compete:
    "No non-compete exceeding 12 months or broader than the specific services purchased. Geographic scope limited to countries where services are delivered. Reject worldwide or industry-wide non-competes.",
  exclusivity:
    "Default non-exclusive relationship. Exclusivity requires business justification, reciprocal obligations, and executive approval. Reject broad exclusivity without consideration.",
  no_solicit_customers:
    "Customer no-solicit must be mutual and limited to customers directly introduced under the agreement. Reject broad customer non-solicit restricting ordinary-course business.",
  competitive_restriction_exception:
    "Restrictive covenant carve-outs must allow Customer to compete in its ordinary business. Exceptions narrowly drafted, mutual, and time-boxed.",
  no_solicit_employees:
    "Employee no-solicit acceptable up to 12 months post-termination, mutual, limited to employees directly involved in the engagement. Reject blanket hiring restrictions.",
  non_disparagement:
    "Non-disparagement must be mutual. No restriction on truthful statements to regulators, courts, or in legal proceedings.",
  audit_rights:
    "Customer may audit vendor compliance (security, data protection, financial obligations) once per 12 months on 30 days' notice, during business hours. Vendor audit rights over Customer must be mutual and equally limited.",

  covenant_not_to_sue:
    "No broad covenant not to sue. Any mutual release scoped to defined disputes only, with carve-outs for IP, regulatory, and criminal matters.",
  third_party_beneficiary:
    "No third-party beneficiaries except expressly named affiliates for limited benefit. Reject open-ended beneficiary classes or rights enforceable against Customer by non-parties.",

  warranty_duration:
    "Vendor warrants conformance for at least 12 months from acceptance (90 days minimum). Remedies: correction, re-performance, or refund. Reject 'as-is' for paid services or exclusive remedies that cap all claims.",
};

// Compliance positions drawn from common corporate contracting practice
// (ICC anti-corruption clauses, UK VABEO/CMA vertical restraints guidance,
// GDPR/DPDP data-processing standards, FCA/PRA change-in-control practice,
// SOC 2/ISO 27001 audit norms, Practical Law/Lexology non-disparagement
// guidance, and standard third-party insurance/COI requirements).
export const AUTOFILL_COMPLIANCE = {
  non_compete:
    "Non-compete or exclusivity obligations on us are not acceptable beyond the specific scope of services, must never exceed 12 months, and must never be worldwide or broad in geographic scope. Reject indefinite post-termination non-competes and broad exclusivity that forecloses ordinary competition (see UK VABEO / CMA vertical restraints guidance).",
  audit_rights:
    "Audits of our records are limited to once per year on at least 15 business days' written notice, during business hours, and limited to records directly relevant to the agreement. Remote or unrestricted access to our systems is not permitted without prior written approval and appropriate confidentiality and security safeguards (aligned with proportionate third-party audit / SOC 2 assurance practice).",
  data_protection:
    "A GDPR- and DPDP-compliant data processing agreement is mandatory before any personal data is exchanged. Personal data must not be transferred outside approved regions or to sub-processors without our prior written consent and appropriate safeguards (e.g. SCCs or equivalent). Reject processing without a DPA or without defined security, breach-notification, and deletion obligations.",
  anti_corruption:
    "Counterparty must warrant compliance with the FCPA, UK Bribery Act, and applicable sanctions and export-control laws, maintain an adequate anti-corruption programme, and permit termination for proven bribery or corruption. Contracts should include ICC-style anti-corruption representations and cooperation with due diligence (see ICC 2023 Rules on Combating Corruption / Ethisphere model policy practice).",
  reporting_deadlines:
    "Any notice, reporting, non-renewal, or termination window shorter than 60 days must be flagged and is not acceptable without compliance approval. Require clear calendar deadlines, written notice, and a vendor reminder before renewal opt-out or regulatory reporting deadlines. Reject buried, hard-copy-only, or unreasonably short notice periods.",
  no_solicit:
    "Employee no-solicit is acceptable for up to 12 months and must be mutual. Customer no-solicit must be mutual, limited to customers with whom the restricted party had material contact under the agreement, and must not restrict ordinary-course business or existing relationships. Reject one-sided or multi-year no-solicit of employees or customers.",
  governing_law:
    "Governing law must be a jurisdiction where we operate and can meet mandatory regulatory obligations (e.g. England & Wales, Singapore, or an approved Indian jurisdiction). US state law, exclusive foreign courts, or a forum that impedes regulatory reporting or local compliance requires prior written compliance approval and is not acceptable by default.",
  non_disparagement:
    "Non-disparagement must be mutual, limited to 12 months after termination, and restricted to false or reckless statements that materially harm business reputation. It must expressly permit whistleblowing, regulatory complaints, subpoena responses, and truthful statements required by law (see Practical Law / Lexology non-disparagement guidance). Reject one-sided, indefinite, or overbroad 'negative comment' restrictions.",
  competitive_restriction_exception:
    "Any competitive-restriction exception must be narrow, objectively defined, and limited to pre-existing products or services and specifically named competitors. Exceptions must not permit general unrestricted competition, must not be indefinite, and must not undermine competition-law compliance under applicable vertical-restraints rules (see UK VABEO / EU vertical restraints guidelines).",
  change_of_control:
    "Any change of control (including merger, acquisition, or transfer of more than 50% voting control) requires at least 30 days' prior written notice. We must retain the right to terminate without penalty if the successor is on a sanctions list, lacks required licences or regulatory approvals, or cannot demonstrate continuity of data-protection and compliance obligations (see FCA/PRA change-in-control practice). Reject automatic consent to change-of-control assignments without notice.",
  anti_assignment:
    "Neither party may assign or delegate the agreement, or any rights or obligations under it, without our prior written consent. Consent may not be unreasonably withheld for assignment to a wholly owned affiliate that assumes all obligations. Any assignment in breach must be void. Reject free assignment by the counterparty to unknown third parties, including upon change of control (see standard anti-assignment / regulatory continuity practice).",
  insurance:
    "Before services start, counterparty must provide a current certificate of insurance (ACORD 25) showing: commercial general liability of at least USD 5,000,000 per occurrence and USD 10,000,000 aggregate; workers' compensation as required by law; professional indemnity / E&O of at least USD 5,000,000 where services are provided; and cyber liability of at least USD 5,000,000 where personal data is processed. We must be named additional insured on CGL and cyber policies, with 30 days' notice of cancellation, and certificates renewed annually (see standard government / IRIC insurance-in-contracts practice).",
};

// Financial positions aligned with CUAD financial-risk labels and standard
// corporate procurement practice (term lifecycle, pricing, commitments, caps,
// liquidated damages, license economics, and exit/transition costs).
export const AUTOFILL_FINANCIAL = {
  expiration_date:
    "Meaning: the fixed date the agreement term ends. Preferred: a specific end date with no fees or obligations surviving expiry. Walk-away: ambiguous/open-ended end date, or charges continue after expiry. Fix: This Agreement expires on [DATE]; no further fees accrue after expiry absent a signed renewal.",
  auto_renewal:
    "Meaning: how and for how long the contract renews. Preferred: opt-in renewal by express written agreement. Walk-away: evergreen auto-renewal with no price cap and/or no realistic opt-out. Fix: Renewal requires written agreement, or auto-renews for one 12-month term unless either party gives 60 days' notice; renewal fees capped at CPI or 5%.",
  notice_to_terminate_renewal:
    "Meaning: the deadline by which you must act to stop a renewal ('miss-it-and-you-pay'). Preferred: 30-60 days' notice with a vendor reminder before the window. Walk-away: very long/early notice (>90 days), buried, or notice required by hard-copy mail only. Fix: Either party may prevent renewal with 60 days' written notice; provider shall send a reminder 90 days before the deadline.",
  most_favored_nation:
    "Meaning: a promise to give the counterparty terms/pricing at least as good as anyone else's. Preferred: no MFN obligation on us, or MFN runs in our favor. Walk-away: broad MFN forcing automatic price matching across all customers/products with retroactive true-ups. Fix: MFN limited to substantially identical scope and volume, applies prospectively only, and excludes promotional or one-off pricing.",
  revenue_share:
    "Meaning: sharing a percentage of revenue or profit with the counterparty. Preferred: a clearly defined share on net revenue with a defined base and cap. Walk-away: open-ended or escalating share, undefined revenue base, or share of gross with no cost deductions. Fix: Revenue share is X% of net revenue (gross less defined deductions), reconciled quarterly, with audit rights.",
  pricing:
    "Meaning: limits on how/whether prices can change (or be set). Preferred: prices fixed for the term; increases capped at CPI/5% at renewal with notice. Walk-away: unilateral increases at the counterparty's discretion, uncapped or with minimal notice. Fix: Fees fixed during the Initial Term; at renewal, increases limited to the lesser of CPI or 5% with 60 days' notice.",
  payment_terms:
    "Meaning: when and how invoices are paid, plus limits on prepayments and late-payment interest. Preferred: Net-45 from receipt of a valid invoice; no upfront/prepayment exceeding 25% of total contract value; late-payment interest at most 1% per month (or the legal maximum, if lower). Walk-away: Net-15 or shorter, upfront/prepayment above 25% of total value, fixed due dates not tied to receipt of a valid invoice, or penalty interest above 1% per month. Fix: Each installment is Net-45 from receipt of a valid invoice; any upfront is capped at 25% of total contract value with the balance spread across the term; late-payment interest is capped at 1% per month.",
  minimum_commitment:
    "Meaning: obligation to buy/pay for a minimum volume or value (take-or-pay). Preferred: no minimum, or a modest minimum with carry-forward of unused volume. Walk-away: large minimum with no off-ramp, auto-escalating each term, 'use it or lose it'. Fix: Unused prepaid volume carries forward 12 months; minimums may be adjusted at each renewal.",
  volume_restriction:
    "Meaning: caps or floors on quantities you may buy/sell/use. Preferred: no restrictive caps; flexible scaling up or down. Walk-away: hard caps with punitive overage fees, or floors that force over-purchase. Fix: Volumes may be exceeded at the same unit price; no overage penalty beyond the agreed rate.",
  unlimited_license:
    "Meaning: a license priced as unlimited use/seats/consumption. Preferred: truly unlimited use for a fixed, capped fee with no true-up. Walk-away: 'unlimited' subject to vague fair-use that enables retroactive true-up charges or audits with penalties. Fix: The fee is fixed and covers all use during the term; any usage limits are quantified here and carry no retroactive charge.",
  liability_cap_amount:
    "Meaning: the ceiling on a party's total liability. Preferred: a mutual cap >= the greater of fees paid/payable in 12 months (or 1x contract value), with uncapped carve-outs for confidentiality, IP infringement, and willful misconduct. Walk-away: cap far below contract value, one-sided (caps only our recovery), or our indemnities sit outside the cap while theirs are capped. Fix: Each party's aggregate liability is capped at the fees paid in the trailing 12 months, with carve-outs for confidentiality, IP, and willful misconduct uncapped and mutual.",
  uncapped_liability:
    "Meaning: liability with no ceiling at all. Preferred: no uncapped liability except narrow, mutual carve-outs (IP, confidentiality, willful misconduct). Walk-away: broad uncapped liability for general breach, or uncapped only against us. Fix: Replace uncapped general liability with a 12-month-fees cap; keep only mutual carve-outs uncapped.",
  liquidated_damages:
    "Meaning: a pre-agreed sum payable on breach instead of proving actual loss. Preferred: mutual, a genuine pre-estimate of loss, stated as the sole remedy. Walk-away: punitive amount, one-sided, or payable on top of other remedies. Fix: Liquidated damages are a genuine pre-estimate of loss, apply mutually, and are the sole and exclusive remedy for the relevant breach.",
  warranty_duration:
    "Meaning: how long warranties (and remedy obligations) last. Preferred: a warranty period appropriate to the deliverable (e.g. 12+ months) with a clear remedy. Walk-away: 'as-is'/no warranty, or a warranty so short (e.g. days) it is meaningless, or all warranties disclaimed. Fix: Provider warrants conformity for twelve (12) months and will repair, replace, or refund non-conforming deliverables.",
  insurance:
    "Meaning: required insurance coverage types and limits. Preferred: coverage and limits proportional to the risk (e.g. cyber, professional, general liability) with us as additional insured. Walk-away: no insurance required for a high-risk engagement, or limits far below potential exposure. Fix: Provider maintains [cyber / professional / general] liability of at least $[X] and names Customer as additional insured.",
  termination_for_convenience:
    "Meaning: the right to end the contract without cause. Preferred: a mutual right with reasonable notice and a pro-rated refund of prepaid fees. Walk-away: counterparty may terminate at will with no refund, or we owe early-termination penalties. Fix: On termination for convenience, provider refunds prepaid, unused fees and provides 60 days' transition assistance.",
  rofr_rofo_rofn:
    "Meaning: rights of first refusal/offer/negotiation that can bind future deals/pricing. Preferred: no such right binding us. Walk-away: broad right that freezes us out of better deals or forces below-market pricing. Fix: Limit the right to a defined scope and window, with pricing at fair market value.",
  license_grant:
    "Meaning: what rights are granted and at what cost. Preferred: scope matches what we pay for; no hidden usage-based fees. Walk-away: narrow grant relative to fee, or usage that triggers undefined extra charges. Fix: Grant covers [defined use]; any expansion is at the rates in the order form, with no retroactive fees.",
  perpetual_license:
    "Meaning: a license that cannot be revoked or never expires. Preferred (as licensee): perpetual/irrevocable rights for fees paid. Walk-away (as licensor): granting perpetual/irrevocable rights for a one-time fee with no ongoing value capture, or losing the ability to terminate on breach. Fix: License is perpetual for delivered versions; support/updates require an annual fee and may be terminated for non-payment.",
  post_termination_services:
    "Meaning: services/obligations that continue after termination (e.g. data export, transition). Preferred: defined transition services at pre-agreed rates with a data-return SLA. Walk-away: open-ended post-termination obligations on us, or no exit/data-return support at all. Fix: Provider supplies transition services for up to 90 days at the contract rate and returns all data within 30 days.",
};

// Per-section autofill maps, keyed by the section key the Policy Portal uses.
export const AUTOFILL = {
  legal: AUTOFILL_LEGAL,
  compliance: AUTOFILL_COMPLIANCE,
  financial: AUTOFILL_FINANCIAL,
};
