"""Data models for stored standard-contract templates."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from pydantic import BaseModel


class TemplateClauseRecord(BaseModel):
    heading: str | None = None
    text: str


class TemplateSummary(BaseModel):
    id: str
    name: str
    contract_type: str
    filename: str
    created_at: str
    clause_count: int
    embedded: bool
    company_id: int | None = None
    is_builtin: bool = False


@dataclass
class LoadedTemplate:
    id: str
    name: str
    contract_type: str
    filename: str
    created_at: str
    company_id: int | None = None
    is_builtin: bool = False
    clauses: list[TemplateClauseRecord] = field(default_factory=list)
    matrix: np.ndarray | None = None
    centroid: np.ndarray | None = None

    @property
    def embedded(self) -> bool:
        return self.matrix is not None and self.centroid is not None

    def summary(self) -> TemplateSummary:
        return TemplateSummary(
            id=self.id,
            name=self.name,
            contract_type=self.contract_type,
            filename=self.filename,
            created_at=self.created_at,
            clause_count=len(self.clauses),
            embedded=self.embedded,
            company_id=self.company_id,
            is_builtin=self.is_builtin,
        )
