"""Pydantic schemas for Commerce REST API endpoints."""

from pydantic import BaseModel, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=2, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class PreviewOrderRequest(BaseModel):
    address_id: str | None = None


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=4, max_length=128)
    confirm_high_value: bool = False


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="Cancelled by user", max_length=250)


class GroupOrderCreateRequest(BaseModel):
    restaurant_id: str = Field(min_length=2, max_length=16)
    title: str = Field(default="Team Order", min_length=1, max_length=120)


class GroupOrderAddItemRequest(BaseModel):
    participant_name: str = Field(min_length=1, max_length=80)
    dish_id: str = Field(min_length=2, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)
