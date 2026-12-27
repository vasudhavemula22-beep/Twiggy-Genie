"""Unified guardrail checks combining allergen, diet, availability, and budget rules."""

from dataclasses import dataclass

from app.guardrails.allergens import check_allergen_safety
from app.guardrails.budget import check_budget
from app.guardrails.diet import check_diet_safety
from app.models.tables import Dish, Restaurant, UserProfile


@dataclass(frozen=True)
class GuardrailViolation:
    code: str
    message: str


def validate_restaurant_open(restaurant: Restaurant | None) -> GuardrailViolation | None:
    if restaurant is None:
        return GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant does not exist.")
    if not restaurant.is_open:
        return GuardrailViolation(
            "RESTAURANT_CLOSED",
            f"'{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders.",
        )
    return None


def validate_dish_for_user(
    profile: UserProfile | None,
    restaurant: Restaurant | None,
    dish: Dish | None,
) -> GuardrailViolation | None:
    """Run all hard safety rules before adding a dish or placing an order."""
    if dish is None:
        return GuardrailViolation("DISH_NOT_FOUND", "Dish does not exist.")

    rest_err = validate_restaurant_open(restaurant)
    if rest_err:
        return rest_err

    if not dish.is_available:
        return GuardrailViolation("DISH_UNAVAILABLE", f"'{dish.name}' is currently unavailable.")

    if dish.restaurant_id != restaurant.id:  # type: ignore[union-attr]
        return GuardrailViolation("RESTAURANT_MISMATCH", "Dish does not belong to the specified restaurant.")

    if dish.price is None or dish.price <= 0:
        return GuardrailViolation("INVALID_PRICE", f"'{dish.name}' has an invalid price.")

    # Fail closed if profile is missing
    if profile is None:
        return GuardrailViolation("PROFILE_MISSING", "User profile is required before ordering.")

    diet_res = check_diet_safety(profile.diet, dish.veg_type, dish.jain_friendly, dish.name)
    if not diet_res.safe:
        return GuardrailViolation(diet_res.code, diet_res.reason)

    allergen_res = check_allergen_safety(
        profile.allergens, dish.allergens, dish.name, dish.ingredients
    )
    if not allergen_res.safe:
        return GuardrailViolation(allergen_res.code, allergen_res.reason)

    return None


def validate_cart_budget(total_amount: float, profile: UserProfile | None):
    return check_budget(total_amount, profile.default_budget if profile else None)
