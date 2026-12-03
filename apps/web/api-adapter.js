const API_TIMEOUT_MS = 12000;
const MODEL_REQUEST_TIMEOUT_MS = 40000;

function responseMeta(path, started, mode) {
  return {
    path,
    endpoint: path.startsWith("/mock-contract.json") ? "Mock 合同夹具" : `同源 ${path}`,
    mode,
    duration_ms: Math.round(performance.now() - started)
  };
}

function networkError(error) {
  if (error.name === "AbortError") {
    return Object.assign(new Error("请求超时，请检查本地服务"), { kind: "network" });
  }
  if (error instanceof TypeError) {
    return Object.assign(new Error("无法连接本地配餐服务"), { kind: "network" });
  }
  return error;
}

async function readJSONResponse(response, path, started, mode) {
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw Object.assign(new Error("服务返回了无法解析的响应"), { kind: "protocol" });
  }
  if (!response.ok) {
    const message = payload?.error?.message || `请求失败（HTTP ${response.status}）`;
    throw Object.assign(new Error(message), {
      kind: response.status >= 500 ? "service" : "input",
      status: response.status,
      code: payload?.error?.code || null
    });
  }
  return { payload, meta: responseMeta(path, started, mode) };
}

async function requestJSON(path, body = null, method = "GET", timeoutMs = API_TIMEOUT_MS) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  const started = performance.now();
  try {
    const response = await fetch(path, {
      method,
      cache: "no-store",
      headers: body === null ? undefined : { "Content-Type": "application/json" },
      body: body === null ? undefined : JSON.stringify(body),
      signal: controller.signal
    });
    return await readJSONResponse(response, path, started, "http");
  } catch (error) {
    throw networkError(error);
  } finally {
    clearTimeout(timeout);
  }
}

function clone(value) {
  return structuredClone(value);
}

export function createApiAdapter({ mode = "http", fixtureUrl = "/mock-contract.json" } = {}) {
  let currentMode = mode === "mock" ? "mock" : "http";
  let fixturePromise = null;

  async function fixture() {
    if (!fixturePromise) {
      fixturePromise = fetch(fixtureUrl, { cache: "no-store" })
        .then((response) => readJSONResponse(response, fixtureUrl, performance.now(), "mock"))
        .then(({ payload }) => {
          if (payload?.fixture !== true) {
            throw Object.assign(new Error("Mock 合同缺少 fixture=true"), { kind: "protocol" });
          }
          return payload;
        })
        .catch((error) => {
          fixturePromise = null;
          throw networkError(error);
        });
    }
    return fixturePromise;
  }

  async function mocked(selector) {
    const started = performance.now();
    const data = clone(await fixture());
    const payload = clone(selector(data));
    await new Promise((resolve) => setTimeout(resolve, 120));
    return {
      payload,
      meta: responseMeta(`${fixtureUrl}#mock`, started, "mock")
    };
  }

  return {
    get mode() {
      return currentMode;
    },
    setMode(nextMode) {
      currentMode = nextMode === "mock" ? "mock" : "http";
    },
    isMock() {
      return currentMode === "mock";
    },
    async status() {
      if (currentMode === "mock") return mocked((data) => data.status);
      return requestJSON("/api/status");
    },
    async menu() {
      if (currentMode === "mock") return mocked((data) => data.menu);
      return requestJSON("/api/menu");
    },
    async plan(payload) {
      if (currentMode === "mock") {
        return mocked((data) => {
          if ((payload.excluded_ids || []).includes("demo-combo")) {
            return {
              status: "infeasible",
              mode: "rule",
              plans: [],
              events: [],
              warnings: ["Mock 合同只有一个套餐，排除后没有替代餐盘。"]
            };
          }
          return data.plan.response;
        });
      }
      return requestJSON("/api/plan", payload, "POST");
    },
    async chat(payload) {
      if (currentMode === "mock") {
        return mocked((data) => ({
          ...data.chat.response,
          warnings: ["Mock 合同示例：不调用真实对话模型。"]
        }));
      }
      return requestJSON("/api/chat", payload, "POST", MODEL_REQUEST_TIMEOUT_MS);
    },
    async knowledge(question) {
      if (currentMode === "mock") {
        throw new Error("请切回真实 HTTP 后查询正式知识库。");
      }
      return requestJSON("/api/knowledge", { question }, "POST", MODEL_REQUEST_TIMEOUT_MS);
    },
    async preview(image) {
      if (currentMode === "mock") {
        return mocked((data) => ({
          ...data.menu_preview,
          warnings: [`Mock 合同示例：未识别文件 ${image.name || "image"}。`]
        }));
      }
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
      const started = performance.now();
      const form = new FormData();
      form.append("image", image, image.name || "menu-image");
      try {
        const response = await fetch("/api/menu-preview", {
          method: "POST",
          cache: "no-store",
          body: form,
          signal: controller.signal
        });
        return await readJSONResponse(response, "/api/menu-preview", started, "http");
      } catch (error) {
        throw networkError(error);
      } finally {
        clearTimeout(timeout);
      }
    }
  };
}
