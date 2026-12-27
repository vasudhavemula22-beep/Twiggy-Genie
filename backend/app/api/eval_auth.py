"""Required automated assessment contract: POST /api/eval/token."""

import secrets

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password
from app.config import CITY_CENTERS, CITY_DEFAULT_ADDRESSES
from app.database import get_db
from app.models.tables import Address, User, UserProfile
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/api/eval", tags=["Eval Contract"])


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)) -> EvalTokenResponse:
    """Create a fresh isolated evaluation user with the requested profile and return a Bearer token.

    Accepts:
        {"diet": "veg" | "jain" | "eggetarian" | "nonveg", "allergens": [...], "city": "...", "budget": 500}
    Returns:
        {"token": "<jwt-usable-on-rest-and-mcp>"}
    """
    uid_suffix = secrets.token_hex(6)
    city = payload.city.strip()
    user = User(
        email=f"eval_{uid_suffix}@eval.twiggy.local",
        full_name=f"Eval User {uid_suffix}",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        is_eval_user=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=float(payload.budget),
        city=city,
    )
    db.add(profile)

    lat, lng = CITY_CENTERS.get(city, CITY_CENTERS["Bengaluru"])
    addr = Address(
        user_id=user.id,
        label="Eval Home",
        line1=CITY_DEFAULT_ADDRESSES.get(city, f"Central {city}"),
        city=city,
        pincode="560001",
        lat=lat,
        lng=lng,
        is_default=True,
    )
    db.add(addr)
    db.commit()
    db.refresh(user)

    token = create_access_token(user, expires_minutes=60 * 24)
    return EvalTokenResponse(token=token)
