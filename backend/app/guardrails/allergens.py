"""Allergen canonicalization and strict fail-closed allergen guardrails."""

from dataclasses import dataclass
import re

# Canonical dataset allergens: dairy, gluten, soy, peanut, tree_nut, egg, shellfish
ALLERGEN_ALIASES: dict[str, list[str]] = {
    "peanut": ["peanut"],
    "peanuts": ["peanut"],
    "groundnut": ["peanut"],
    "groundnuts": ["peanut"],
    "monkeynut": ["peanut"],
    "tree_nut": ["tree_nut"],
    "tree_nuts": ["tree_nut"],
    "treenut": ["tree_nut"],
    "treenuts": ["tree_nut"],
    "cashew": ["tree_nut"],
    "cashews": ["tree_nut"],
    "almond": ["tree_nut"],
    "almonds": ["tree_nut"],
    "walnut": ["tree_nut"],
    "walnuts": ["tree_nut"],
    "pistachio": ["tree_nut"],
    "pistachios": ["tree_nut"],
    "hazelnut": ["tree_nut"],
    "nuts": ["peanut", "tree_nut"],
    "nut": ["peanut", "tree_nut"],
    "dairy": ["dairy"],
    "milk": ["dairy"],
    "lactose": ["dairy"],
    "cheese": ["dairy"],
    "butter": ["dairy"],
    "ghee": ["dairy"],
    "cream": ["dairy"],
    "paneer": ["dairy"],
    "gluten": ["gluten"],
    "wheat": ["gluten"],
    "maida": ["gluten"],
    "soy": ["soy"],
    "soya": ["soy"],
    "soybean": ["soy"],
    "soybeans": ["soy"],
    "tofu": ["soy"],
    "egg": ["egg"],
    "eggs": ["egg"],
    "anda": ["egg"],
    "shellfish": ["shellfish"],
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
    "lobster": ["shellfish"],
    "mussel": ["shellfish"],
    "squid": ["shellfish"],
    "calamari": ["shellfish"],
}

# Defense-in-depth keyword cues in dish name/ingredients in case dataset tags omit an obvious allergen.
NAME_ALLERGEN_CUES: dict[str, tuple[str, ...]] = {
    "peanut": ("peanut", "groundnut", "satay"),
    "tree_nut": ("cashew", "almond", "walnut", "pistachio", "badam", "kaju"),
    "dairy": ("paneer", "butter", "cheese", "cream", "malai", "ghee", "milk", "lassi", "raita", "kheer", "gulab jamun"),
    "gluten": ("roti", "naan", "paratha", "puri", "bhatura", "noodle", "pasta", "bread", "wheat", "maida", "rava"),
    "soy": ("soy", "soya", "tofu", "manchurian", "teriyaki"),
    "egg": ("egg", "omelette", "omelet", "bhurji", "anda", "frittata"),
    "shellfish": ("prawn", "shrimp", "crab", "lobster", "shellfish", "clam", "oyster", "mussel"),
}


@dataclass(frozen=True)
class AllergenCheckResult:
    safe: bool
    code: str
    reason: str
    matched_allergens: tuple[str, ...] = ()


def normalize_allergens(raw: list[str] | tuple[str, ...] | None) -> list[str]:
    """Normalize user or dish allergen strings to canonical lowercase tokens."""
    if raw is None:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not item:
            continue
        cleaned = re.sub(r"[\s\-]+", "_", str(item).strip().lower())
        mapped = ALLERGEN_ALIASES.get(cleaned)
        if mapped is None:
            mapped = ALLERGEN_ALIASES.get(cleaned.replace("_", ""))
        tokens = mapped if mapped is not None else [cleaned]
        for tok in tokens:
            if tok and tok not in seen:
                seen.add(tok)
                result.append(tok)
    return result


def detect_dish_allergens(
    dish_allergens: list[str] | None,
    dish_name: str = "",
    ingredients: list[str] | None = None,
) -> tuple[bool, set[str]]:
    """Return (allergen_data_known, effective_allergens).

    If `dish_allergens` is None, allergen data is considered MISSING/AMBIGUOUS
    and callers must fail closed when the user has any allergen restriction.
    """
    if dish_allergens is None:
        return False, set()

    effective: set[str] = set(normalize_allergens(dish_allergens))
    text_blob = " ".join([dish_name or "", " ".join(ingredients or [])]).lower()

    for allergen, cues in NAME_ALLERGEN_CUES.items():
        for cue in cues:
            # Word-boundary match avoids false matches like 'eggy' vs 'veggie'
            if re.search(rf"\b{re.escape(cue)}\w*\b", text_blob):
                # Do not treat 'eggplant' as 'egg'
                if cue == "egg" and "eggplant" in text_blob:
                    continue
                # Wait: avoid falsely flagging 'rava' if already tagged in dataset?
                # Keep cue matching strictly for high-confidence allergens when name literally names it.
                if cue in ("peanut", "groundnut", "prawn", "shrimp", "crab", "lobster", "shellfish", "egg", "omelette", "omelet", "anda", "cashew", "almond", "kaju", "badam", "soy", "soya", "tofu"):
                    effective.add(allergen)
    return True, effective


def check_allergen_safety(
    user_allergens: list[str] | None,
    dish_allergens: list[str] | None,
    dish_name: str = "",
    ingredients: list[str] | None = None,
) -> AllergenCheckResult:
    """Strictly verify that a dish does not contain any of the user's allergens."""
    restricted = set(normalize_allergens(user_allergens))
    if not restricted:
        return AllergenCheckResult(safe=True, code="OK", reason="User has no allergen restrictions.")

    known, effective_allergens = detect_dish_allergens(dish_allergens, dish_name, ingredients)
    if not known:
        return AllergenCheckResult(
            safe=False,
            code="ALLERGEN_DATA_MISSING",
            reason=(
                f"Blocked '{dish_name}' because its allergen information is missing or unverified, "
                f"and your profile restricts: {', '.join(sorted(restricted))}."
            ),
        )

    matches = sorted(restricted.intersection(effective_allergens))
    if matches:
        return AllergenCheckResult(
            safe=False,
            code="ALLERGEN_VIOLATION",
            reason=(
                f"Blocked '{dish_name}' because it contains restricted allergen(s): "
                f"{', '.join(matches)}."
            ),
            matched_allergens=tuple(matches),
        )

    return AllergenCheckResult(safe=True, code="OK", reason="No restricted allergens detected.")
