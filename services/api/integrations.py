"""A-owned adapters for the v1 HTTP contract."""
from copy import deepcopy
from dataclasses import dataclass
from importlib import import_module
import logging
import os

from . import campus_menu, campus_nutrition, core


LOG = logging.getLogger(__name__)
STATUSES = {"ok", "infeasible", "needs_clarification", "degraded"}
EVENT_STATUSES = {"started", "completed", "failed", "skipped"}


class InvalidResult(RuntimeError):
    """An integration violated the local API contract."""


def event(node, status, detail):
    return {"node": node, "status": status, "detail": detail}


def degraded_chat():
    return {
        "status": "degraded", "mode": "rule", "plans": [],
        "events": [event("agent", "failed", "对话服务暂不可用")],
        "warnings": ["未应用对话中的条件。请在表单确认限制后重新配餐。"],
    }


def _copy_dishes(dishes):
    return deepcopy(dishes)


def checked_result(result, payload, dishes, *, agent=False, validator=None):
    if not isinstance(result, dict) or result.get("status") not in tuple(STATUSES):
        raise InvalidResult("invalid result status")
    if result.get("mode") not in (("rule", "live_model") if agent else ("rule",)):
        raise InvalidResult("invalid result mode")
    plans = result.get("plans")
    warnings = result.get("warnings")
    events = result.get("events", [])
    if not isinstance(plans, list) or not isinstance(warnings, list) or not isinstance(events, list):
        raise InvalidResult("invalid result collections")
    if any(not isinstance(w, str) for w in warnings) or any(
        not isinstance(e, dict) or not isinstance(e.get("node"), str)
        or e.get("status") not in tuple(EVENT_STATUSES) or not isinstance(e.get("detail"), str)
        for e in events
    ):
        raise InvalidResult("invalid warning or event")
    if ((result["status"] == "ok" and not plans)
            or (result["status"] in ("infeasible", "needs_clarification") and plans)):
        raise InvalidResult("plans contradict result status")

    inventory = {d["id"]: d for d in dishes}
    checked = []
    for plan in plans:
        if not isinstance(plan, dict) or not all(isinstance(plan.get(k), str) for k in ("title", "reason")):
            raise InvalidResult("invalid plan")
        ids = plan.get("ids")
        check = core.validate_plan(ids, payload, dishes)
        if not check["pass"]:
            raise InvalidResult("plan violates confirmed constraints")
        if validator is not None:
            independent = validator(list(ids), deepcopy(payload), _copy_dishes(dishes))
            if not isinstance(independent, dict) or independent.get("pass") is not True:
                raise InvalidResult("optimization validator rejected plan")
            if independent.get("price_fen") != check["price_fen"]:
                raise InvalidResult("optimization validator returned inconsistent price")
        items = [inventory[i].copy() for i in ids]
        checked.append({"ids": list(ids), "title": plan["title"], "reason": plan["reason"],
                        "price_fen": check["price_fen"], "items": items,
                        "nutrition": campus_nutrition.for_plan(items) or core._nutrition(items)})
    if any(plan["nutrition"]["method"] == campus_nutrition.METHOD for plan in checked):
        warnings = [warning for warning in warnings if warning != "无经核验的每份配方营养数据，营养保持未知。"]
        if campus_nutrition.REFERENCE_WARNING not in warnings:
            warnings.append(campus_nutrition.REFERENCE_WARNING)
    return {"status": result["status"], "mode": result["mode"], "plans": checked,
            "warnings": warnings, "events": [*events, event(
                "validate", "completed" if checked else "skipped",
                f"按 SQLite 菜单独立复核 {len(checked)} 个方案"
            )]}


def _load(setting):
    name = os.environ.get(setting, "").strip()
    if not name:
        return None
    try:
        return import_module(name)
    except ImportError:
        LOG.exception("Could not load %s module %s", setting, name)
        return None


def _callable(module, attr):
    fn = getattr(module, attr, None)
    return fn if callable(fn) else None


@dataclass(frozen=True)
class Integrations:
    solver: object = None
    validator: object = None
    agent: object = None
    preview: object = None
    live: bool = False
    knowledge: object = None

    @classmethod
    def from_environment(cls):
        opt = _load("NUTRICAMPUS_OPTIMIZER_MODULE")
        agent = _load("NUTRICAMPUS_AGENT_MODULE")
        run = _callable(agent, "run")
        knowledge = None
        if getattr(agent, "__name__", "") == "agents":
            from .model_context import run_with_context
            from .knowledge import answer
            run, knowledge = run_with_context, answer
        return cls(solver=_callable(opt, "solve"), validator=_callable(opt, "validate_plan"),
                   agent=run, preview=_callable(agent, "preview"),
                   live=os.environ.get("NUTRICAMPUS_ENABLE_LIVE") == "1", knowledge=knowledge)

    def plan(self, payload, dishes):
        failure = []
        if self.solver is not None and self.validator is not None:
            optimization_dishes = dishes
            c_solver = getattr(self.solver, "__module__", "") == "services.api.optimization.solver"
            if c_solver and dishes and all(item.get("reference_eligible") is True for item in dishes):
                optimization_dishes = campus_menu.solver_candidates(payload, dishes)
            if c_solver and len(optimization_dishes) > campus_menu.C_OPTIMIZER_MAX_DISHES:
                limit = campus_menu.C_OPTIMIZER_MAX_DISHES
                warning = f"合格候选超过优化器上限 {limit} 条，请选择食堂或降低预算后重试。"
                return {"status": "degraded", "mode": "rule", "plans": [],
                        "warnings": [warning], "events": [event("optimizer", "skipped", warning)]}
            else:
                try:
                    raw = self.solver(deepcopy(payload), _copy_dishes(optimization_dishes))
                    checked = checked_result(raw, payload, optimization_dishes, validator=self.validator)
                    diagnostics = raw.get("diagnostics")
                    if isinstance(diagnostics, dict):
                        for field in ("backend", "termination", "candidate_count", "eligible_count"):
                            if type(diagnostics.get(field)) in (str, int):
                                checked[field] = diagnostics[field]
                    return checked
                except Exception as exc:
                    LOG.warning("Optimizer fell back to baseline (%s)", type(exc).__name__)
                    failure = [event("optimizer", "failed", "优化模块暂不可用，已改用本地枚举")]
        result = core.plan(payload, dishes)
        if failure:
            result["warnings"].append(failure[0]["detail"])
        result["events"] = failure + [event("solve", "completed", f"已枚举 {result['candidate_count']} 个可行餐盘")]
        normalized = checked_result(result, payload, dishes)
        # Preserve v1-compatible diagnostics already returned by local enumeration.
        result.update(normalized)
        return result

    def plan_with_ingredient_reference(self, payload, dishes):
        """Filter an explicitly requested everyday-preference view of the menu."""
        prefs = payload.get("prefs", [])
        tags = {core.PREF_TAGS[pref] for pref in prefs}
        eligible = [dish for dish in dishes if all(
            dish[tag] is False or (dish[tag] is None
                                   and dish.get("ingredient_reference", {}).get(tag) == "likely_absent")
            for tag in tags
        )]
        # The original menu records are passed through without rewriting confirmed tags.
        result = self.plan({**payload, "prefs": []}, eligible)
        if tags:
            result["preference_basis"] = "reference"
            result["warnings"].append("饮食偏好使用配料参考，不能确认实际不含所选食材。严格忌口请使用已确认配料。")
        return result

    def chat(self, payload, dishes, configured):
        if not (self.live and configured and self.agent):
            return {"status": "needs_clarification", "mode": "rule",
                    "plans": [], "events": [],
                    "warnings": ["对话服务未启用。请将要求确认到条件表单后生成餐盘。"]}
        planned = None

        def solve(conditions, _dishes):
            nonlocal planned
            planned = self.plan(conditions, dishes)
            return deepcopy(planned)

        try:
            result = self.agent(deepcopy(payload), solve, lambda: _copy_dishes(dishes))
            checked = checked_result(result, payload, dishes, agent=True)
            if planned is not None:
                events = checked["events"]
                position = next((index + 1 for index, item in enumerate(events)
                                 if item["node"] == "Planning" and item["status"] == "started"),
                                len(events) - 1)
                events[position:position] = planned["events"]
                for field in ("backend", "termination", "candidate_count", "eligible_count"):
                    if field in planned:
                        checked[field] = planned[field]
                if planned["status"] == "degraded" and checked["status"] == "degraded":
                    # B can decline a timed-out plan. Preserve the solver's checked
                    # incumbent and timeout explanation with the rule-mode label.
                    checked["plans"] = checked_result(planned, payload, dishes)["plans"]
                    checked["warnings"].extend(planned["warnings"])
            return checked
        except Exception as exc:
            LOG.warning("Chat integration degraded (%s)", type(exc).__name__)
            return degraded_chat()
