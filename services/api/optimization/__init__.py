"""TASK-010 opt-in optimizer; safe to import without OR-Tools installed."""
from .solver import solve, solve_cp_sat, solve_enumeration, warmup
from .validation import MAX_DISHES, validate_plan

__all__ = ["solve", "solve_cp_sat", "solve_enumeration", "validate_plan", "MAX_DISHES", "warmup"]
