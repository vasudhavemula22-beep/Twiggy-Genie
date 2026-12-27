"""Pydantic schemas for authentication, user profiles, addresses, and eval token contract."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.guardrails.allergens import normalize_allergens
from app.guardrails.diet import SUPPORTED_DIETS, normalize_diet


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: float = Field(default=500.0, gt=0, le=100000)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    address_line1: str | None = None
    pincode: str = "560001"

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        norm = normalize_diet(v)
        if norm not in SUPPORTED_DIETS:
            raise ValueError("diet must be one of: veg, jain, eggetarian, nonveg")
        return norm

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergens(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: float | None = Field(default=None, gt=0, le=100000)
    city: str | None = Field(default=None, min_length=2, max_length=64)
    phone: str | None = Field(default=None, max_length=32)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str | None) -> str | None:
        if v is None:
            return None
        norm = normalize_diet(v)
        if norm not in SUPPORTED_DIETS:
            raise ValueError("diet must be one of: veg, jain, eggetarian, nonveg")
        return norm

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str] | None) -> list[str] | None:
        return normalize_allergens(v) if v is not None else None


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", min_length=1, max_length=40)
    line1: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=64)
    pincode: str = Field(default="560001", min_length=3, max_length=16)
    lat: float | None = None
    lng: float | None = None
    is_default: bool = True


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    label: str
    line1: str
    city: str
    pincode: str
    lat: float
    lng: float
    is_default: bool


class ProfileResponse(BaseModel):
    diet: str
    allergens: list[str]
    default_budget: float
    city: str
    phone: str | None = None


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    is_eval_user: bool
    profile: ProfileResponse
    addresses: list[AddressResponse] = Field(default_factory=list)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class EvalTokenRequest(BaseModel):
    """Required automated test contract: POST /api/eval/token."""
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    budget: float = Field(default=500.0, gt=0, le=100000)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        norm = normalize_diet(v)
        if norm not in SUPPORTED_DIETS:
            raise ValueError("diet must be one of: veg, jain, eggetarian, nonveg")
        return norm

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergens(v)


class EvalTokenResponse(BaseModel):
    token: str
