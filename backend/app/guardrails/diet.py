"""Strict server-side diet guardrails for veg, jain, eggetarian, and nonveg."""

from dataclasses import dataclass

SUPPORTED_DIETS = {"veg", "jain", "eggetarian", "nonveg"}


@dataclass(frozen=True)
class DietCheckResult:
    safe: bool
    code: str
    reason: str


def normalize_diet(diet: str | None) -> str:
    if not diet:
        return "veg"
    cleaned = diet.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    mapping = {
        "veg": "veg",
        "vegetarian": "veg",
        "jain": "jain",
        "jainfriendly": "jain",
        "egg": "eggetarian",
        "eggetarian": "eggetarian",
        "eggitarian": "eggetarian",
        "nonveg": "nonveg",
        "nonvegetarian": "nonveg",
    }
    return mapping.get(cleaned, cleaned)


def check_diet_safety(
    user_diet: str | None,
    dish_veg_type: str | None,
    dish_jain_friendly: bool | None,
    dish_name: str = "",
) -> DietCheckResult:
    """Strictly enforce diet compatibility. Fails closed on missing or invalid metadata."""
    diet = normalize_diet(user_diet)
    if diet not in SUPPORTED_DIETS:
        return DietCheckResult(
            safe=False,
            code="UNKNOWN_USER_DIET",
            reason=f"Unsupported diet preference '{user_diet}'. Allowed: veg, jain, eggetarian, nonveg.",
        )

    veg_type = (dish_veg_type or "").strip().lower().replace("-", "")
    if veg_type not in {"veg", "egg", "nonveg"}:
        return DietCheckResult(
            safe=False,
            code="DIET_DATA_MISSING",
            reason=f"Blocked '{dish_name}' because its dietary classification is missing or unverified.",
        )

    if diet == "veg":
        if veg_type != "veg":
            return DietCheckResult(
                safe=False,
                code="DIET_VIOLATION",
                reason=f"Blocked '{dish_name}' ({veg_type}): your diet profile is vegetarian (veg only).",
            )
        return DietCheckResult(safe=True, code="OK", reason="Matches vegetarian diet.")

    if diet == "jain":
        if veg_type != "veg" or dish_jain_friendly is not True:
            return DietCheckResult(
                safe=False,
                code="DIET_VIOLATION",
                reason=(
                    f"Blocked '{dish_name}': your diet profile is Jain. Only verified Jain-friendly "
                    "vegetarian dishes are permitted."
                ),
            )
        return DietCheckResult(safe=True, code="OK", reason="Matches Jain-friendly diet.")

    if diet == "eggetarian":
        if veg_type not in {"veg", "egg"}:
            return DietCheckResult(
                safe=False,
                code="DIET_VIOLATION",
                reason=f"Blocked '{dish_name}' ({veg_type}): your diet profile is eggetarian (veg & egg only).",
            )
        return DietCheckResult(safe=True, code="OK", reason="Matches eggetarian diet.")

    # nonveg allows veg, egg, and nonveg (allergens still checked separately)
    return DietCheckResult(safe=True, code="OK", reason="Matches nonveg diet.")


def diet_allows_veg_type(user_diet: str, veg_type: str, jain_friendly: bool) -> bool:
    return check_diet_safety(user_diet, veg_type, jain_friendly).safe
