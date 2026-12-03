"""Keep the optimizer and Agent checks on SQLite while limiting model egress."""
import unicodedata


MAX_MODEL_DISHES = 24
FIELDS = ("id", "name", "category", "canteen")
CONDITIONS = ("text", "budget_fen", "canteen", "taste", "goal", "prefs", "previous_ids", "excluded_ids")


def _normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()


def supervisor_context(data):
    conditions = {key: data["conditions"][key] for key in CONDITIONS if key in data["conditions"]}
    menu = data["menu"]
    text = _normalize(conditions["text"])
    previous = set(conditions.get("previous_ids", ()))
    excluded = set(conditions.get("excluded_ids", ()))
    matches = [row for row in menu if row["id"] in previous or row["id"] in excluded
               or _normalize(row["name"]) in text]
    matches.sort(key=lambda row: (row["id"] not in previous,
                                  row["canteen"] != conditions.get("canteen"),
                                  row["id"] not in excluded, -len(row["name"]), row["id"]))
    # Unknown or unnamed dishes stay out of the model request. The solver never
    # uses this list: it receives the full SQLite snapshot through A's callback.
    return {"conditions": conditions, "canteens": sorted({row["canteen"] for row in menu}),
            "menu": [{key: row[key] for key in FIELDS} for row in matches[:MAX_MODEL_DISHES]]}


def run_with_context(payload, solve, menu):
    from agents import workflow

    client = workflow.ModelClient()

    class BoundedClient:
        ready = client.ready
        runtime_mode = client.runtime_mode

        def complete(self, prompt, data):
            if prompt == workflow.SUPERVISOR_PROMPT:
                data = supervisor_context(data)
            return client.complete(prompt, data)

    return workflow.execute(payload, solve, menu, BoundedClient())
