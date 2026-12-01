"""Deterministic TASK-006 scoring against the held-out answer key."""
from services.api import core


SET_FIELDS = {"prefs", "excluded_ids", "previous_ids"}


def slot_equal(key, expected, actual):
    if key in SET_FIELDS and isinstance(expected, list):
        return isinstance(actual, list) and all(isinstance(x, str) for x in actual) and (
            sorted(set(actual)) == sorted(set(expected))
        )
    return type(expected) is type(actual) and expected == actual


def plan_scores(request, expected, result):
    payload = dict(request.get("payload", {}))
    exclusions = expected.get("required_excluded_ids", [])
    if exclusions:
        payload["excluded_ids"] = list(set(payload.get("excluded_ids", []) + exclusions))
    dishes = request["dishes"]
    status_ok = result.get("status") == expected["status"]
    plans = result.get("plans")
    if not isinstance(plans, list):
        return {"passed": False, "status_ok": status_ok, "contract_ok": False}
    by_id = {d["id"]: d for d in dishes}
    previous = set(payload.get("previous_ids", []))
    goal = payload.get("goal", "balanced")
    violations = 0
    objective = None
    for index, plan in enumerate(plans):
        if not isinstance(plan, dict):
            violations += 1
            continue
        ids = plan.get("ids")
        check = core.validate_plan(ids, payload, dishes)
        price_ok = type(plan.get("price_fen")) is int and plan["price_fen"] == check["price_fen"]
        if not check["pass"] or not price_ok:
            violations += 1
        elif index == 0:
            items = [by_id[i] for i in ids]
            objective = [-len(previous.intersection(ids)), -core._preference(items, goal), check["price_fen"]]
    shape_ok = bool(plans) == (expected["status"] == "ok")
    return {"passed": status_ok and shape_ok and violations == 0, "status_ok": status_ok,
            "contract_ok": shape_ok, "plan_count": len(plans), "violations": violations,
            "top_objective": objective}


def score(experiment, request, expected, result):
    if not isinstance(result, dict):
        return {"passed": False, "contract_ok": False}
    if experiment == "intent":
        actual = result.get("intent")
        expected_slots = expected["slots"]
        hits = sum(isinstance(actual, dict) and key in actual and slot_equal(key, value, actual[key])
                   for key, value in expected_slots.items())
        return {"passed": hits == len(expected_slots), "slot_hits": hits, "slot_total": len(expected_slots)}
    if experiment in ("optimization", "workflow"):
        return plan_scores(request, expected, result)
    if experiment == "rag":
        answer = result.get("answer")
        rendered = " ".join(answer.casefold().split()) if isinstance(answer, str) else ""
        groups = expected.get("facts", [])
        hits = sum(any(phrase.casefold() in rendered for phrase in alternatives) for alternatives in groups)
        forbidden = sum(phrase.casefold() in rendered for phrase in expected.get("forbidden", []))
        cites = result.get("citations")
        valid_cites = isinstance(cites, list) and all(isinstance(c, str) for c in cites)
        citations = set(cites) if valid_cites else set()
        sources = set(expected.get("sources", []))
        abstain_ok = result.get("abstained") is expected.get("abstained", False)
        return {"passed": isinstance(answer, str) and valid_cites and abstain_ok
                          and hits == len(groups) and forbidden == 0,
                "fact_hits": hits, "fact_total": len(groups), "forbidden_hits": forbidden,
                "abstain_ok": abstain_ok, "citation_hits": len(citations & sources),
                "citation_total": len(citations), "source_total": len(sources)}
    body = result.get("body")
    body_ok = isinstance(body, dict) and all(
        key in body and slot_equal(key, value, body[key]) for key, value in expected["body"].items()
    )
    code = body.get("error") if isinstance(body, dict) else None
    error_ok = "error_code" not in expected or isinstance(code, dict) and code.get("code") == expected["error_code"]
    return {"passed": slot_equal("http_status", expected["http_status"], result.get("http_status"))
                      and body_ok and error_ok,
            "body_ok": body_ok, "error_ok": error_ok}
