"""User preference memory derived from past orders (G2)."""

from sqlalchemy.orm import Session

from app.models.tables import Order, Restaurant, UserPreference


def record_order_preferences(db: Session, order: Order) -> None:
    """Update aggregated cuisine, restaurant, and dish frequencies after placing an order."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == order.user_id).first()
    if pref is None:
        pref = UserPreference(
            user_id=order.user_id,
            favorite_cuisines={},
            favorite_restaurants={},
            favorite_dishes={},
        )
        db.add(pref)

    rest = db.get(Restaurant, order.restaurant_id)
    fav_cuisines = dict(pref.favorite_cuisines or {})
    fav_rests = dict(pref.favorite_restaurants or {})
    fav_dishes = dict(pref.favorite_dishes or {})

    if rest:
        fav_cuisines[rest.cuisine] = int(fav_cuisines.get(rest.cuisine, 0)) + 1
    r_key = f"{order.restaurant_id}|{order.restaurant_name}"
    fav_rests[r_key] = int(fav_rests.get(r_key, 0)) + 1

    for item in order.items:
        d_key = f"{item.dish_id}|{item.dish_name}|{order.restaurant_id}"
        fav_dishes[d_key] = int(fav_dishes.get(d_key, 0)) + int(item.quantity)

    pref.favorite_cuisines = fav_cuisines
    pref.favorite_restaurants = fav_rests
    pref.favorite_dishes = fav_dishes

    if fav_dishes and fav_rests:
        top_rest = max(fav_rests.items(), key=lambda x: x[1])[0].split("|", 1)[1]
        top_dish = max(fav_dishes.items(), key=lambda x: x[1])[0].split("|")[1]
        pref.usual_order_summary = f"Your usual: {top_dish} from {top_rest}"
    db.flush()


def get_preference_summary(db: Session, user_id: str) -> dict:
    """Return a user's top favorite restaurants, cuisines, and dishes."""
    pref = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if pref is None:
        return {
            "has_history": False,
            "usual_order_summary": None,
            "top_restaurants": [],
            "top_cuisines": [],
            "top_dishes": [],
        }

    top_rests = sorted((pref.favorite_restaurants or {}).items(), key=lambda x: -x[1])[:5]
    top_cuisines = sorted((pref.favorite_cuisines or {}).items(), key=lambda x: -x[1])[:5]
    top_dishes = sorted((pref.favorite_dishes or {}).items(), key=lambda x: -x[1])[:5]
    return {
        "has_history": bool(top_rests or top_dishes),
        "usual_order_summary": pref.usual_order_summary,
        "top_restaurants": [
            {"restaurant_id": k.split("|", 1)[0], "name": k.split("|", 1)[1], "count": v}
            for k, v in top_rests
        ],
        "top_cuisines": [{"cuisine": k, "count": v} for k, v in top_cuisines],
        "top_dishes": [
            {
                "dish_id": k.split("|")[0],
                "name": k.split("|")[1],
                "restaurant_id": k.split("|")[2] if len(k.split("|")) > 2 else "",
                "count": v,
            }
            for k, v in top_dishes
        ],
    }
