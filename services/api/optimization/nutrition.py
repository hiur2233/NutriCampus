"""Reuse A's deterministic V3 ranges, never infer collected-food nutrients."""
from services.api.core import _nutrition


def nutrition(items):
    """The v1 Dish has no verified per-serving nutrient provenance fields.

    Ignore arbitrary extra nutrient values: collected or mixed plates stay unknown.
    A recipe_estimate extension requires A to version the shared contract first.
    """
    return _nutrition(items)
