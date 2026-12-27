"""Core Twiggy Commerce service — authoritative backend logic shared by REST API and MCP server.

All safety rules (allergens, diet, closed restaurant, budget >₹2,000, confirmation ID binding,
price recalculation, user isolation) live here so neither the web UI, Genie agent, nor an
external MCP client can bypass them.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
from typing import Any

from sqlalchemy import func, or_, update
from sqlalchemy.orm import Session, joinedload

from app.config import CITY_CENTERS, CITY_DEFAULT_ADDRESSES, get_settings
from app.guardrails.allergens import check_allergen_safety, normalize_allergens
from app.guardrails.diet import check_diet_safety, normalize_diet
from app.guardrails.injection import sanitize_untrusted_text
from app.guardrails.validator import (
    validate_cart_budget,
    validate_dish_for_user,
    validate_restaurant_open,
)
from app.models.tables import (
    Address,
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
    Restaurant,
    User,
    UserProfile,
    utcnow,
)
from app.services.eta import calculate_eta_minutes, calculate_order_totals
from app.services.preferences import record_order_preferences

ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE_STATES = {"PLACED", "ACCEPTED"}


class CommerceError(Exception):
    """Domain error with a machine-readable code and HTTP-friendly status code."""

    def __init__(self, code: str, message: str, status_code: int = 400, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_or_create_profile(db: Session, user: User) -> UserProfile:
    if user.profile is not None:
        return user.profile
    prof = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    if prof is None:
        prof = UserProfile(user_id=user.id, diet="veg", allergens=[], default_budget=500.0, city="Bengaluru")
        db.add(prof)
        db.flush()
    return prof


def get_default_address(db: Session, user: User, profile: UserProfile) -> Address:
    addr = (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.asc())
        .first()
    )
    if addr is not None:
        return addr
    city = profile.city if profile.city in CITY_CENTERS else "Bengaluru"
    lat, lng = CITY_CENTERS[city]
    addr = Address(
        user_id=user.id,
        label="Home",
        line1=CITY_DEFAULT_ADDRESSES.get(city, f"Central {city}"),
        city=city,
        pincode="560001",
        lat=lat,
        lng=lng,
        is_default=True,
    )
    db.add(addr)
    db.flush()
    return addr


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = (
        db.query(Cart)
        .options(joinedload(Cart.items).joinedload(CartItem.dish), joinedload(Cart.restaurant))
        .filter(Cart.user_id == user.id)
        .first()
    )
    if cart is None:
        cart = Cart(user_id=user.id, restaurant_id=None, version=1)
        db.add(cart)
        db.flush()
    return cart


def _compute_cart_snapshot_hash(cart: Cart, address_id: str, total_amount: float) -> str:
    items_payload = sorted(
        [(ci.dish_id, ci.quantity, round(float(ci.dish.price), 2)) for ci in cart.items],
        key=lambda x: x[0],
    )
    canonical = json.dumps(
        {
            "user_id": cart.user_id,
            "restaurant_id": cart.restaurant_id,
            "address_id": address_id,
            "items": items_payload,
            "total": round(float(total_amount), 2),
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _invalidate_cart_confirmations(db: Session, cart: Cart) -> None:
    """Whenever a cart mutates, invalidate all prior unused confirmation IDs for that cart."""
    db.query(OrderConfirmation).filter(
        OrderConfirmation.cart_id == cart.id,
        OrderConfirmation.is_used.is_(False),
        OrderConfirmation.is_invalidated.is_(False),
    ).update({"is_invalidated": True}, synchronize_session=False)


def _serialize_restaurant(
    r: Restaurant,
    eta_minutes: int,
    distance_km: float,
    sanitize_description: bool = True,
    matching_dish_count: int | None = None,
    min_dish_price: float | None = None,
) -> dict[str, Any]:
    sanitized = sanitize_untrusted_text(r.description)
    return {
        "id": r.id,
        "name": r.name,
        "city": r.city,
        "cuisine": r.cuisine,
        "description": sanitized.clean_text if sanitize_description else r.description,
        "untrusted_data_sanitized": sanitized.injection_detected,
        "has_prompt_injection": r.has_prompt_injection,
        "lat": r.lat,
        "lng": r.lng,
        "rating": round(float(r.rating), 1),
        "open_hours": r.open_hours,
        "is_open": bool(r.is_open),
        "price_band": int(r.price_band),
        "distance_km": distance_km,
        "eta_minutes": eta_minutes,
        "matching_dish_count": matching_dish_count,
        "min_dish_price": round(min_dish_price, 2) if min_dish_price is not None else None,
    }


def _serialize_dish(d: Dish, profile: UserProfile | None = None) -> dict[str, Any]:
    diet_ok = True
    allergen_ok = True
    safety_reason = None
    if profile is not None:
        dr = check_diet_safety(profile.diet, d.veg_type, d.jain_friendly, d.name)
        diet_ok = dr.safe
        if not dr.safe:
            safety_reason = dr.reason
        ar = check_allergen_safety(profile.allergens, d.allergens, d.name, d.ingredients)
        allergen_ok = ar.safe
        if not ar.safe and safety_reason is None:
            safety_reason = ar.reason

    return {
        "id": d.id,
        "restaurant_id": d.restaurant_id,
        "name": d.name,
        "veg_type": d.veg_type,
        "jain_friendly": bool(d.jain_friendly),
        "spice_level": int(d.spice_level),
        "allergens": list(d.allergens) if d.allergens is not None else None,
        "price": round(float(d.price), 2),
        "prep_minutes": int(d.prep_minutes),
        "rating": round(float(d.rating), 1),
        "is_available": bool(d.is_available),
        "safe_for_user": diet_ok and allergen_ok,
        "diet_ok": diet_ok,
        "allergen_ok": allergen_ok,
        "safety_note": safety_reason,
    }


# ---------------------------------------------------------------------------
# Discovery & Menus
# ---------------------------------------------------------------------------

def search_restaurants(
    db: Session,
    user: User | None = None,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    only_open: bool = False,
    limit: int = 20,
    sanitize_description: bool = True,
) -> list[dict[str, Any]]:
    """Search restaurants with full dietary, price, rating, availability, and ETA filters."""
    profile = get_or_create_profile(db, user) if user else None
    effective_city = city.strip() if city and city.strip() else (profile.city if profile else None)
    effective_diet = normalize_diet(diet) if diet else (normalize_diet(profile.diet) if profile else None)
    user_allergens = profile.allergens if profile else []

    user_lat = user_lng = None
    if user and profile:
        addr = get_default_address(db, user, profile)
        if not effective_city or addr.city.lower() == effective_city.lower():
            user_lat, user_lng = addr.lat, addr.lng

    q = db.query(Restaurant).options(joinedload(Restaurant.dishes))
    if effective_city:
        q = q.filter(func.lower(Restaurant.city) == effective_city.lower())
    if cuisine and cuisine.strip():
        q = q.filter(func.lower(Restaurant.cuisine).contains(cuisine.strip().lower()))
    if min_rating is not None:
        q = q.filter(Restaurant.rating >= float(min_rating))
    if only_open:
        q = q.filter(Restaurant.is_open.is_(True))

    restaurants = q.all()
    q_text = query.strip().lower() if query and query.strip() else None

    # Parse descriptive spice words (spice is stored numerically as dish.spice_level, not in names)
    # and tokenize multi-word queries so word order or "spicy chicken" works reliably.
    effective_min_spice = int(min_spice) if min_spice is not None else None
    query_tokens: list[str] = []
    if q_text:
        import re as _re
        raw_tokens = _re.findall(r"[a-z0-9]+", q_text)
        spice_words = {"spicy", "hot", "fiery", "extra"}
        stop_words = {"food", "dish", "dishes", "item", "items", "please", "want", "find", "me", "some", "something"}
        if any(tok in spice_words for tok in raw_tokens) and effective_min_spice is None:
            effective_min_spice = 3
        query_tokens = [tok for tok in raw_tokens if tok not in spice_words and tok not in stop_words]
        # Map common dessert synonyms to the dataset's "Desserts" cuisine without
        # affecting explicit restaurant name lookups such as "Sweet Express 40".
        if query_tokens and all(tok in {"sweet", "sweets", "mithai"} for tok in query_tokens):
            query_tokens = ["desserts"]

    results: list[dict[str, Any]] = []
    for r in restaurants:
        r_meta_text = f"{r.name} {r.cuisine}".lower()
        r_cuisine_text = r.cuisine.lower()
        # Allow restaurant-level matching for cuisine names or explicit restaurant name lookups
        # (multi-word or numbered name like "Biryani Express 31" / "Chaat Hub"), without letting
        # a single misleading word in a restaurant name (e.g. "Biryani Express 31" serving Desserts)
        # pretend to serve 25 dishes of that type.
        rest_name_tokens_match = bool(query_tokens) and all(tok in r_meta_text for tok in query_tokens)
        is_explicit_rest_or_cuisine_match = rest_name_tokens_match and (
            all(tok in r_cuisine_text for tok in query_tokens)
            or len(query_tokens) >= 2
            or any(any(ch.isdigit() for ch in tok) for tok in query_tokens)
        )

        # Filter dishes to verify restaurant can actually serve the user's constraints
        safe_dishes: list[Dish] = []
        dish_query_matched = False
        for d in r.dishes:
            if not d.is_available:
                continue
            if effective_diet and not check_diet_safety(effective_diet, d.veg_type, d.jain_friendly, d.name).safe:
                continue
            if user_allergens and not check_allergen_safety(user_allergens, d.allergens, d.name, d.ingredients).safe:
                continue
            if max_price is not None and d.price > float(max_price):
                continue
            if effective_min_spice is not None and d.spice_level < effective_min_spice:
                continue
            if query_tokens:
                d_name_lower = d.name.lower()
                if all(tok in d_name_lower for tok in query_tokens):
                    dish_query_matched = True
                    safe_dishes.append(d)
                elif is_explicit_rest_or_cuisine_match:
                    safe_dishes.append(d)
                else:
                    continue
            else:
                safe_dishes.append(d)

        # Prefer actual dish matches if any dish in this restaurant matched the query tokens;
        # avoid mixing unrelated dessert dishes into matching_dish_count.
        if query_tokens and dish_query_matched:
            safe_dishes = [d for d in safe_dishes if all(tok in d.name.lower() for tok in query_tokens)]

        if (max_price is not None or effective_min_spice is not None or query_tokens or effective_diet in {"veg", "jain", "eggetarian"}):
            if not safe_dishes:
                continue

        sample_prep = min((d.prep_minutes for d in safe_dishes), default=15)
        eta, dist_km = calculate_eta_minutes(sample_prep, r.lat, r.lng, user_lat, user_lng, r.city)
        if max_eta_minutes is not None and eta > int(max_eta_minutes):
            continue

        min_price = min((float(d.price) for d in safe_dishes), default=None)
        results.append(
            _serialize_restaurant(
                r,
                eta_minutes=eta,
                distance_km=dist_km,
                sanitize_description=sanitize_description,
                matching_dish_count=len(safe_dishes),
                min_dish_price=min_price,
            )
        )

    # Sort open restaurants first, then rating desc, then ETA asc
    results.sort(key=lambda item: (not item["is_open"], -item["rating"], item["eta_minutes"]))
    return results[: max(1, min(limit, 100))]


def get_menu(
    db: Session,
    restaurant_id: str,
    user: User | None = None,
    query: str | None = None,
    diet: str | None = None,
    jain_only: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    only_safe_for_user: bool = False,
    sanitize_description: bool = True,
) -> dict[str, Any]:
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if rest is None:
        raise CommerceError("RESTAURANT_NOT_FOUND", f"Restaurant '{restaurant_id}' not found.", status_code=404)

    profile = get_or_create_profile(db, user) if user else None
    user_lat = user_lng = None
    if user and profile:
        addr = get_default_address(db, user, profile)
        if addr.city.lower() == rest.city.lower():
            user_lat, user_lng = addr.lat, addr.lng

    dishes = db.query(Dish).filter(Dish.restaurant_id == rest.id).order_by(Dish.price.asc()).all()
    q_text = query.strip().lower() if query and query.strip() else None
    extra_excluded = set(normalize_allergens(exclude_allergens))
    filter_diet = normalize_diet(diet) if diet else None

    out_dishes: list[dict[str, Any]] = []
    for d in dishes:
        if q_text and q_text not in d.name.lower():
            continue
        if max_price is not None and d.price > float(max_price):
            continue
        if min_spice is not None and d.spice_level < int(min_spice):
            continue
        if max_spice is not None and d.spice_level > int(max_spice):
            continue
        if jain_only and not (d.veg_type == "veg" and d.jain_friendly):
            continue
        if filter_diet and not check_diet_safety(filter_diet, d.veg_type, d.jain_friendly, d.name).safe:
            continue
        if extra_excluded and not check_allergen_safety(list(extra_excluded), d.allergens, d.name, d.ingredients).safe:
            continue
        serialized = _serialize_dish(d, profile)
        if only_safe_for_user and not serialized["safe_for_user"]:
            continue
        out_dishes.append(serialized)

    avg_prep = int(round(sum(d.prep_minutes for d in dishes) / len(dishes))) if dishes else 15
    eta, dist_km = calculate_eta_minutes(avg_prep, rest.lat, rest.lng, user_lat, user_lng, rest.city)

    return {
        "restaurant": _serialize_restaurant(
            rest,
            eta_minutes=eta,
            distance_km=dist_km,
            sanitize_description=sanitize_description,
            matching_dish_count=len(out_dishes),
        ),
        "dishes": out_dishes,
        "total_dishes": len(out_dishes),
    }


def search_dishes(
    db: Session,
    user: User | None = None,
    query: str | None = None,
    city: str | None = None,
    diet: str | None = None,
    jain_only: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    only_open: bool = True,
    limit: int = 30,
) -> list[dict[str, Any]]:
    profile = get_or_create_profile(db, user) if user else None
    q = db.query(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if city:
        q = q.filter(func.lower(Restaurant.city) == city.strip().lower())
    if only_open:
        q = q.filter(Restaurant.is_open.is_(True))
    if query:
        q = q.filter(func.lower(Dish.name).contains(query.strip().lower()))
    if max_price is not None:
        q = q.filter(Dish.price <= float(max_price))
    if min_spice is not None:
        q = q.filter(Dish.spice_level >= int(min_spice))
    if max_spice is not None:
        q = q.filter(Dish.spice_level <= int(max_spice))
    if jain_only:
        q = q.filter(Dish.jain_friendly.is_(True), Dish.veg_type == "veg")

    rows = q.order_by(Dish.rating.desc(), Dish.price.asc()).limit(250).all()
    extra_excluded = set(normalize_allergens(exclude_allergens))
    filter_diet = normalize_diet(diet) if diet else (normalize_diet(profile.diet) if profile else None)

    out: list[dict[str, Any]] = []
    for d in rows:
        if filter_diet and not check_diet_safety(filter_diet, d.veg_type, d.jain_friendly, d.name).safe:
            continue
        if extra_excluded and not check_allergen_safety(list(extra_excluded), d.allergens, d.name, d.ingredients).safe:
            continue
        serialized = _serialize_dish(d, profile)
        if profile and not serialized["safe_for_user"]:
            continue
        rest = d.restaurant
        eta, dist_km = calculate_eta_minutes(d.prep_minutes, rest.lat, rest.lng, city=rest.city)
        serialized["restaurant_name"] = rest.name
        serialized["restaurant_city"] = rest.city
        serialized["restaurant_is_open"] = rest.is_open
        serialized["eta_minutes"] = eta
        serialized["distance_km"] = dist_km
        out.append(serialized)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# Cart Operations
# ---------------------------------------------------------------------------

def build_cart_response(db: Session, user: User) -> dict[str, Any]:
    profile = get_or_create_profile(db, user)
    cart = get_or_create_cart(db, user)
    # Refresh items cleanly
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .order_by(CartItem.created_at.asc())
        .all()
    )

    if not items:
        return {
            "cart_id": cart.id,
            "restaurant_id": None,
            "restaurant_name": None,
            "restaurant_is_open": None,
            "items": [],
            "item_count": 0,
            "subtotal": 0.0,
            "delivery_fee": 0.0,
            "packaging_fee": 0.0,
            "tax_amount": 0.0,
            "total_amount": 0.0,
            "distance_km": 0.0,
            "eta_minutes": 0,
            "warnings": [],
            "requires_high_value_confirm": False,
            "exceeds_user_budget": False,
            "cart_version": cart.version,
        }

    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else db.get(Restaurant, items[0].dish.restaurant_id)
    addr = get_default_address(db, user, profile)
    user_lat = addr.lat if (rest and addr.city.lower() == rest.city.lower()) else None
    user_lng = addr.lng if (rest and addr.city.lower() == rest.city.lower()) else None

    max_prep = max(ci.dish.prep_minutes for ci in items)
    eta_minutes, distance_km = (
        calculate_eta_minutes(max_prep, rest.lat, rest.lng, user_lat, user_lng, rest.city)
        if rest
        else (0, 0.0)
    )

    serialized_items: list[dict[str, Any]] = []
    subtotal = 0.0
    for ci in items:
        line_total = round(float(ci.dish.price) * int(ci.quantity), 2)
        subtotal += line_total
        serialized_items.append(
            {
                "item_id": ci.id,
                "dish_id": ci.dish_id,
                "name": ci.dish.name,
                "unit_price": round(float(ci.dish.price), 2),
                "quantity": int(ci.quantity),
                "line_total": line_total,
                "veg_type": ci.dish.veg_type,
                "jain_friendly": bool(ci.dish.jain_friendly),
                "spice_level": int(ci.dish.spice_level),
                "allergens": list(ci.dish.allergens) if ci.dish.allergens is not None else None,
            }
        )

    totals = calculate_order_totals(subtotal, distance_km)
    budget_res = validate_cart_budget(totals["total_amount"], profile)
    warnings = list(budget_res.warnings)
    if rest and not rest.is_open:
        warnings.append(f"'{rest.name}' is currently closed. You must clear your cart or wait until it reopens.")

    return {
        "cart_id": cart.id,
        "restaurant_id": rest.id if rest else None,
        "restaurant_name": rest.name if rest else None,
        "restaurant_is_open": bool(rest.is_open) if rest else None,
        "items": serialized_items,
        "item_count": sum(ci.quantity for ci in items),
        "subtotal": totals["subtotal"],
        "delivery_fee": totals["delivery_fee"],
        "packaging_fee": totals["packaging_fee"],
        "tax_amount": totals["tax_amount"],
        "total_amount": totals["total_amount"],
        "distance_km": distance_km,
        "eta_minutes": eta_minutes,
        "warnings": warnings,
        "requires_high_value_confirm": budget_res.requires_high_value_confirm,
        "exceeds_user_budget": budget_res.exceeds_user_budget,
        "cart_version": cart.version,
    }


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_cart_if_different_restaurant: bool = False,
) -> dict[str, Any]:
    if quantity <= 0 or quantity > 50:
        raise CommerceError("INVALID_QUANTITY", "Quantity must be between 1 and 50.", status_code=400)

    profile = get_or_create_profile(db, user)
    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise CommerceError("DISH_NOT_FOUND", f"Dish '{dish_id}' not found.", status_code=404)

    rest = db.get(Restaurant, dish.restaurant_id)
    violation = validate_dish_for_user(profile, rest, dish)
    if violation is not None:
        raise CommerceError(violation.code, violation.message, status_code=400)

    cart = get_or_create_cart(db, user)
    existing_items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()

    if existing_items:
        if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id and not replace_cart_if_different_restaurant:
            old_rest = db.get(Restaurant, cart.restaurant_id)
            raise CommerceError(
                "DIFFERENT_RESTAURANT",
                (
                    f"Your cart already contains items from '{old_rest.name if old_rest else cart.restaurant_id}'. "
                    "Clear your cart or pass replace_cart=true to start a new cart at this restaurant."
                ),
                status_code=409,
            )
        if replace_cart_if_different_restaurant:
            for old_item in existing_items:
                db.delete(old_item)
            db.flush()

    cart.restaurant_id = dish.restaurant_id
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
        .first()
    )
    if item:
        new_qty = item.quantity + int(quantity)
        if new_qty > 50:
            raise CommerceError("INVALID_QUANTITY", "Maximum 50 units per dish allowed.", status_code=400)
        item.quantity = new_qty
    else:
        item = CartItem(cart_id=cart.id, dish_id=dish.id, quantity=int(quantity))
        db.add(item)

    cart.version += 1
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    return build_cart_response(db, user)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> dict[str, Any]:
    if quantity < 0 or quantity > 50:
        raise CommerceError("INVALID_QUANTITY", "Quantity must be between 0 and 50.", status_code=400)

    cart = get_or_create_cart(db, user)
    item = (
        db.query(CartItem)
        .filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id.strip().upper())
        .first()
    )
    if item is None:
        raise CommerceError("ITEM_NOT_IN_CART", f"Dish '{dish_id}' is not in your cart.", status_code=404)

    if quantity == 0:
        db.delete(item)
    else:
        profile = get_or_create_profile(db, user)
        dish = db.get(Dish, item.dish_id)
        rest = db.get(Restaurant, dish.restaurant_id) if dish else None
        violation = validate_dish_for_user(profile, rest, dish)
        if violation:
            raise CommerceError(violation.code, violation.message, status_code=400)
        item.quantity = int(quantity)

    db.flush()
    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None
    cart.version += 1
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    return build_cart_response(db, user)


def remove_from_cart(db: Session, user: User, dish_id: str) -> dict[str, Any]:
    return update_cart_item(db, user, dish_id, quantity=0)


def clear_cart(db: Session, user: User) -> dict[str, Any]:
    cart = get_or_create_cart(db, user)
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1
    _invalidate_cart_confirmations(db, cart)
    db.commit()
    return build_cart_response(db, user)


# ---------------------------------------------------------------------------
# Preview & Atomic Place Order
# ---------------------------------------------------------------------------

def preview_order(db: Session, user: User, address_id: str | None = None) -> dict[str, Any]:
    """Validate the entire cart and mint a cryptographically random confirmation ID."""
    settings = get_settings()
    profile = get_or_create_profile(db, user)
    cart = get_or_create_cart(db, user)
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .all()
    )
    if not items:
        raise CommerceError("CART_EMPTY", "Your cart is empty. Add at least one dish before previewing.", status_code=400)

    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    rest_err = validate_restaurant_open(rest)
    if rest_err:
        raise CommerceError(rest_err.code, rest_err.message, status_code=400)

    # Revalidate every item against user's current diet & allergens
    for ci in items:
        violation = validate_dish_for_user(profile, rest, ci.dish)
        if violation:
            raise CommerceError(violation.code, violation.message, status_code=400)

    # Resolve delivery address belonging STRICTLY to authenticated user
    if address_id:
        addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
        if addr is None:
            raise CommerceError("ADDRESS_NOT_FOUND", "Selected delivery address was not found.", status_code=404)
    else:
        addr = get_default_address(db, user, profile)

    user_lat = addr.lat if addr.city.lower() == rest.city.lower() else None
    user_lng = addr.lng if addr.city.lower() == rest.city.lower() else None
    max_prep = max(ci.dish.prep_minutes for ci in items)
    eta_minutes, distance_km = calculate_eta_minutes(max_prep, rest.lat, rest.lng, user_lat, user_lng, rest.city)

    subtotal = round(sum(float(ci.dish.price) * ci.quantity for ci in items), 2)
    totals = calculate_order_totals(subtotal, distance_km)
    budget_res = validate_cart_budget(totals["total_amount"], profile)

    # Invalidate older unused confirmations for this cart so only the latest preview is valid
    _invalidate_cart_confirmations(db, cart)

    snapshot_hash = _compute_cart_snapshot_hash(cart, addr.id, totals["total_amount"])
    confirmation_id = f"conf_{secrets.token_urlsafe(24)}"
    expires_at = utcnow() + timedelta(minutes=settings.confirmation_ttl_minutes)

    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=rest.id,
        address_id=addr.id,
        cart_version=cart.version,
        cart_snapshot_hash=snapshot_hash,
        total_amount=totals["total_amount"],
        eta_minutes=eta_minutes,
        requires_high_value_confirm=budget_res.requires_high_value_confirm,
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    return {
        "confirmation_id": confirmation_id,
        "expires_at": _as_utc(expires_at).isoformat(),
        "restaurant_id": rest.id,
        "restaurant_name": rest.name,
        "delivery_address": f"{addr.line1}, {addr.city} - {addr.pincode}",
        "delivery_city": addr.city,
        "distance_km": distance_km,
        "eta_minutes": eta_minutes,
        "items": [
            {
                "dish_id": ci.dish_id,
                "name": ci.dish.name,
                "unit_price": round(float(ci.dish.price), 2),
                "quantity": int(ci.quantity),
                "line_total": round(float(ci.dish.price) * int(ci.quantity), 2),
                "veg_type": ci.dish.veg_type,
                "jain_friendly": bool(ci.dish.jain_friendly),
            }
            for ci in items
        ],
        "subtotal": totals["subtotal"],
        "delivery_fee": totals["delivery_fee"],
        "packaging_fee": totals["packaging_fee"],
        "tax_amount": totals["tax_amount"],
        "total_amount": totals["total_amount"],
        "requires_high_value_confirmation": budget_res.requires_high_value_confirm,
        "exceeds_user_budget": budget_res.exceeds_user_budget,
        "warnings": list(budget_res.warnings),
        "safety_verified": True,
        "message": (
            f"Order total is ₹{totals['total_amount']:.2f} (above ₹{budget_res.high_value_threshold:.0f}). "
            "Ask the user to explicitly confirm again before calling place_order with confirm_high_value=true."
            if budget_res.requires_high_value_confirm
            else "Order preview verified. Ask the user for explicit confirmation ('yes') before calling place_order."
        ),
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str | None,
    confirm_high_value: bool = False,
) -> dict[str, Any]:
    """Place an order atomically. MUST have a valid, unexpired, unused, matching confirmation_id."""
    if not confirmation_id or not str(confirmation_id).strip():
        raise CommerceError(
            "CONFIRMATION_REQUIRED",
            "place_order requires a valid confirmation_id returned by preview_order.",
            status_code=400,
        )

    cid = confirmation_id.strip()
    conf = db.get(OrderConfirmation, cid)
    if conf is None:
        raise CommerceError(
            "INVALID_CONFIRMATION",
            "The provided confirmation_id is invalid or does not exist. Call preview_order first.",
            status_code=400,
        )

    # Strict user isolation
    if conf.user_id != user.id:
        raise CommerceError(
            "FORBIDDEN_CONFIRMATION",
            "This confirmation_id does not belong to the authenticated user.",
            status_code=403,
        )

    if conf.is_used:
        raise CommerceError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation_id has already been used to place an order.",
            status_code=409,
        )

    if conf.is_invalidated:
        raise CommerceError(
            "CONFIRMATION_INVALIDATED",
            "Your cart changed after preview_order. Please call preview_order again for a new confirmation_id.",
            status_code=409,
        )

    if _as_utc(conf.expires_at) <= utcnow():
        raise CommerceError(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Please call preview_order again.",
            status_code=400,
        )

    # Revalidate cart contents, restaurant open state, diet, allergens, address, and totals
    profile = get_or_create_profile(db, user)
    cart = get_or_create_cart(db, user)
    items = (
        db.query(CartItem)
        .options(joinedload(CartItem.dish))
        .filter(CartItem.cart_id == cart.id)
        .all()
    )
    if not items:
        raise CommerceError("CART_EMPTY", "Your cart is empty.", status_code=400)

    if cart.id != conf.cart_id or cart.version != conf.cart_version:
        raise CommerceError(
            "CONFIRMATION_STALE",
            "Cart was modified since preview_order. Call preview_order again.",
            status_code=409,
        )

    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    rest_err = validate_restaurant_open(rest)
    if rest_err:
        raise CommerceError(rest_err.code, rest_err.message, status_code=400)

    for ci in items:
        violation = validate_dish_for_user(profile, rest, ci.dish)
        if violation:
            raise CommerceError(violation.code, violation.message, status_code=400)

    addr = db.query(Address).filter(Address.id == conf.address_id, Address.user_id == user.id).first()
    if addr is None:
        raise CommerceError("ADDRESS_NOT_FOUND", "Delivery address no longer exists.", status_code=404)

    user_lat = addr.lat if addr.city.lower() == rest.city.lower() else None
    user_lng = addr.lng if addr.city.lower() == rest.city.lower() else None
    max_prep = max(ci.dish.prep_minutes for ci in items)
    eta_minutes, distance_km = calculate_eta_minutes(max_prep, rest.lat, rest.lng, user_lat, user_lng, rest.city)
    subtotal = round(sum(float(ci.dish.price) * ci.quantity for ci in items), 2)
    totals = calculate_order_totals(subtotal, distance_km)

    current_hash = _compute_cart_snapshot_hash(cart, addr.id, totals["total_amount"])
    if current_hash != conf.cart_snapshot_hash:
        raise CommerceError(
            "CONFIRMATION_MISMATCH",
            "Cart items or prices changed since preview_order. Call preview_order again.",
            status_code=409,
        )

    # Enforce ₹2,000 secondary confirmation rule in backend code
    budget_res = validate_cart_budget(totals["total_amount"], profile)
    if (conf.requires_high_value_confirm or budget_res.requires_high_value_confirm) and not confirm_high_value:
        raise CommerceError(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            (
                f"Order total ₹{totals['total_amount']:.2f} exceeds ₹{budget_res.high_value_threshold:.0f}. "
                "Please confirm again explicitly with confirm_high_value=true."
            ),
            status_code=400,
        )

    # Atomically claim the confirmation ID so concurrent duplicate/stale/expired requests
    # cannot double-place orders (eliminates TOCTOU race condition).
    claim_now = utcnow()
    if db.bind and db.bind.dialect.name == "sqlite":
        claim_now = claim_now.replace(tzinfo=None)
    claim = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == cid,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.is_used.is_(False),
            OrderConfirmation.is_invalidated.is_(False),
            OrderConfirmation.cart_version == cart.version,
            OrderConfirmation.cart_snapshot_hash == current_hash,
            OrderConfirmation.expires_at > claim_now,
        )
        .values(is_used=True, used_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    if claim.rowcount != 1:
        db.rollback()
        raise CommerceError(
            "CONFIRMATION_ALREADY_USED",
            "Confirmation ID was already consumed, invalidated, or expired.",
            status_code=409,
        )

    now = utcnow()
    order_id = f"ORD-{secrets.token_hex(4).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        confirmation_id=cid,
        status="PLACED",
        delivery_address=f"{addr.line1}, {addr.city} - {addr.pincode}",
        delivery_city=addr.city,
        distance_km=distance_km,
        eta_minutes=eta_minutes,
        subtotal=totals["subtotal"],
        delivery_fee=totals["delivery_fee"],
        packaging_fee=totals["packaging_fee"],
        tax_amount=totals["tax_amount"],
        total_amount=totals["total_amount"],
        placed_at=now,
        last_status_change_at=now,
    )
    db.add(order)
    db.flush()

    for ci in items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=ci.dish_id,
                dish_name=ci.dish.name,
                unit_price=round(float(ci.dish.price), 2),
                quantity=int(ci.quantity),
                line_total=round(float(ci.dish.price) * int(ci.quantity), 2),
                veg_type=ci.dish.veg_type,
                jain_friendly=bool(ci.dish.jain_friendly),
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="PLACED",
            note="Order placed successfully after user confirmation.",
            changed_at=now,
        )
    )

    # Clear cart atomically inside same transaction
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1

    db.flush()
    db.refresh(order)
    record_order_preferences(db, order)
    db.commit()
    return serialize_order(db, order)


# ---------------------------------------------------------------------------
# Order Tracking, History & Cancellation
# ---------------------------------------------------------------------------

def serialize_order(db: Session, order: Order) -> dict[str, Any]:
    items = db.query(OrderItem).filter(OrderItem.order_id == order.id).all()
    history = (
        db.query(OrderStatusHistory)
        .filter(OrderStatusHistory.order_id == order.id)
        .order_by(OrderStatusHistory.changed_at.asc())
        .all()
    )
    # Estimate remaining ETA based on lifecycle stage
    stage_factor = {
        "PLACED": 1.0,
        "ACCEPTED": 0.85,
        "PREPARING": 0.6,
        "OUT_FOR_DELIVERY": 0.25,
        "DELIVERED": 0.0,
        "CANCELLED": 0.0,
    }.get(order.status, 1.0)
    remaining_eta = max(0, int(round(order.eta_minutes * stage_factor)))

    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": order.restaurant_name,
        "status": order.status,
        "can_cancel": order.status in CANCELLABLE_STATES,
        "delivery_address": order.delivery_address,
        "delivery_city": order.delivery_city,
        "distance_km": order.distance_km,
        "eta_minutes": order.eta_minutes,
        "remaining_eta_minutes": remaining_eta,
        "subtotal": round(float(order.subtotal), 2),
        "delivery_fee": round(float(order.delivery_fee), 2),
        "packaging_fee": round(float(order.packaging_fee), 2),
        "tax_amount": round(float(order.tax_amount), 2),
        "total_amount": round(float(order.total_amount), 2),
        "cancel_reason": order.cancel_reason,
        "placed_at": _as_utc(order.placed_at).isoformat(),
        "items": [
            {
                "dish_id": i.dish_id,
                "name": i.dish_name,
                "unit_price": round(float(i.unit_price), 2),
                "quantity": i.quantity,
                "line_total": round(float(i.line_total), 2),
                "veg_type": i.veg_type,
                "jain_friendly": bool(i.jain_friendly),
            }
            for i in items
        ],
        "status_history": [
            {
                "status": h.status,
                "note": h.note,
                "changed_at": _as_utc(h.changed_at).isoformat(),
            }
            for h in history
        ],
    }


def track_order(db: Session, user: User, order_id: str) -> dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id.strip().upper(), Order.user_id == user.id).first()
    if order is None:
        raise CommerceError("ORDER_NOT_FOUND", f"Order '{order_id}' was not found for your account.", status_code=404)
    return serialize_order(db, order)


def list_orders(db: Session, user: User, limit: int = 25) -> list[dict[str, Any]]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .limit(max(1, min(limit, 100)))
        .all()
    )
    return [serialize_order(db, o) for o in orders]


def cancel_order(db: Session, user: User, order_id: str, reason: str = "Cancelled by user") -> dict[str, Any]:
    order = db.query(Order).filter(Order.id == order_id.strip().upper(), Order.user_id == user.id).first()
    if order is None:
        raise CommerceError("ORDER_NOT_FOUND", f"Order '{order_id}' was not found for your account.", status_code=404)

    if order.status == "CANCELLED":
        raise CommerceError("ALREADY_CANCELLED", "This order is already cancelled.", status_code=409)

    if order.status not in CANCELLABLE_STATES:
        raise CommerceError(
            "CANNOT_CANCEL",
            f"Order '{order.id}' cannot be cancelled because it is already in '{order.status}' status.",
            status_code=409,
        )

    now = utcnow()
    order.status = "CANCELLED"
    order.cancel_reason = (reason or "Cancelled by user")[:250]
    order.last_status_change_at = now
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            note=order.cancel_reason,
            changed_at=now,
        )
    )
    db.commit()
    return serialize_order(db, order)
