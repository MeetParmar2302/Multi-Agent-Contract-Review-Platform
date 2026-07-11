from app.core.templates import merge_with_default, section_to_policy_text


def test_section_to_policy_text_generic_only():
    section = {
        "liability_cap": {
            "label": "Liability Cap Position",
            "value": "Cap at 12 months fees.",
            "by_contract_type": {},
        }
    }
    assert section_to_policy_text(section) == "- Liability Cap Position [General]: Cap at 12 months fees."
    assert section_to_policy_text(section, contract_type="NDA") == (
        "- Liability Cap Position [General]: Cap at 12 months fees."
    )


def test_section_to_policy_text_matching_override_replaces_general():
    section = {
        "liability_cap": {
            "label": "Liability Cap Position",
            "value": "Generic cap at 12 months fees.",
            "by_contract_type": {
                "Employment Agreement": {
                    "meaning": "EA employment liability",
                    "description": "Cap at 6 months salary for EA.",
                }
            },
        }
    }
    text = section_to_policy_text(section, contract_type="Employment Agreement")
    assert "[Employment Agreement]" in text
    assert "6 months salary" in text
    assert "[General]" not in text
    assert "Generic cap" not in text


def test_section_to_policy_text_ignores_override_when_type_mismatch():
    section = {
        "liability_cap": {
            "label": "Liability Cap Position",
            "value": "Generic cap at 12 months fees.",
            "by_contract_type": {
                "Employment Agreement": {
                    "meaning": "EA only",
                    "description": "EA rule",
                }
            },
        }
    }
    text = section_to_policy_text(section, contract_type="NDA")
    assert text == "- Liability Cap Position [General]: Generic cap at 12 months fees."
    assert "EA only" not in text
    assert "[Employment Agreement]" not in text


def test_empty_fields_omitted_from_policy_text():
    section = {
        "ip_ownership": {
            "label": "IP Ownership",
            "value": "",
            "by_contract_type": {
                "Employment Agreement": {"meaning": "", "description": ""},
            },
        },
        "warranty": {
            "label": "Warranty",
            "value": "  ",
            "by_contract_type": {},
        },
        "liability_cap": {
            "label": "Liability Cap Position",
            "value": "Cap at 12 months.",
            "by_contract_type": {
                "Employment Agreement": {"meaning": "", "description": ""},
            },
        },
    }
    text = section_to_policy_text(section, contract_type="Employment Agreement")
    assert text == "- Liability Cap Position [General]: Cap at 12 months."
    assert "IP Ownership" not in text
    assert "Warranty" not in text


def test_merge_preserves_by_contract_type():
    stored = {
        "legal": {
            "cap_on_liability": {
                "label": "Cap on Liability (CUAD)",
                "guidance": "old",
                "placeholder": "x",
                "value": "filled",
                "by_contract_type": {
                    "MSA": {"meaning": "MSA meaning", "description": "MSA rule"}
                },
            }
        }
    }
    merged, _ = merge_with_default(stored)
    ov = merged["legal"]["cap_on_liability"]["by_contract_type"]["MSA"]
    assert ov["description"] == "MSA rule"
