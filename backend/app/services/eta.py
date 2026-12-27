"""Distance-based delivery ETA and fee calculation using the Haversine formula.

Formula:
    distance_km = Haversine(user_lat, user_lng, restaurant_lat, restaurant_lng) * 1.30 (road factor)
    travel_minutes = ceil((distance_km / avg_city_speed_kmph) * 60)
    ETA_minutes = prep_minutes + travel_minutes + base_handling_minutes
"""

import math

from app.config import CITY_CENTERS, get_settings


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def estimate_distance_km(
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float | None = None,
    user_lng: float | None = None,
    city: str | None = None,
) -> float:
    """Compute approximate road distance in km (1.3x crow-flies road factor)."""
    settings = get_settings()
    if user_lat is None or user_lng is None:
        if city and city in CITY_CENTERS:
            user_lat, user_lng = CITY_CENTERS[city]
        else:
            return settings.default_travel_distance_km

    straight = haversine_km(user_lat, user_lng, restaurant_lat, restaurant_lng)
    # Clamp minimum to 0.5 km for realistic urban travel and cap cross-city demo outliers cleanly
    road = round(max(0.5, straight * 1.30), 2)
    return road


def calculate_eta_minutes(
    prep_minutes: int,
    restaurant_lat: float,
    restaurant_lng: float,
    user_lat: float | None = None,
    user_lng: float | None = None,
    city: str | None = None,
) -> tuple[int, float]:
    """Return (eta_minutes, distance_km)."""
    settings = get_settings()
    distance_km = estimate_distance_km(restaurant_lat, restaurant_lng, user_lat, user_lng, city)
    speed = max(5.0, settings.avg_city_speed_kmph)
    travel_minutes = math.ceil((distance_km / speed) * 60.0)
    eta = max(10, int(prep_minutes) + travel_minutes + int(settings.base_handling_minutes))
    return eta, distance_km


def calculate_order_totals(subtotal: float, distance_km: float) -> dict[str, float]:
    """Server-side authoritative calculation of subtotal, delivery fee, packaging, GST, and total."""
    settings = get_settings()
    sub = round(max(0.0, float(subtotal)), 2)
    if sub <= 0:
        return {
            "subtotal": 0.0,
            "delivery_fee": 0.0,
            "packaging_fee": 0.0,
            "tax_amount": 0.0,
            "total_amount": 0.0,
        }
    if sub >= settings.free_delivery_threshold:
        delivery_fee = 0.0
    else:
        delivery_fee = round(settings.delivery_fee_base + distance_km * settings.delivery_fee_per_km, 2)
    packaging_fee = round(settings.packaging_fee, 2)
    tax_amount = round((sub + packaging_fee) * settings.tax_rate, 2)
    total_amount = round(sub + delivery_fee + packaging_fee + tax_amount, 2)
    return {
        "subtotal": sub,
        "delivery_fee": delivery_fee,
        "packaging_fee": packaging_fee,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }
