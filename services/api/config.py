"""Read server settings without a runtime dependency."""
import os
from pathlib import Path


SETTINGS = frozenset({
    "MODEL_PROVIDER", "MODEL_BASE_URL", "TEXT_MODEL_ID", "VISION_MODEL_ID",
    "MODEL_API_KEY", "NUTRICAMPUS_DB", "NUTRICAMPUS_WEB_DIR",
    "NUTRICAMPUS_OPTIMIZER_MODULE", "NUTRICAMPUS_AGENT_MODULE",
    "NUTRICAMPUS_ENABLE_LIVE", "API_PORT", "NUTRICAMPUS_CAMPUS_DB", "NUTRICAMPUS_MENU_MODE",
})


def load_env(path):
    """Read simple KEY=value lines. The process environment takes precedence."""
    values = {}
    for n, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator:
            raise ValueError(f"配置第 {n} 行须为 KEY=value")
        if key in SETTINGS:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[key] = value
    for key, value in values.items():
        if value:
            os.environ.setdefault(key, value)


def text_model_configured():
    return all(os.environ.get(k, "").strip() for k in
               ("MODEL_API_KEY", "MODEL_BASE_URL", "TEXT_MODEL_ID"))


def vision_model_configured():
    return all(os.environ.get(k, "").strip() for k in
               ("MODEL_API_KEY", "MODEL_BASE_URL", "VISION_MODEL_ID"))
