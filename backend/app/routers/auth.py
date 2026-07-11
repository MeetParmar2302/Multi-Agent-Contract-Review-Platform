"""Signup / login. Each new company gets a fresh blank policy template."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import create_access_token, hash_password, verify_password
from ..core.templates import blank_template
from ..db import get_db
from ..models import Company, PolicyTemplate, User
from ..schemas import LoginRequest, SignupRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "company"
    return base


@router.post("/signup", response_model=TokenResponse)
def signup(req: SignupRequest, db: Session = Depends(get_db)) -> TokenResponse:
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    slug = _slugify(req.company_name)
    # ensure unique slug
    n, candidate = 1, slug
    while db.query(Company).filter(Company.slug == candidate).first():
        n += 1
        candidate = f"{slug}-{n}"

    company = Company(name=req.company_name, slug=candidate)
    db.add(company)
    db.flush()

    # A brand-new company must fill its template from scratch.
    template = PolicyTemplate(company_id=company.id, sections=blank_template(), status="draft")
    db.add(template)

    user = User(company_id=company.id, email=req.email, hashed_password=hash_password(req.password))
    db.add(user)
    db.commit()

    return TokenResponse(
        access_token=create_access_token(user),
        company_name=company.name,
        company_id=company.id,
        template_status=template.status,
    )


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.query(User).filter(User.email == req.email).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    company = db.get(Company, user.company_id)
    template = company.template
    return TokenResponse(
        access_token=create_access_token(user),
        company_name=company.name,
        company_id=company.id,
        template_status=template.status if template else "draft",
    )
