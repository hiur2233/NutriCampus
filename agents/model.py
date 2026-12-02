"""Bounded JSON adapter; no paid request without the server's explicit live flag."""
import json
import logging
import os
import time
import uuid
from urllib import error, parse, request

LOG = logging.getLogger(__name__)


class ModelError(RuntimeError):
    pass


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ModelClient:
    def __init__(self, env=None, transport=None, timeout=15):
        self.env = dict(os.environ if env is None else env)
        self.transport = transport
        self.timeout = timeout
        self.records = []
        self.runtime_mode = "rule" if transport is not None else "live_model"

    @property
    def ready(self):
        return self.env.get("NUTRICAMPUS_ENABLE_LIVE") == "1" and all(
            self.env.get(k, "").strip() for k in ("MODEL_API_KEY", "MODEL_BASE_URL", "TEXT_MODEL_ID")
        )

    def complete(self, system, data):
        if not self.ready:
            raise ModelError("模型未启用或配置不完整")
        url = self.env["MODEL_BASE_URL"].rstrip("/") + "/chat/completions"
        parsed = parse.urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ModelError("模型地址需为不含用户信息与查询参数的 HTTPS 地址")
        meta = {"run_id": str(uuid.uuid4()), "model": self.env["TEXT_MODEL_ID"],
                "provider": self.env.get("MODEL_PROVIDER"), "mode": "mock" if self.transport else "live",
                "status": "failed", "duration_ms": None, "input_tokens": None,
                "output_tokens": None, "cost": None, "currency": None}
        started = time.monotonic()
        try:
            options = {
                "model": self.env["TEXT_MODEL_ID"],
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
                "response_format": {"type": "json_object"}, "max_tokens": 1600,
            }
            if self.env.get("MODEL_PROVIDER") == "deepseek" and parsed.hostname == "api.deepseek.com":
                options["thinking"] = {"type": "disabled"}
            body = json.dumps(options).encode()
            req = request.Request(url, data=body, headers={"Content-Type": "application/json",
                "Authorization": "Bearer " + self.env["MODEL_API_KEY"]}, method="POST")
            if self.transport:
                raw = self.transport(req, self.timeout)
            else:
                with request.build_opener(NoRedirect()).open(req, timeout=self.timeout) as response:
                    raw = response.read(1_048_577)
            if not isinstance(raw, bytes) or len(raw) > 1_048_576:
                raise ModelError("模型响应超出大小限制")
            payload = json.loads(raw)
            usage = payload.get("usage") or {}
            for source, target in (("prompt_tokens", "input_tokens"), ("completion_tokens", "output_tokens")):
                value = usage.get(source)
                if type(value) is int and value >= 0:
                    meta[target] = value
            result = json.loads(payload["choices"][0]["message"]["content"])
            if not isinstance(result, dict):
                raise ModelError("模型应返回 JSON 对象")
            meta["status"] = "success"
            return result
        except ModelError:
            raise
        except (error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError):
            # Do not return provider bodies, prompts, headers, keys or hidden reasoning.
            raise ModelError("模型请求失败、超时或 JSON 无效") from None
        finally:
            meta["duration_ms"] = round((time.monotonic() - started) * 1000, 3)
            self.records.append(meta)
            LOG.info("model_call %s", json.dumps(meta, ensure_ascii=False))
