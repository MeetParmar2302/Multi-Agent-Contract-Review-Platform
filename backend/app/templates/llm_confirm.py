"""LLM adjudication for gray-band template clause coverage."""

from __future__ import annotations

from typing import Literal

from ..config import settings
from ..llm import client as llm
from ..llm import prompts

CoverageResult = Literal["present", "weak", "absent"]


def adjudicate_coverage(
    template_heading: str | None,
    template_text: str,
    upload_heading: str | None,
    upload_text: str,
    upload_label: str | None = None,
) -> CoverageResult:
    """Ask the LLM whether the upload substantively covers the expected clause."""
    if not settings.template_llm_confirm:
        return "absent"

    if not llm.available():
        return "absent"

    data = llm.complete_json(
        prompts.COVERAGE_SYSTEM,
        prompts.coverage_prompt(
            template_heading,
            template_text,
            upload_heading,
            upload_text,
            upload_label,
        ),
        name="template-coverage",
    )
    if not isinstance(data, dict):
        return "absent"
    status = (data.get("status") or "").strip().lower()
    if status in ("present", "weak", "absent"):
        if status == "weak":
            status = "present"
        return status  # type: ignore[return-value]
    return "absent"
