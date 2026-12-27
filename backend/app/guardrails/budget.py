"""Budget and high-value (>₹2,000) confirmation guardrails."""

from dataclasses import dataclass

from app.config import get_settings


@dataclass(frozen=True)
class BudgetCheckResult:
    requires_high_value_confirm: bool
    exceeds_user_budget: bool
    high_value_threshold: float
    user_budget: float | None
    warnings: tuple[str, ...] = ()


def check_budget(total_amount: float, user_budget: float | None = None) -> BudgetCheckResult:
    """Evaluate order total against both the ₹2,000 hard threshold and user's default budget."""
    settings = get_settings()
    threshold = settings.high_value_order_threshold
    warnings: list[str] = []

    requires_hv = total_amount > threshold
    if requires_hv:
        warnings.append(
            f"HIGH-VALUE ORDER: Total ₹{total_amount:.2f} exceeds ₹{threshold:.0f}. "
            "Explicit secondary confirmation (confirm_high_value=true) is required before placing this order."
        )

    exceeds_profile = False
    if user_budget is not None and user_budget > 0 and total_amount > user_budget:
        exceeds_profile = True
        warnings.append(
            f"Order total ₹{total_amount:.2f} exceeds your configured default budget of ₹{user_budget:.0f}."
        )

    return BudgetCheckResult(
        requires_high_value_confirm=requires_hv,
        exceeds_user_budget=exceeds_profile,
        high_value_threshold=threshold,
        user_budget=user_budget,
        warnings=tuple(warnings),
    )
