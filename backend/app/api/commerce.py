"""Twiggy Commerce REST API endpoints (M2)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.database import get_db
from app.models.tables import Order, Restaurant, User
from app.schemas.commerce import (
    AddToCartRequest,
    CancelOrderRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
    UpdateCartItemRequest,
)
from app.services import commerce
from app.services.commerce import CommerceError
from app.simulator.order_simulator import advance_order_once, event_broker

router = APIRouter(prefix="/api", tags=["Commerce"])


def _handle_error(exc: CommerceError) -> HTTPException:
    return HTTPException(
        status_code=exc.status_code,
        detail={"code": exc.code, "message": exc.message, **exc.details},
    )


@router.get("/meta/cities")
def list_cities(db: Session = Depends(get_db)):
    rows = db.query(Restaurant.city).distinct().order_by(Restaurant.city.asc()).all()
    cuisines = db.query(Restaurant.cuisine).distinct().order_by(Restaurant.cuisine.asc()).all()
    return {
        "cities": [r[0] for r in rows],
        "cuisines": [c[0] for c in cuisines],
    }


@router.get("/restaurants")
def list_restaurants(
    query: str | None = Query(default=None),
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    max_price: float | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, gt=0, le=180),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    only_open: bool = Query(default=False),
    limit: int = Query(default=40, ge=1, le=120),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    results = commerce.search_restaurants(
        db=db,
        user=user,
        query=query,
        city=city,
        cuisine=cuisine,
        diet=diet,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice=min_spice,
        only_open=only_open,
        limit=limit,
        sanitize_description=True,
    )
    return {"count": len(results), "restaurants": results}


@router.get("/restaurants/{restaurant_id}")
def get_restaurant_detail(
    restaurant_id: str,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.get_menu(db=db, restaurant_id=restaurant_id, user=user, sanitize_description=True)
    except CommerceError as exc:
        raise _handle_error(exc)


@router.get("/restaurants/{restaurant_id}/menu")
def get_restaurant_menu(
    restaurant_id: str,
    query: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    max_price: float | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    exclude_allergens: str | None = Query(default=None, description="Comma-separated allergens to exclude."),
    only_safe: bool = Query(default=False),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    al_list = [a.strip() for a in exclude_allergens.split(",") if a.strip()] if exclude_allergens else None
    try:
        return commerce.get_menu(
            db=db,
            restaurant_id=restaurant_id,
            user=user,
            query=query,
            diet=diet,
            jain_only=jain_only,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            exclude_allergens=al_list,
            only_safe_for_user=only_safe,
            sanitize_description=True,
        )
    except CommerceError as exc:
        raise _handle_error(exc)


@router.get("/dishes/search")
def search_all_dishes(
    query: str | None = Query(default=None),
    city: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    jain_only: bool = Query(default=False),
    max_price: float | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    exclude_allergens: str | None = Query(default=None),
    only_open: bool = Query(default=True),
    limit: int = Query(default=30, ge=1, le=100),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    al_list = [a.strip() for a in exclude_allergens.split(",") if a.strip()] if exclude_allergens else None
    dishes = commerce.search_dishes(
        db=db,
        user=user,
        query=query,
        city=city,
        diet=diet,
        jain_only=jain_only,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        exclude_allergens=al_list,
        only_open=only_open,
        limit=limit,
    )
    return {"count": len(dishes), "dishes": dishes}


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

@router.get("/cart")
def view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.build_cart_response(db, user)


@router.post("/cart/items")
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = commerce.add_to_cart(
            db,
            user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_cart_if_different_restaurant=payload.replace_cart,
        )
        event_broker.publish(user.id, "cart_update", cart)
        return cart
    except CommerceError as exc:
        raise _handle_error(exc)


@router.put("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = commerce.update_cart_item(db, user, dish_id=dish_id, quantity=payload.quantity)
        event_broker.publish(user.id, "cart_update", cart)
        return cart
    except CommerceError as exc:
        raise _handle_error(exc)


@router.delete("/cart/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        cart = commerce.remove_from_cart(db, user, dish_id=dish_id)
        event_broker.publish(user.id, "cart_update", cart)
        return cart
    except CommerceError as exc:
        raise _handle_error(exc)


@router.delete("/cart")
def clear_user_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = commerce.clear_cart(db, user)
    event_broker.publish(user.id, "cart_update", cart)
    return cart


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

@router.post("/orders/preview")
def preview_user_order(
    payload: PreviewOrderRequest = PreviewOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.preview_order(db, user, address_id=payload.address_id)
    except CommerceError as exc:
        raise _handle_error(exc)


@router.post("/orders/place")
def place_user_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = commerce.place_order(
            db,
            user,
            confirmation_id=payload.confirmation_id,
            confirm_high_value=payload.confirm_high_value,
        )
        event_broker.publish(user.id, "order_update", order)
        event_broker.publish(user.id, "cart_update", commerce.build_cart_response(db, user))
        return order
    except CommerceError as exc:
        raise _handle_error(exc)


@router.get("/orders")
def list_user_orders(
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = commerce.list_orders(db, user, limit=limit)
    return {"count": len(orders), "orders": orders}


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return commerce.track_order(db, user, order_id=order_id)
    except CommerceError as exc:
        raise _handle_error(exc)


@router.post("/orders/{order_id}/cancel")
def cancel_user_order(
    order_id: str,
    payload: CancelOrderRequest = CancelOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = commerce.cancel_order(db, user, order_id=order_id, reason=payload.reason)
        event_broker.publish(user.id, "order_update", order)
        return order
    except CommerceError as exc:
        raise _handle_error(exc)


@router.post("/orders/{order_id}/simulate-next")
def simulate_next_status(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Demo/testing helper to manually advance the authenticated user's own order by one step."""
    order = db.query(Order).filter(Order.id == order_id.strip().upper(), Order.user_id == user.id).first()
    if order is None:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND", "message": "Order not found."})
    updated = advance_order_once(db, order)
    if updated is None:
        return commerce.serialize_order(db, order)
    return updated
