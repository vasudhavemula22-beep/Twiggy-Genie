"""Bonus feature: Shared-link group orders with isolated participant contributions."""

import secrets
from sqlalchemy.orm import Session, joinedload

from app.guardrails.validator import validate_restaurant_open
from app.models.tables import Dish, GroupOrder, GroupOrderItem, Restaurant, User
from app.services.commerce import CommerceError, add_to_cart


def create_group_order(db: Session, host: User, restaurant_id: str, title: str) -> dict:
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    err = validate_restaurant_open(rest)
    if err:
        raise CommerceError(err.code, err.message, status_code=400)
    share_code = secrets.token_urlsafe(6).replace("-", "").replace("_", "").upper()[:8]
    grp = GroupOrder(
        share_code=share_code,
        host_user_id=host.id,
        restaurant_id=rest.id,
        title=title.strip() or f"{rest.name} Group Order",
        status="OPEN",
    )
    db.add(grp)
    db.commit()
    return get_group_order(db, share_code)


def get_group_order(db: Session, share_code: str) -> dict:
    grp = (
        db.query(GroupOrder)
        .options(joinedload(GroupOrder.restaurant), joinedload(GroupOrder.items).joinedload(GroupOrderItem.dish))
        .filter(GroupOrder.share_code == share_code.strip().upper())
        .first()
    )
    if grp is None:
        raise CommerceError("GROUP_NOT_FOUND", "Group order link not found.", status_code=404)

    by_participant: dict[str, list[dict]] = {}
    grand_total = 0.0
    for item in grp.items:
        line_total = round(float(item.dish.price) * item.quantity, 2)
        grand_total += line_total
        entry = {
            "id": item.id,
            "dish_id": item.dish_id,
            "dish_name": item.dish.name,
            "veg_type": item.dish.veg_type,
            "unit_price": round(float(item.dish.price), 2),
            "quantity": item.quantity,
            "line_total": line_total,
            "participant_name": item.participant_name,
        }
        by_participant.setdefault(item.participant_name, []).append(entry)

    return {
        "id": grp.id,
        "share_code": grp.share_code,
        "title": grp.title,
        "status": grp.status,
        "restaurant_id": grp.restaurant_id,
        "restaurant_name": grp.restaurant.name,
        "restaurant_city": grp.restaurant.city,
        "host_user_id": grp.host_user_id,
        "total_items": sum(i.quantity for i in grp.items),
        "subtotal": round(grand_total, 2),
        "participants": [
            {
                "name": name,
                "items": pitems,
                "participant_total": round(sum(x["line_total"] for x in pitems), 2),
            }
            for name, pitems in by_participant.items()
        ],
    }


def add_group_item(
    db: Session,
    share_code: str,
    participant_name: str,
    dish_id: str,
    quantity: int,
    user: User | None = None,
) -> dict:
    grp = db.query(GroupOrder).filter(GroupOrder.share_code == share_code.strip().upper()).first()
    if grp is None:
        raise CommerceError("GROUP_NOT_FOUND", "Group order link not found.", status_code=404)
    if grp.status != "OPEN":
        raise CommerceError("GROUP_CLOSED", "This group order is no longer accepting items.", status_code=409)

    rest = db.get(Restaurant, grp.restaurant_id)
    err = validate_restaurant_open(rest)
    if err:
        raise CommerceError(err.code, err.message, status_code=400)

    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None or dish.restaurant_id != grp.restaurant_id:
        raise CommerceError("DISH_NOT_IN_RESTAURANT", "Dish must belong to the group order's restaurant.", status_code=400)

    item = GroupOrderItem(
        group_id=grp.id,
        participant_name=participant_name.strip()[:80],
        added_by_user_id=user.id if user else None,
        dish_id=dish.id,
        quantity=max(1, min(int(quantity), 20)),
    )
    db.add(item)
    db.commit()
    return get_group_order(db, share_code)


def import_group_to_host_cart(db: Session, share_code: str, host: User) -> dict:
    """Import group items into the host's cart, still enforcing the host's safety guardrails."""
    grp = (
        db.query(GroupOrder)
        .options(joinedload(GroupOrder.items))
        .filter(GroupOrder.share_code == share_code.strip().upper())
        .first()
    )
    if grp is None:
        raise CommerceError("GROUP_NOT_FOUND", "Group order link not found.", status_code=404)
    if grp.host_user_id != host.id:
        raise CommerceError("FORBIDDEN", "Only the host can move this group order into checkout.", status_code=403)
    if not grp.items:
        raise CommerceError("GROUP_EMPTY", "No items in this group order yet.", status_code=400)

    cart = None
    first = True
    for item in grp.items:
        cart = add_to_cart(
            db,
            host,
            dish_id=item.dish_id,
            quantity=item.quantity,
            replace_cart_if_different_restaurant=first,
        )
        first = False
    grp.status = "LOCKED"
    db.commit()
    return cart  # type: ignore[return-value]
