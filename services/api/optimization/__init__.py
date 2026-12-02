"""TASK-010 opt-in optimizer; safe to import without OR-Tools installed."""
from .solver import solve, solve_cp_sat, solve_enumeration
from .validation import validate_plan

__all__ = ["solve", "solve_cp_sat", "solve_enumeration", "validate_plan"]
