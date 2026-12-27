"""Authentication, profile, address, and preference memory endpoints (M1, G2)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.auth.security import create_access_token, hash_password, verify_password
from app.config import CITY_CENTERS, CITY_DEFAULT_ADDRESSES
from app.database import get_db
from app.models.tables import Address, OrderConfirmation, User, UserProfile
from app.schemas.auth import (
    AddressCreateRequest,
    AddressResponse,
    AuthResponse,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.commerce import get_default_address, get_or_create_profile
from app.services.preferences import get_preference_summary

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


def serialize_user(db: Session, user: User) -> UserResponse:
    prof = get_or_create_profile(db, user)
    addrs = (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.asc())
        .all()
    )
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_eval_user=bool(user.is_eval_user),
        profile=ProfileResponse(
            diet=prof.diet,
            allergens=list(prof.allergens or []),
            default_budget=float(prof.default_budget),
            city=prof.city,
            phone=prof.phone,
        ),
        addresses=[AddressResponse.model_validate(a) for a in addrs],
    )


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    city = payload.city.strip()
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_eval_user=False,
    )
    db.add(user)
    db.flush()

    prof = UserProfile(
        user_id=user.id,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
        city=city,
    )
    db.add(prof)
    lat, lng = CITY_CENTERS.get(city, CITY_CENTERS["Bengaluru"])
    addr = Address(
        user_id=user.id,
        label="Home",
        line1=payload.address_line1 or CITY_DEFAULT_ADDRESSES.get(city, f"Central {city}"),
        city=city,
        pincode=payload.pincode,
        lat=lat,
        lng=lng,
        is_default=True,
    )
    db.add(addr)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return AuthResponse(access_token=token, user=serialize_user(db, user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    token = create_access_token(user)
    return AuthResponse(access_token=token, user=serialize_user(db, user))


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Revoke all existing JWTs for this user by incrementing token_version."""
    user.token_version += 1
    db.commit()
    return {"ok": True, "message": "Logged out and active tokens revoked."}


@router.get("/auth/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_user(db, user)


@router.get("/profile", response_model=UserResponse)
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_user(db, user)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof = get_or_create_profile(db, user)
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.diet is not None:
        prof.diet = payload.diet
    if payload.allergens is not None:
        prof.allergens = payload.allergens
    if payload.default_budget is not None:
        prof.default_budget = payload.default_budget
    if payload.city is not None:
        prof.city = payload.city.strip()
        get_default_address(db, user, prof)
    if payload.phone is not None:
        prof.phone = payload.phone.strip() or None
    # Invalidate any pending unused confirmations whenever safety/budget profile changes
    if any(x is not None for x in (payload.diet, payload.allergens, payload.default_budget, payload.city)):
        db.query(OrderConfirmation).filter(
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.is_used.is_(False),
            OrderConfirmation.is_invalidated.is_(False),
        ).update({"is_invalidated": True}, synchronize_session=False)
    db.commit()
    return serialize_user(db, user)


@router.get("/addresses", response_model=list[AddressResponse])
def list_addresses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    addrs = (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.asc())
        .all()
    )
    return [AddressResponse.model_validate(a) for a in addrs]


@router.post("/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_default:
        db.query(Address).filter(Address.user_id == user.id).update({"is_default": False})
    city = payload.city.strip()
    default_lat, default_lng = CITY_CENTERS.get(city, CITY_CENTERS["Bengaluru"])
    addr = Address(
        user_id=user.id,
        label=payload.label.strip(),
        line1=payload.line1.strip(),
        city=city,
        pincode=payload.pincode.strip(),
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        is_default=payload.is_default,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return AddressResponse.model_validate(addr)


@router.get("/preferences")
def my_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_preference_summary(db, user.id)
