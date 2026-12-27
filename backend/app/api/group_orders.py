"""Bonus feature API: Shared-link group orders."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.database import get_db
from app.models.tables import User
from app.schemas.commerce import GroupOrderAddItemRequest, GroupOrderCreateRequest
from app.services import group_orders
from app.services.commerce import CommerceError
from app.simulator.order_simulator import event_broker

router = APIRouter(prefix="/api/groups", tags=["Group Orders"])


def _err(exc: CommerceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})


@router.post("")
def create_group(
    payload: GroupOrderCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return group_orders.create_group_order(db, user, payload.restaurant_id, payload.title)
    except CommerceError as exc:
        raise _err(exc)


@router.get("/{share_code}")
def get_group(share_code: str, db: Session = Depends(get_db)):
    try:
        return group_orders.get_group_order(db, share_code)
    except CommerceError as exc:
        raise _err(exc)


@router.post("/{share_code}/items")
def add_item_to_group(
    share_code: str,
    payload: GroupOrderAddItemRequest,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        return group_orders.add_group_item(
            db,
            share_code=share_code,
            participant_name=payload.participant_name,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            user=user,
        )
    except CommerceError as exc:
        raise _err(exc)


@router.post("/{share_code}/checkout")
def import_group_to_cart(
    share_code: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = group_orders.import_group_to_host_cart(db, share_code, user)
        event_broker.publish(user.id, "cart_update", cart)
        return cart
    except CommerceError as exc:
        raise _err(exc)
