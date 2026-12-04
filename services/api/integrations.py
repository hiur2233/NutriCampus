"""A-owned adapters for the v1 HTTP contract."""
from copy import deepcopy
from dataclasses import dataclass
from importlib import import_module
import logging
import os

from . import campus_menu, campus_nutrition, core, recommendations


LOG = logging.getLogger(__name__)
STATUSES = {"ok", "infeasible", "needs_clarification", "degraded"}
EVENT_STATUSES = {"started", "completed", "failed", "skipped"}
SOLVER_FIELDS = ("backend", "termination", "candidate_count", "eligible_count", "policy",
                 "max_feasible_price_fen", "near_floor_fen", "recent_plate_count")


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


def _clarification(message):
    return {"status": "needs_clarification", "mode": "rule", "plans": [],
            "events": [], "warnings": [message], "confirmed_conditions": None}


def checked_result(result, payload, dishes, *, agent=False, validator=None, required_ids=()):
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
        check = core.validate_plan(ids, payload, dishes, required_ids=required_ids)
        if not check["pass"]:
            raise InvalidResult("plan violates confirmed constraints")
        if validator is not None:
            lock_check = {"required_ids": list(required_ids)} if required_ids else {}
            independent = validator(list(ids), deepcopy(payload), _copy_dishes(dishes), **lock_check)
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
        return self._plan_request(payload, dishes)

    def _plan_request(self, payload, dishes, *, reference=False):
        core._conditions(payload)
        context = recommendations.read(payload, dishes)
        try:
            recommendations.check_conflict(payload, context, dishes)
        except recommendations.ConditionConflict as exc:
            return _clarification(str(exc))
        confirmed = recommendations.confirmed(payload, context)
        prefs = payload.get("prefs", []) if reference else []
        if prefs:
            tags = {core.PREF_TAGS[pref] for pref in prefs}
            dishes = [dish for dish in dishes if all(
                dish[tag] is False or (dish[tag] is None
                                       and dish.get("ingredient_reference", {}).get(tag) == "likely_absent")
                for tag in tags
            )]
            # Leave original tags intact. The narrower menu enforces reference prefs.
            payload = {**payload, "prefs": []}
        result = self._solve(payload, dishes, context)
        result["confirmed_conditions"] = confirmed
        if prefs:
            result["preference_basis"] = "reference"
            result["warnings"].append("饮食偏好使用配料参考，不能确认实际不含所选食材。严格忌口请使用已确认配料。")
        return result

    def _solve(self, payload, dishes, context):
        payload = {key: value for key, value in payload.items() if key != "recommendation_context"}
        required = context["required_ids"]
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
                    kwargs = {"recommendation_context": deepcopy(context)} if c_solver or any(context.values()) else {}
                    raw = self.solver(deepcopy(payload), _copy_dishes(optimization_dishes), **kwargs)
                    checked = checked_result(raw, payload, optimization_dishes, validator=self.validator,
                                             required_ids=required)
                    diagnostics = raw.get("diagnostics")
                    if isinstance(diagnostics, dict):
                        for field in SOLVER_FIELDS:
                            if type(diagnostics.get(field)) in (str, int):
                                checked[field] = diagnostics[field]
                    return checked
                except Exception as exc:
                    LOG.warning("Optimizer fell back to baseline (%s)", type(exc).__name__)
                    failure = [event("optimizer", "failed", "优化模块暂不可用，已改用本地枚举")]
        result = core.plan(payload, dishes, required_ids=required)
        if failure:
            result["warnings"].append(failure[0]["detail"])
        result["events"] = failure + [event("solve", "completed", f"已枚举 {result['candidate_count']} 个可行餐盘")]
        normalized = checked_result(result, payload, dishes, required_ids=required)
        # Preserve v1-compatible diagnostics already returned by local enumeration.
        result.update(normalized)
        return result

    def plan_with_ingredient_reference(self, payload, dishes):
        return self._plan_request(payload, dishes, reference=True)

    def chat(self, payload, dishes, configured):
        core._conditions(payload)
        context = recommendations.read(payload, dishes)
        try:
            recommendations.check_conflict(payload, context, dishes)
        except recommendations.ConditionConflict as exc:
            return _clarification(str(exc))
        confirmed = recommendations.confirmed(payload, context)
        if not (self.live and configured and self.agent):
            return {"status": "needs_clarification", "mode": "rule",
                    "plans": [], "events": [],
                    "warnings": ["对话服务未启用。请将要求确认到条件表单后生成餐盘。"],
                    "confirmed_conditions": confirmed}
        planned = None
        accepted = payload
        required = context["required_ids"]

        def solve(conditions, _dishes, *, required_ids=None):
            nonlocal planned, accepted, required
            core._conditions(conditions)
            candidate = {**payload, **conditions}
            candidate["previous_ids"] = payload.get("previous_ids", [])
            for field in ("prefs", "excluded_ids"):
                if not set(payload.get(field, [])).issubset(candidate.get(field, [])):
                    raise InvalidResult("agent attempted to remove a confirmed restriction")
            proposed = recommendations.confirmed(candidate, context)
            if (proposed["budget_fen"] > confirmed["budget_fen"]
                    or confirmed["canteen"] and proposed["canteen"] != confirmed["canteen"]
                    or confirmed["taste"] != "all" and proposed["taste"] != confirmed["taste"]):
                planned = _clarification("改变已确认的预算、食堂或口味前，请先在表单确认。")
                return deepcopy(planned)
            extra = [] if required_ids is None else recommendations._ids(required_ids, range(4))
            locks = list(dict.fromkeys([*context["required_ids"], *extra]))
            candidate["recommendation_context"] = {**context, "required_ids": locks}
            planned = self.plan(candidate, dishes)
            if planned["confirmed_conditions"] is not None:
                accepted, required = candidate, locks
            return deepcopy(planned)

        try:
            result = self.agent(deepcopy(payload), solve, lambda: _copy_dishes(dishes))
            if isinstance(result, dict):
                status = result.get("status")
                if ((status == "ok" and planned is None)
                        or (status == "infeasible" and (planned is None or planned["status"] != "infeasible"))):
                    raise InvalidResult("agent result lacks matching solver evidence")
            if planned is not None and planned["status"] in ("degraded", "needs_clarification"):
                # Keep the actual tool outcome and any checked timeout incumbent.
                result = {**result, "status": planned["status"], "mode": "rule",
                          "plans": planned["plans"],
                          "warnings": list(dict.fromkeys([*planned["warnings"], *result["warnings"]]))}
            checked = checked_result(result, accepted, dishes, agent=True, required_ids=required)
            checked["confirmed_conditions"] = recommendations.confirmed(accepted, {"required_ids": required})
            if planned is not None:
                events = checked["events"]
                position = next((index + 1 for index, item in enumerate(events)
                                 if item["node"] == "Planning" and item["status"] == "started"),
                                len(events) - 1)
                events[position:position] = planned["events"]
                for field in SOLVER_FIELDS:
                    if field in planned:
                        checked[field] = planned[field]
            return checked
        except Exception as exc:
            LOG.warning("Chat integration degraded (%s)", type(exc).__name__)
            return {**degraded_chat(), "confirmed_conditions": confirmed}
