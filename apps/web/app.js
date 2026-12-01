const API_TIMEOUT_MS = 12000;
const RECORDS_KEY = "nutricampus.task-011.records.v1";

const ICON_PATHS = {
  activity: '<path d="M3 12h4l2-7 4 14 2-7h6"/>',
  alert: '<path d="M12 9v4"/><path d="M12 17h.01"/><path d="m10.3 3.8-8 13.8A2 2 0 0 0 4 20.6h16a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/>',
  "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  "arrow-up": '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
  bowl: '<path d="M4 11h16"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M8 7c0-1 1-2 2-2"/><path d="M13 7c0-1 1-2 2-2"/>',
  check: '<path d="m20 6-11 11-5-5"/>',
  "chevron-down": '<path d="m6 9 6 6 6-6"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
  dumbbell: '<path d="m6.5 6.5 11 11"/><path d="m21 21-1-1"/><path d="m3 3 1 1"/><path d="m18 22 4-4"/><path d="m2 6 4-4"/><path d="m3 10 7-7"/><path d="m14 21 7-7"/>',
  egg: '<path d="M12 22c4 0 7-3.6 7-8.1C19 8.7 15.9 2 12 2S5 8.7 5 13.9C5 18.4 8 22 12 22Z"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.1 2.3c-.9.6-1.5 1.1-1.5 2.2"/><path d="M12 17h.01"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
  leaf: '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5.2 19 3 21 2c0 2-1.4 8-4 12-2 3-4 5-6 6Z"/><path d="M2 21c3.5-7 7-11 14-14"/>',
  menu: '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h10"/>',
  mushroom: '<path d="M4 13a8 8 0 0 1 16 0Z"/><path d="M9 13v5a3 3 0 0 0 6 0v-5"/>',
  notebook: '<path d="M6 3h13a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M8 3v18"/><path d="M12 8h5"/><path d="M12 12h5"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
  route: '<circle cx="6" cy="19" r="3"/><path d="M9 19h6a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h4"/><circle cx="18" cy="7" r="3"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  "shield-check": '<path d="M20 13c0 5-3.5 7.5-8 9-4.5-1.5-8-4-8-9V5l8-3 8 3Z"/><path d="m8.5 12 2.3 2.3 4.7-5"/>',
  sliders: '<path d="M4 5h8"/><path d="M16 5h4"/><path d="M14 3v4"/><path d="M4 12h2"/><path d="M10 12h10"/><path d="M8 10v4"/><path d="M4 19h10"/><path d="M18 19h2"/><path d="M16 17v4"/>',
  sparkles: '<path d="m12 3-1.2 3.2L8 7.5l2.8 1.3L12 12l1.2-3.2L16 7.5l-2.8-1.3Z"/><path d="m5 14-.8 2.2L2 17l2.2.8L5 20l.8-2.2L8 17l-2.2-.8Z"/><path d="m19 14-.8 2.2L16 17l2.2.8L19 20l.8-2.2L22 17l-2.2-.8Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.9 4.9 1.4 1.4"/><path d="m17.7 17.7 1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m4.9 19.1 1.4-1.4"/><path d="m17.7 6.3 1.4-1.4"/>',
  swap: '<path d="M7 4 3 8l4 4"/><path d="M3 8h13a4 4 0 0 1 4 4"/><path d="m17 20 4-4-4-4"/><path d="M21 16H8a4 4 0 0 1-4-4"/>',
  utensils: '<path d="M4 3v7"/><path d="M8 3v7"/><path d="M4 7h4"/><path d="M6 10v11"/><path d="M15 3v18"/><path d="M15 3c4 1 4 7 0 8"/>',
  wand: '<path d="m15 4 1 2 2 1-2 1-1 2-1-2-2-1 2-1Z"/><path d="m5 19 9-9"/><path d="m4 14 .7 1.3L6 16l-1.3.7L4 18l-.7-1.3L2 16l1.3-.7Z"/>',
  wheat: '<path d="M12 21V8"/><path d="M12 8c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 8c0-3-2-5-4-5 0 3 2 5 4 5Z"/><path d="M12 13c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 13c0-3-2-5-4-5 0 3 2 5 4 5Z"/><path d="M12 18c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 18c0-3-2-5-4-5 0 3 2 5 4 5Z"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'
};

const GOAL_LABELS = {
  balanced: "日常均衡",
  strength: "力量训练",
  activity: "活动日"
};

const TASTE_LABELS = {
  all: "都可以",
  mild: "不吃辣",
  spicy: "想吃辣"
};

const PREF_LABELS = {
  noEgg: "不吃蛋",
  noMeat: "不吃肉",
  noMushroom: "不吃菌菇"
};

const NUTRIENT_LABELS = {
  protein: "蛋白质",
  carbs: "碳水",
  fiber: "膳食纤维",
  fat: "脂肪"
};

const CATEGORY_STYLE = {
  "主食": { icon: "wheat", bg: "#f8f0db", color: "#93681c", accent: "#f1d784" },
  "配菜": { icon: "utensils", bg: "#f9ebe6", color: "#a46145", accent: "#e9b7a5" },
  "蔬菜": { icon: "leaf", bg: "#e9f3e9", color: "#4d7d51", accent: "#b7d9ad" },
  "套餐": { icon: "bowl", bg: "#eaf0f4", color: "#567389", accent: "#bfd2de" }
};

const state = {
  connection: "loading",
  status: null,
  menu: [],
  conditions: {
    budget_fen: 2000,
    canteen: "",
    taste: "all",
    goal: "balanced",
    prefs: [],
    excluded_ids: [],
    previous_ids: []
  },
  result: null,
  currentPlan: null,
  selectedPlanIndex: 0,
  preview: null,
  busy: false,
  requestSequence: 0,
  lastRequest: null,
  manualSwapTargetId: null,
  records: loadRecords()
};

const dom = {};

function escapeHTML(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function icon(name, label = "") {
  const path = ICON_PATHS[name] || ICON_PATHS.info;
  const aria = label ? `role="img" aria-label="${escapeHTML(label)}"` : 'aria-hidden="true"';
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" ${aria}>${path}</svg>`;
}

function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((node) => {
    if (node.dataset.iconReady === "true") return;
    node.innerHTML = icon(node.dataset.icon);
    node.dataset.iconReady = "true";
  });
}

function formatFen(value) {
  const fen = Number(value);
  if (!Number.isFinite(fen)) return "未知";
  return (fen / 100).toFixed(fen % 100 === 0 ? 0 : 2);
}

function formatDateTime(value = new Date()) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "long",
    day: "numeric",
    weekday: "short"
  }).format(value);
}

function formatFullDateTime(value = new Date()) {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(value);
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function requestJSON(path, options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), API_TIMEOUT_MS);
  const started = performance.now();
  try {
    const response = await fetch(path, {
      cache: "no-store",
      headers: options.body ? { "Content-Type": "application/json" } : undefined,
      ...options,
      signal: controller.signal
    });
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
    return {
      payload,
      meta: {
        path,
        duration_ms: Math.round(performance.now() - started)
      }
    };
  } catch (error) {
    if (error.name === "AbortError") {
      throw Object.assign(new Error("请求超时，请检查本地服务"), { kind: "network" });
    }
    if (error instanceof TypeError) {
      throw Object.assign(new Error("无法连接本地配餐服务"), { kind: "network" });
    }
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

function cacheDom() {
  const ids = [
    "today-date", "service-dot", "service-mini-title", "service-mini-copy", "service-pill",
    "offline-banner", "offline-retry", "retry-connection", "conditions-form", "custom-budget",
    "canteen-select", "goal-grid", "pref-chips", "condition-summary", "generate-button",
    "condition-hint", "results-content", "candidate-tabs", "menu-count", "menu-search",
    "menu-canteen", "menu-category", "menu-list", "menu-available-count", "assistant-mode",
    "assistant-thread", "quick-prompts", "swap-preview", "chat-form", "chat-input",
    "chat-submit", "assistant-footnote", "events-toggle", "events-content", "event-count",
    "events-empty", "events-list", "event-request-meta", "source-summary", "records-list",
    "help-button", "help-dialog", "help-close", "help-confirm", "toast-region"
  ];
  ids.forEach((id) => {
    dom[id] = document.getElementById(id);
  });
}

function bindEvents() {
  document.querySelectorAll("[data-view]").forEach((button) => {
    button.addEventListener("click", () => switchView(button.dataset.view));
  });
  document.querySelectorAll("[data-view-link]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      switchView(button.dataset.viewLink);
    });
  });

  document.querySelectorAll("[data-budget]").forEach((button) => {
    button.addEventListener("click", () => {
      state.conditions.budget_fen = Number(button.dataset.budget);
      dom["custom-budget"].value = formatFen(state.conditions.budget_fen).padStart(2, "0");
      selectBudgetButton(button);
      renderConditionSummary();
    });
  });

  dom["custom-budget"].addEventListener("input", () => {
    const yuan = Number(dom["custom-budget"].value);
    if (Number.isFinite(yuan) && yuan > 0) {
      state.conditions.budget_fen = Math.round(yuan * 100);
    }
    selectBudgetButton(null);
    renderConditionSummary();
  });

  dom["canteen-select"].addEventListener("change", () => {
    state.conditions.canteen = dom["canteen-select"].value;
    renderConditionSummary();
  });

  document.querySelectorAll("[data-taste]").forEach((button) => {
    button.addEventListener("click", () => {
      state.conditions.taste = button.dataset.taste;
      document.querySelectorAll("[data-taste]").forEach((candidate) => {
        candidate.classList.toggle("is-selected", candidate === button);
      });
      renderConditionSummary();
    });
  });

  document.querySelectorAll("[data-goal]").forEach((button) => {
    button.addEventListener("click", () => {
      state.conditions.goal = button.dataset.goal;
      document.querySelectorAll("[data-goal]").forEach((candidate) => {
        const selected = candidate === button;
        candidate.classList.toggle("is-selected", selected);
        candidate.setAttribute("aria-pressed", String(selected));
      });
      renderConditionSummary();
    });
  });

  document.querySelectorAll("[data-pref]").forEach((button) => {
    button.addEventListener("click", () => {
      const pref = button.dataset.pref;
      const selected = !state.conditions.prefs.includes(pref);
      state.conditions.prefs = selected
        ? [...state.conditions.prefs, pref]
        : state.conditions.prefs.filter((item) => item !== pref);
      button.setAttribute("aria-pressed", String(selected));
      renderConditionSummary();
    });
  });

  dom["conditions-form"].addEventListener("submit", (event) => {
    event.preventDefault();
    generatePlan();
  });

  [dom["offline-retry"], dom["retry-connection"], dom["service-pill"]].forEach((button) => {
    button.addEventListener("click", initializeApp);
  });

  dom["candidate-tabs"].addEventListener("click", (event) => {
    const button = event.target.closest("[data-plan-index]");
    if (!button || !state.result?.plans) return;
    selectPlan(Number(button.dataset.planIndex));
  });

  dom["results-content"].addEventListener("click", async (event) => {
    const action = event.target.closest("[data-action]")?.dataset.action;
    if (!action) return;
    if (action === "retry-plan") {
      generatePlan();
    } else if (action === "loosen-budget") {
      const next = state.conditions.budget_fen < 3000 ? state.conditions.budget_fen + 500 : 5000;
      state.conditions.budget_fen = Math.min(next, 100000);
      dom["custom-budget"].value = formatFen(state.conditions.budget_fen);
      selectBudgetButton(document.querySelector(`[data-budget="${state.conditions.budget_fen}"]`));
      renderConditionSummary();
      generatePlan();
    } else if (action === "clear-prefs") {
      state.conditions.prefs = [];
      document.querySelectorAll("[data-pref]").forEach((button) => button.setAttribute("aria-pressed", "false"));
      renderConditionSummary();
      generatePlan();
    } else if (action === "choose-swap") {
      const dishId = event.target.closest("[data-dish-id]")?.dataset.dishId;
      const dish = state.currentPlan?.items?.find((item) => item.id === dishId);
      if (!dish) return;
      state.manualSwapTargetId = dish.id;
      dom["chat-input"].value = `换掉${dish.name}`;
      dom["chat-input"].focus();
      dom["chat-input"].scrollIntoView({ behavior: "smooth", block: "center" });
    } else if (action === "save-plan") {
      saveCurrentPlan();
    }
  });

  dom["quick-prompts"].addEventListener("click", (event) => {
    const button = event.target.closest("[data-prompt]");
    if (!button) return;
    state.manualSwapTargetId = null;
    dom["chat-input"].value = button.dataset.prompt;
    dom["chat-input"].focus();
  });

  dom["chat-form"].addEventListener("submit", (event) => {
    event.preventDefault();
    previewSwap(dom["chat-input"].value);
  });

  dom["chat-input"].addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      dom["chat-form"].requestSubmit();
    }
  });

  dom["swap-preview"].addEventListener("click", (event) => {
    const action = event.target.closest("[data-swap-action]")?.dataset.swapAction;
    if (action === "apply") applySwap();
    if (action === "cancel") cancelSwap();
  });

  dom["events-toggle"].addEventListener("click", () => {
    const expanded = dom["events-toggle"].getAttribute("aria-expanded") === "true";
    dom["events-toggle"].setAttribute("aria-expanded", String(!expanded));
    dom["events-content"].hidden = expanded;
  });

  dom["menu-search"].addEventListener("input", renderMenu);
  dom["menu-canteen"].addEventListener("change", renderMenu);
  dom["menu-category"].addEventListener("change", renderMenu);

  dom["records-list"].addEventListener("click", (event) => {
    const action = event.target.closest("[data-record-action]")?.dataset.recordAction;
    if (action === "remove") {
      const id = event.target.closest("[data-record-id]")?.dataset.recordId;
      removeRecord(id);
    }
  });

  dom["help-button"].addEventListener("click", () => {
    if (typeof dom["help-dialog"].showModal === "function") {
      dom["help-dialog"].showModal();
    } else {
      dom["help-dialog"].setAttribute("open", "");
    }
  });
  [dom["help-close"], dom["help-confirm"]].forEach((button) => {
    button.addEventListener("click", () => dom["help-dialog"].close());
  });
  dom["help-dialog"].addEventListener("click", (event) => {
    if (event.target === dom["help-dialog"]) dom["help-dialog"].close();
  });

  window.addEventListener("hashchange", () => {
    const view = location.hash.replace("#", "");
    if (["plan", "menu", "records"].includes(view)) switchView(view, false);
  });
  window.addEventListener("online", () => {
    if (state.connection === "offline") initializeApp();
  });
}

function selectBudgetButton(button) {
  document.querySelectorAll("[data-budget]").forEach((candidate) => {
    candidate.classList.toggle("is-selected", candidate === button);
  });
}

function renderConditionSummary() {
  const conditions = state.conditions;
  const canteen = conditions.canteen || "所有食堂";
  const prefs = conditions.prefs.length
    ? conditions.prefs.map((pref) => PREF_LABELS[pref]).join("、")
    : "无额外限制";
  dom["condition-summary"].innerHTML = `
    <span class="summary-prefix">当前条件</span>
    <span class="summary-chip">${escapeHTML(`¥${formatFen(conditions.budget_fen)} 以内`)}</span>
    <span class="summary-chip">${escapeHTML(canteen)}</span>
    <span class="summary-chip">${escapeHTML(TASTE_LABELS[conditions.taste])}</span>
    <span class="summary-chip">${escapeHTML(GOAL_LABELS[conditions.goal])}</span>
    <span class="summary-chip">${escapeHTML(prefs)}</span>
  `;
  dom["condition-hint"].textContent = state.connection === "offline"
    ? "服务未连接，恢复连接后才能生成真实餐盘。"
    : "将选择同一食堂、未售罄且不超预算的组合。";
}

function getConditionsPayload(extra = {}) {
  return {
    budget_fen: state.conditions.budget_fen,
    canteen: state.conditions.canteen,
    taste: state.conditions.taste,
    goal: state.conditions.goal,
    prefs: [...state.conditions.prefs],
    excluded_ids: [...state.conditions.excluded_ids],
    previous_ids: [...state.conditions.previous_ids],
    ...extra
  };
}

function setBusy(busy, label = "生成我的午餐") {
  state.busy = busy;
  dom["generate-button"].disabled = busy || state.connection === "offline";
  dom["generate-button"].classList.toggle("is-loading", busy);
  dom["generate-button"].querySelector("span:nth-child(2)").textContent = busy ? "正在核验条件…" : label;
  dom["chat-submit"].disabled = busy || !state.currentPlan;
}

function setConnection(mode, status = null) {
  state.connection = mode;
  if (status) state.status = status;
  const online = mode === "online";
  const label = online
    ? (status?.model_configured ? "服务在线 · 对话可用" : "服务在线 · 规则模式")
    : mode === "offline" ? "服务未连接" : "连接中";

  dom["service-dot"].className = `service-dot ${online ? "is-online" : mode === "offline" ? "is-offline" : ""}`;
  dom["service-mini-title"].textContent = online ? "配餐服务在线" : mode === "offline" ? "配餐服务离线" : "正在连接";
  dom["service-mini-copy"].textContent = online
    ? `API v${status?.api_version || "?"} · ${status?.model_configured ? "文本模型已配置" : "文本模型未配置，使用规则回退"}`
    : mode === "offline" ? "菜单和配餐请求不可用" : "检查本地菜单与配餐服务";
  dom["service-pill"].classList.toggle("is-online", online);
  dom["service-pill"].classList.toggle("is-offline", mode === "offline");
  dom["service-pill"].querySelector("span:last-child").textContent = label;
  dom["offline-banner"].hidden = mode !== "offline";
  dom["assistant-mode"].textContent = online
    ? (status?.model_configured ? "对话可用" : "规则回退")
    : mode === "offline" ? "离线" : "检查中";
  dom["assistant-footnote"].textContent = online
    ? (status?.model_configured
      ? "自然语言请求发送至 /api/chat；预览确认后才会改变当前餐盘。"
      : "服务端未配置文本模型。自然语言请求仍会发送，未确认时明确回退为菜单匹配与规则配餐。")
    : mode === "offline"
      ? "无法连接 /api，换菜与事件时间线保持不可用。"
      : "正在读取服务配置。";
  dom["generate-button"].disabled = state.busy || mode === "offline";
  dom["chat-submit"].disabled = state.busy || !state.currentPlan || mode === "offline";
  renderConditionSummary();
}

function populateCanteens() {
  const canteens = [...new Set(state.menu.map((dish) => dish.canteen).filter(Boolean))].sort();
  const options = canteens.map((canteen) => `<option value="${escapeHTML(canteen)}">${escapeHTML(canteen)}</option>`).join("");
  dom["canteen-select"].innerHTML = `<option value="">所有食堂</option>${options}`;
  dom["menu-canteen"].innerHTML = `<option value="">全部食堂</option>${options}`;
  if (canteens.includes(state.conditions.canteen)) {
    dom["canteen-select"].value = state.conditions.canteen;
  }
}

async function initializeApp() {
  if (state.busy) return;
  setConnection("loading");
  setBusy(true, "重新连接");
  try {
    const [statusResponse, menuResponse] = await Promise.all([
      requestJSON("/api/status"),
      requestJSON("/api/menu")
    ]);
    const menu = menuResponse.payload?.dishes;
    if (!Array.isArray(menu)) {
      throw Object.assign(new Error("菜单响应缺少 dishes 数组"), { kind: "protocol" });
    }
    state.menu = menu;
    setConnection("online", statusResponse.payload);
    populateCanteens();
    dom["menu-count"].textContent = String(menu.length);
    dom["menu-available-count"].textContent = String(menu.filter((dish) => dish.available === true).length);
    renderMenu();
    renderSourceSummary();
    if (!state.currentPlan) {
      await generatePlan({ auto: true });
    } else {
      renderResults();
    }
    setBusy(false);
  } catch (error) {
    setConnection("offline");
    showToast(error.message, "error");
    renderError(error, { auto: true });
    setBusy(false);
  }
}

async function generatePlan({ auto = false } = {}) {
  if (state.busy && !auto) return;
  if (state.connection === "offline") {
    showToast("配餐服务未连接，请先启动并检查本地 API。", "error");
    return;
  }
  const yuan = Number(dom["custom-budget"].value);
  if (!Number.isFinite(yuan) || yuan <= 0 || yuan > 1000) {
    showToast("预算应在 ¥0.01 至 ¥1000 之间。", "error");
    dom["custom-budget"].focus();
    return;
  }
  state.conditions.budget_fen = Math.round(yuan * 100);
  state.conditions.previous_ids = [];
  state.conditions.excluded_ids = [];
  state.manualSwapTargetId = null;
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  setBusy(true);
  const requestId = ++state.requestSequence;
  try {
    const payload = getConditionsPayload();
    const { payload: result, meta } = await requestJSON("/api/plan", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    if (!["ok", "infeasible", "needs_clarification", "degraded"].includes(result?.status)) {
      throw Object.assign(new Error("配餐响应状态无法识别"), { kind: "protocol" });
    }
    if (requestId !== state.requestSequence) return;
    state.result = result;
    state.selectedPlanIndex = 0;
    state.currentPlan = result.plans?.[0] || null;
    state.lastRequest = { ...meta, endpoint: "POST /api/plan", at: new Date(), payload };
    renderResults();
    renderEvents(result.events || [], state.lastRequest);
    renderSourceSummary();
    if (result.status === "degraded") {
      appendAssistantMessage(`配餐服务处于降级模式：${(result.warnings || []).join("；") || "请核对当前条件。"}`);
    } else if (!auto) {
      showToast("餐盘已根据当前条件重新生成。");
    }
  } catch (error) {
    state.currentPlan = null;
    state.result = null;
    renderError(error);
    if (error.kind === "network") setConnection("offline");
    showToast(error.message, "error");
  } finally {
    if (requestId === state.requestSequence) setBusy(false);
  }
}

function selectPlan(index) {
  if (!state.result?.plans?.[index]) return;
  state.selectedPlanIndex = index;
  state.currentPlan = state.result.plans[index];
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  renderResults();
}

function renderResults() {
  const result = state.result;
  if (!result) {
    dom["candidate-tabs"].innerHTML = "";
    return;
  }
  if (!result.plans?.length) {
    dom["candidate-tabs"].innerHTML = "";
    renderPlanState(result);
    return;
  }
  dom["candidate-tabs"].innerHTML = result.plans.map((_, index) => `
    <button class="candidate-tab ${index === state.selectedPlanIndex ? "is-selected" : ""}"
      type="button" role="tab" aria-selected="${index === state.selectedPlanIndex}"
      data-plan-index="${index}">0${index + 1}</button>
  `).join("");
  dom["candidate-tabs"].setAttribute("aria-label", `共 ${result.plans.length} 个候选餐盘`);
  dom["results-content"].innerHTML = renderPlanCard(state.currentPlan || result.plans[0], result);
  hydrateIcons(dom["results-content"]);
  dom["chat-submit"].disabled = state.busy || state.connection === "offline";
}

function renderPlanCard(plan, result) {
  if (!plan || !Array.isArray(plan.items)) {
    return renderErrorState("方案数据不完整", "服务端返回的方案缺少菜品明细，请重新生成。", "retry-plan");
  }
  const mealBudget = state.conditions.budget_fen;
  const budgetLeft = Math.max(0, mealBudget - Number(plan.price_fen || 0));
  const warnings = [...(result.warnings || [])];
  const isSaved = isCurrentPlanSaved(plan);
  const nutritionMethod = nutritionMethodLabel(plan.nutrition?.method);
  const dishes = plan.items.map(renderDishRow).join("");
  const candidateLabel = result.plans?.length > 1
    ? `候选 ${state.selectedPlanIndex + 1} / ${result.plans.length}`
    : "推荐餐盘";

  return `
    <article class="plan-card" aria-label="${escapeHTML(candidateLabel)}">
      <div class="plan-top">
        <div>
          <div class="plan-label">${escapeHTML(candidateLabel)} · ${escapeHTML(result.mode === "live_model" ? "模型参与" : "规则核验")}</div>
          <h3 class="plan-title">${escapeHTML(plan.title || plan.items.map((item) => item.name).join(" · "))}</h3>
          <p class="plan-reason">${escapeHTML(plan.reason || "依据当前预算、食堂与供应条件生成。")}</p>
        </div>
        <div class="price-badge" aria-label="本餐总价 ${escapeHTML(formatFen(plan.price_fen))} 元">
          <small>本餐合计</small>
          <strong>¥${escapeHTML(formatFen(plan.price_fen))}</strong>
          <span>余 ¥${escapeHTML(formatFen(budgetLeft))}</span>
        </div>
      </div>

      <div class="dish-list">${dishes}</div>

      <div class="plan-detail">
        <section aria-labelledby="nutrition-heading">
          <div class="detail-title">
            <strong id="nutrition-heading">营养区间</strong>
            <span>${escapeHTML(nutritionMethod)}</span>
          </div>
          <div class="nutrition-list">
            ${renderNutrition(plan.nutrition)}
          </div>
        </section>
        <section aria-labelledby="constraint-heading">
          <div class="detail-title">
            <strong id="constraint-heading">约束核对</strong>
            <span>服务端结果</span>
          </div>
          <div class="constraint-list">
            <div class="constraint-item">${icon("check")} 同食堂与预算已核验</div>
            <div class="constraint-item">${icon("check")} ${escapeHTML(TASTE_LABELS[state.conditions.taste])} · ${escapeHTML(GOAL_LABELS[state.conditions.goal])}</div>
            <div class="constraint-item">${icon("database")} 金额来自服务端，不做前端重算覆盖</div>
          </div>
          ${warnings.length ? `<div class="plan-warnings">${icon("info")}<span>${escapeHTML(warnings.join("；"))}</span></div>` : ""}
        </section>
      </div>

      <div class="plan-actions">
        <button class="button button-primary" type="button" data-action="save-plan" ${isSaved ? "disabled" : ""}>
          ${icon(isSaved ? "check" : "notebook")}
          <span>${isSaved ? "已记入今天" : "记入今天"}</span>
        </button>
        <button class="button button-secondary" type="button" data-action="choose-swap">
          ${icon("swap")}
          <span>换一道菜</span>
        </button>
        <details class="source-disclosure">
          <summary>查看来源说明</summary>
          <div>${escapeHTML(buildSourceDisclosure(plan))}</div>
        </details>
      </div>
    </article>
  `;
}

function renderDishRow(dish) {
  const style = CATEGORY_STYLE[dish.category] || CATEGORY_STYLE["配菜"];
  const origin = dish.origin === "demo" ? "演示数据" : dish.origin === "collected" ? "已采集" : "来源未知";
  const originClass = ["demo", "collected"].includes(dish.origin) ? dish.origin : "unknown";
  const spicy = dish.spicy === true ? "辣" : dish.spicy === false ? "不辣" : "辣度未知";
  const meat = dish.meat === true ? "含肉" : dish.meat === false ? "不含肉" : "肉料未知";
  const spicyClass = dish.spicy === null || dish.spicy === undefined ? "unknown-mark" : "";
  const meatClass = dish.meat === null || dish.meat === undefined ? "unknown-mark" : "";
  return `
    <div class="dish-row" data-dish-id="${escapeHTML(dish.id)}">
      <span class="dish-visual" style="--dish-bg:${style.bg};--dish-color:${style.color};--dish-accent:${style.accent}" aria-hidden="true">
        ${icon(style.icon)}
      </span>
      <div class="dish-copy">
        <div class="dish-name-line">
          <strong class="dish-name">${escapeHTML(dish.name)}</strong>
          <span class="category-tag">${escapeHTML(dish.category)}</span>
          <span class="evidence-tag ${originClass}">${escapeHTML(origin)}</span>
        </div>
        <div class="dish-meta">
          <span>${icon("bowl")} ${escapeHTML(dish.window)}</span>
          <span>${escapeHTML(dish.canteen)}</span>
          <span class="${spicyClass}">${escapeHTML(spicy)}</span>
          <span class="${meatClass}">${escapeHTML(meat)}</span>
        </div>
      </div>
      <span class="dish-price">¥${escapeHTML(formatFen(dish.price_fen))}</span>
      <button class="swap-dish-button" type="button" data-action="choose-swap" aria-label="换掉${escapeHTML(dish.name)}">
        ${icon("swap")}<span>换</span>
      </button>
    </div>
  `;
}

function renderNutrition(nutrition) {
  const values = ["protein", "carbs", "fiber", "fat"].map((key) => {
    const range = nutrition?.[key];
    return Array.isArray(range) && range.length === 2 && range.every(Number.isFinite)
      ? { key, range, known: true }
      : { key, range: null, known: false };
  });
  const maximum = Math.max(10, ...values.filter((item) => item.known).map((item) => item.range[1]));
  return values.map(({ key, range, known }) => {
    if (!known) {
      return `
        <div class="nutrition-row">
          <span class="nutrition-label">${NUTRIENT_LABELS[key]}</span>
          <span class="range-track"><span class="range-fill unknown"></span></span>
          <span class="nutrition-value unknown-mark">未知</span>
        </div>
      `;
    }
    const width = Math.max(3, Math.min(100, (range[1] / maximum) * 100));
    return `
      <div class="nutrition-row">
        <span class="nutrition-label">${NUTRIENT_LABELS[key]}</span>
        <span class="range-track" aria-label="${NUTRIENT_LABELS[key]} ${range[0]} 至 ${range[1]} 克"><span class="range-fill" style="width:${width.toFixed(1)}%"></span></span>
        <span class="nutrition-value">${range[0]}–${range[1]} g</span>
      </div>
    `;
  }).join("");
}

function nutritionMethodLabel(method) {
  if (method === "template_demo") return "演示模板估算";
  if (method === "recipe_estimate") return "配方估算";
  return "来源未知";
}

function renderPlanState(result) {
  const warnings = (result.warnings || []).join("；");
  if (result.status === "infeasible") {
    dom["results-content"].innerHTML = `
      <div class="infeasible-state">
        <span class="state-icon">${icon("alert")}</span>
        <h3>当前条件下没有可行餐盘</h3>
        <p>${escapeHTML(warnings || "预算、食堂、供应和偏好可能共同限制了候选范围。")}</p>
        <div class="state-actions">
          <button class="button button-primary" type="button" data-action="loosen-budget">${icon("arrow-right")} 提高预算 ¥5</button>
          <button class="button button-secondary" type="button" data-action="clear-prefs">清除饮食偏好</button>
        </div>
      </div>
    `;
    hydrateIcons(dom["results-content"]);
    state.currentPlan = null;
    return;
  }
  dom["results-content"].innerHTML = `
    <div class="empty-state">
      <span class="state-icon">${icon("info")}</span>
      <h3>${result.status === "needs_clarification" ? "还需要确认条件" : "暂未生成餐盘"}</h3>
      <p>${escapeHTML(warnings || "服务已完成请求，但没有返回餐盘。")}</p>
      <div class="state-actions"><button class="button button-primary" type="button" data-action="retry-plan">重新生成</button></div>
    </div>
  `;
  hydrateIcons(dom["results-content"]);
  state.currentPlan = null;
}

function renderError(error, { auto = false } = {}) {
  dom["candidate-tabs"].innerHTML = "";
  dom["results-content"].innerHTML = renderErrorState(
    error.kind === "network" ? "无法连接配餐服务" : "配餐请求未完成",
    error.message || "请检查本地服务后重试。",
    "retry-plan",
    auto ? "真实状态 · 未加载演示结果" : "接口错误"
  );
  hydrateIcons(dom["results-content"]);
}

function renderErrorState(title, message, action, tag = "需要处理") {
  return `
    <div class="error-state">
      <span class="state-icon">${icon("alert")}</span>
      <span class="step-kicker">${escapeHTML(tag)}</span>
      <h3>${escapeHTML(title)}</h3>
      <p>${escapeHTML(message)}</p>
      <div class="state-actions"><button class="button button-primary" type="button" data-action="${escapeHTML(action)}">${icon("refresh")} 重新尝试</button></div>
    </div>
  `;
}

function renderEvents(events, meta) {
  const actualEvents = Array.isArray(events) ? events : [];
  dom["event-count"].textContent = `${actualEvents.length} 个事件`;
  dom["events-empty"].hidden = actualEvents.length > 0;
  dom["events-list"].innerHTML = actualEvents.map((event) => {
    const status = ["started", "completed", "failed", "skipped"].includes(event.status)
      ? event.status
      : "unknown";
    const statusLabel = {
      started: "STARTED",
      completed: "DONE",
      failed: "FAILED",
      skipped: "SKIPPED",
      unknown: "UNKNOWN"
    }[status];
    const eventIcon = status === "failed" ? "alert" : status === "skipped" ? "info" : "check";
    return `
      <li class="timeline-item">
        <span class="event-icon ${status}">${icon(eventIcon)}</span>
        <div class="event-copy">
          <div class="event-title-line">
            <strong>${escapeHTML(event.node || "unknown")}</strong>
            <span class="event-status ${status}">${statusLabel}</span>
          </div>
          <p>${escapeHTML(event.detail || "服务端未提供详情")}</p>
        </div>
      </li>
    `;
  }).join("");
  hydrateIcons(dom["events-list"]);
  if (meta) {
    dom["event-request-meta"].hidden = false;
    dom["event-request-meta"].textContent = [
      `${meta.endpoint} · ${formatFullDateTime(meta.at)}`,
      `本机观测耗时 ${meta.duration_ms} ms`,
      "事件内容直接来自服务端响应"
    ].join(" · ");
  } else {
    dom["event-request-meta"].hidden = true;
    dom["event-request-meta"].textContent = "";
  }
}

function renderSourceSummary() {
  if (!state.menu.length) {
    dom["source-summary"].textContent = "尚未读取菜单来源。";
    return;
  }
  const demoCount = state.menu.filter((dish) => dish.origin === "demo").length;
  const collectedCount = state.menu.filter((dish) => dish.origin === "collected").length;
  const parts = [];
  if (demoCount) parts.push(`${demoCount} 道为内置演示数据`);
  if (collectedCount) parts.push(`${collectedCount} 道为已采集数据`);
  if (!state.status?.model_configured) parts.push("文本模型未配置");
  dom["source-summary"].textContent = `${parts.join("，")}。未知配料和营养值保持未知。`;
}

function buildSourceDisclosure(plan) {
  const sources = plan.items.map((dish) => {
    const origin = dish.origin === "demo" ? "演示" : dish.origin === "collected" ? "采集" : "未知";
    return `${dish.name}：${origin} / ${dish.source || "来源未提供"}`;
  });
  return sources.join("\n");
}

function appendMessage(role, html, loading = false) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role === "user" ? "message-user" : "message-assistant"}${loading ? " is-loading" : ""}`;
  wrapper.innerHTML = role === "user"
    ? `<div><p>${escapeHTML(html)}</p></div>`
    : `
      <span class="message-avatar" aria-hidden="true">${icon("sparkles")}</span>
      <div><p>${loading ? `<span class="typing-dots"><i></i><i></i><i></i></span><span>${escapeHTML(html)}</span>` : html}</p></div>
    `;
  dom["assistant-thread"].append(wrapper);
  dom["assistant-thread"].scrollTop = dom["assistant-thread"].scrollHeight;
  return wrapper;
}

function appendAssistantMessage(text) {
  appendMessage("assistant", escapeHTML(text));
}

function removeLoadingMessage(node) {
  if (node?.isConnected) node.remove();
}

async function previewSwap(rawText) {
  const text = rawText.trim();
  if (!text) {
    showToast("请先描述想换哪道菜。", "error");
    dom["chat-input"].focus();
    return;
  }
  if (state.connection === "offline") {
    showToast("换菜服务未连接，页面不会生成模拟预览。", "error");
    return;
  }
  if (!state.currentPlan) {
    showToast("请先生成一个当前餐盘，再预览换菜。", "error");
    return;
  }
  if (state.busy) return;

  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  appendMessage("user", text);
  const loading = appendMessage("assistant", "正在发送换菜请求…", true);
  dom["chat-input"].value = "";
  setBusy(true);
  const requestId = ++state.requestSequence;
  const basePlan = state.currentPlan;
  const chatPayload = getConditionsPayload({
    previous_ids: [...(basePlan.ids || [])],
    text
  });

  try {
    let chatResult;
    let chatMeta;
    try {
      const response = await requestJSON("/api/chat", {
        method: "POST",
        body: JSON.stringify(chatPayload)
      });
      chatResult = response.payload;
      chatMeta = response.meta;
    } catch (error) {
      if (error.kind === "network") setConnection("offline");
      chatResult = {
        status: "degraded",
        mode: "rule",
        plans: [],
        events: [],
        warnings: [error.message]
      };
      chatMeta = { path: "/api/chat", duration_ms: null };
    }

    if (chatResult.status === "ok" && chatResult.plans?.length) {
      const preview = createSwapPreview(chatResult, basePlan, text, {
        origin: "live_model",
        endpoint: "POST /api/chat",
        meta: chatMeta
      });
      showSwapPreview(preview);
      removeLoadingMessage(loading);
      appendAssistantMessage(`新餐盘已生成。价格${formatPriceDelta(preview.priceDelta)}，确认后才应用。`);
      renderEvents(chatResult.events || [], {
        ...chatMeta,
        endpoint: "POST /api/chat",
        at: new Date()
      });
      renderSourceSummary();
      return;
    }

    if (chatResult.status === "infeasible") {
      removeLoadingMessage(loading);
      appendAssistantMessage(`在当前条件下无法完成换菜。${(chatResult.warnings || []).join("；") || "可以尝试提高预算或减少限制。"}`);
      renderEvents(chatResult.events || [], {
        ...chatMeta,
        endpoint: "POST /api/chat",
        at: new Date()
      });
      return;
    }

    const target = inferSwapTarget(text, basePlan, state.menu, state.manualSwapTargetId);
    if (!target) {
      removeLoadingMessage(loading);
      const choices = basePlan.items.map((dish) => dish.name).join("、");
      appendAssistantMessage(`我还不能确定要换哪道菜。可以试试说“换掉${basePlan.items[0]?.name || "主食"}”。当前餐盘有：${choices}。`);
      renderEvents(chatResult.events || [], {
        ...chatMeta,
        endpoint: "POST /api/chat",
        at: new Date()
      });
      return;
    }

    const fallback = buildRuleFallbackPayload(chatPayload, basePlan, target, state.menu);
    const response = await requestJSON("/api/plan", {
      method: "POST",
      body: JSON.stringify(fallback)
    });
    if (requestId !== state.requestSequence) return;
    const planResult = response.payload;
    removeLoadingMessage(loading);

    if (planResult.status === "ok" && planResult.plans?.length) {
      const preview = createSwapPreview(planResult, basePlan, text, {
        origin: "rule_fallback",
        endpoint: "POST /api/plan",
        meta: response.meta,
        target
      });
      showSwapPreview(preview);
      const warning = chatResult.warnings?.[0] || "对话服务未启用";
      appendAssistantMessage(`${escapeHTML(warning)}，已明确降级为“${escapeHTML(target.dish.name)}”的规则换菜预览。事件来自本次 /api/plan 响应。`);
      renderEvents(planResult.events || [], {
        ...response.meta,
        endpoint: "POST /api/plan",
        at: new Date(),
        payload: fallback
      });
      state.result = planResult;
      state.selectedPlanIndex = 0;
      renderSourceSummary();
    } else {
      appendAssistantMessage(`当前规则下没有可行的换菜结果。${(planResult.warnings || []).join("；") || "请尝试放宽条件。"}`);
      renderEvents(planResult.events || [], {
        ...response.meta,
        endpoint: "POST /api/plan",
        at: new Date(),
        payload: fallback
      });
    }
  } catch (error) {
    removeLoadingMessage(loading);
    appendAssistantMessage(`换菜预览失败：${escapeHTML(error.message)}`);
    if (error.kind === "network") setConnection("offline");
    showToast(error.message, "error");
  } finally {
    if (requestId === state.requestSequence) setBusy(false);
    state.manualSwapTargetId = null;
  }
}

function inferSwapTarget(text, plan, menu, manualId = null) {
  if (!plan?.items?.length) return null;
  if (manualId) {
    const dish = plan.items.find((item) => item.id === manualId);
    if (dish) return { dish, reason: "manual", desiredTerm: null };
  }
  const sortedDishes = [...plan.items].sort((a, b) => b.name.length - a.name.length);
  const explicit = sortedDishes.find((dish) => text.includes(dish.name));
  if (explicit) return { dish: explicit, reason: "name", desiredTerm: desiredTermFromText(text) };

  if (/最贵|贵一点|省钱|便宜/.test(text)) {
    const dish = [...plan.items].sort((a, b) => Number(b.price_fen) - Number(a.price_fen))[0];
    return { dish, reason: "price", desiredTerm: null };
  }

  const categoryMatchers = [
    ["蔬菜", /蔬菜|时蔬|青菜|素菜/],
    ["主食", /主食|米饭|饭/],
    ["配菜", /配菜|荤菜|肉菜|蛋白质/]
  ];
  const category = categoryMatchers.find(([, pattern]) => pattern.test(text))?.[0];
  if (category) {
    const dish = plan.items.find((item) => item.category === category);
    if (dish) return { dish, reason: "category", desiredTerm: desiredTermFromText(text) };
  }

  const dishByName = menu.find((dish) => dish.available === true && text.includes(dish.name));
  if (dishByName) {
    const sameCategory = plan.items.find((item) => item.category === dishByName.category);
    if (sameCategory) return { dish: sameCategory, reason: "name", desiredTerm: dishByName.name };
  }
  return null;
}

function desiredTermFromText(text) {
  const candidates = ["鱼", "鸡", "鸭", "牛", "猪", "豆腐", "豆干", "蛋", "玉米", "红薯", "杂粮", "西兰花", "白菜", "生菜", "包菜", "南瓜", "胡萝卜", "蘑菇", "木耳"];
  return candidates.find((term) => text.includes(term)) || null;
}

function buildRuleFallbackPayload(chatPayload, plan, target, menu) {
  const remainingIds = plan.items
    .filter((dish) => dish.id !== target.dish.id)
    .map((dish) => dish.id);
  const excludedIds = new Set([
    ...(chatPayload.excluded_ids || []),
    target.dish.id
  ]);
  if (target.desiredTerm) {
    menu.forEach((dish) => {
      if (
        dish.available &&
        dish.category === target.dish.category &&
        dish.canteen === target.dish.canteen &&
        !dish.name.includes(target.desiredTerm)
      ) {
        excludedIds.add(dish.id);
      }
    });
  }
  return {
    ...chatPayload,
    previous_ids: remainingIds,
    excluded_ids: [...excludedIds]
  };
}

function createSwapPreview(result, beforePlan, text, context) {
  const afterPlan = result.plans?.[0];
  const beforeIds = new Set(beforePlan.ids || []);
  const afterIds = new Set(afterPlan?.ids || []);
  const removed = beforePlan.items.filter((dish) => !afterIds.has(dish.id));
  const added = (afterPlan?.items || []).filter((dish) => !beforeIds.has(dish.id));
  return {
    text,
    beforePlan,
    afterPlan,
    removed,
    added,
    priceDelta: Number(afterPlan.price_fen || 0) - Number(beforePlan.price_fen || 0),
    nutritionDelta: nutritionDelta(beforePlan.nutrition, afterPlan.nutrition),
    result,
    context
  };
}

function nutritionDelta(before, after) {
  const keys = ["protein", "carbs", "fiber", "fat"];
  const deltas = {};
  keys.forEach((key) => {
    const oldRange = before?.[key];
    const newRange = after?.[key];
    deltas[key] = Array.isArray(oldRange) && Array.isArray(newRange)
      ? [newRange[0] - oldRange[0], newRange[1] - oldRange[1]]
      : null;
  });
  return deltas;
}

function showSwapPreview(preview) {
  state.preview = preview;
  const beforeNames = preview.removed.map((dish) => dish.name).join("、") || "无";
  const afterNames = preview.added.map((dish) => dish.name).join("、") || "无";
  const mode = preview.context.origin === "live_model" ? "对话服务" : "规则回退";
  const proteinDelta = preview.nutritionDelta.protein;
  const proteinText = proteinDelta
    ? `${formatSigned(proteinDelta[0])}–${formatSigned(proteinDelta[1])} g`
    : "未知";
  dom["swap-preview"].innerHTML = `
    <div class="swap-preview-card">
      <div class="swap-preview-top">
        <strong>换菜预览</strong>
        <span class="swap-mode">${escapeHTML(mode)}</span>
      </div>
      <div class="swap-flow">
        <div class="swap-side"><small>替换前</small><strong>${escapeHTML(beforeNames)}</strong></div>
        ${icon("arrow-right")}
        <div class="swap-side"><small>替换后</small><strong>${escapeHTML(afterNames)}</strong></div>
      </div>
      <div class="swap-diff-grid">
        <div class="swap-diff"><small>价格差值</small><strong class="${priceDeltaClass(preview.priceDelta)}">${escapeHTML(formatPriceDelta(preview.priceDelta))}</strong></div>
        <div class="swap-diff"><small>蛋白质区间差值</small><strong>${escapeHTML(proteinText)}</strong></div>
      </div>
      <p class="swap-diff-note">新餐盘仍需通过服务端预算、供应和排除条件核验。营养区间不是“健康排名”。</p>
      <div class="swap-actions">
        <button class="button button-secondary button-small" type="button" data-swap-action="cancel">暂不更换</button>
        <button class="button button-primary button-small" type="button" data-swap-action="apply">${icon("check")} 应用新餐盘</button>
      </div>
    </div>
  `;
  hydrateIcons(dom["swap-preview"]);
  dom["swap-preview"].scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function priceDeltaClass(delta) {
  if (delta < 0) return "delta-down";
  if (delta > 0) return "delta-up";
  return "delta-even";
}

function formatPriceDelta(delta) {
  if (delta === 0) return "¥0";
  return `${delta > 0 ? "+" : "−"}¥${formatFen(Math.abs(delta))}`;
}

function formatSigned(value) {
  if (!Number.isFinite(value) || value === 0) return "0";
  return `${value > 0 ? "+" : "−"}${Math.abs(value)}`;
}

function applySwap() {
  if (!state.preview) return;
  state.currentPlan = state.preview.afterPlan;
  state.result = state.preview.result;
  state.selectedPlanIndex = 0;
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  renderResults();
  renderSourceSummary();
  appendAssistantMessage("新餐盘已应用。你可以继续调整条件或记入今天。");
  showToast("换菜已应用，餐盘与差值已更新。");
}

function cancelSwap() {
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  appendAssistantMessage("已保留原餐盘。");
}

function renderMenu() {
  if (!state.menu.length) {
    dom["menu-list"].innerHTML = `<div class="menu-list-empty">菜单尚未加载。</div>`;
    return;
  }
  const query = dom["menu-search"].value.trim().toLowerCase();
  const canteen = dom["menu-canteen"].value;
  const category = dom["menu-category"].value;
  const filtered = state.menu.filter((dish) => {
    const haystack = `${dish.name} ${dish.window} ${dish.canteen}`.toLowerCase();
    return (!query || haystack.includes(query)) &&
      (!canteen || dish.canteen === canteen) &&
      (!category || dish.category === category);
  });
  if (!filtered.length) {
    dom["menu-list"].innerHTML = `<div class="menu-list-empty">没有符合筛选条件的菜品。</div>`;
    return;
  }
  dom["menu-list"].innerHTML = filtered.map((dish) => {
    const style = CATEGORY_STYLE[dish.category] || CATEGORY_STYLE["配菜"];
    const available = dish.available === true ? "供应已确认" : dish.available === false ? "已售罄" : "供应未知";
    const availabilityClass = dish.available === true ? "collected" : dish.available === false ? "unknown" : "demo";
    return `
      <article class="menu-list-item">
        <span class="dish-visual" style="--dish-bg:${style.bg};--dish-color:${style.color};--dish-accent:${style.accent}" aria-hidden="true">${icon(style.icon)}</span>
        <div class="dish-copy">
          <div class="dish-name-line">
            <strong class="dish-name">${escapeHTML(dish.name)}</strong>
            <span class="category-tag">${escapeHTML(dish.category)}</span>
            <span class="evidence-tag ${availabilityClass}">${escapeHTML(available)}</span>
          </div>
          <div class="dish-meta">
            <span>${escapeHTML(dish.canteen)} · ${escapeHTML(dish.window)}</span>
            <span>${escapeHTML(dish.origin === "demo" ? "演示数据" : dish.origin === "collected" ? "已采集" : "来源未知")}</span>
          </div>
          <details class="source-disclosure">
            <summary>来源</summary>
            <div>${escapeHTML(dish.source || "来源未提供")}</div>
          </details>
        </div>
        <span class="dish-price">¥${escapeHTML(formatFen(dish.price_fen))}</span>
      </article>
    `;
  }).join("");
  hydrateIcons(dom["menu-list"]);
}

function switchView(view, updateHash = true) {
  if (!["plan", "menu", "records"].includes(view)) return;
  document.querySelectorAll("[data-view-panel]").forEach((panel) => {
    const active = panel.dataset.viewPanel === view;
    panel.hidden = !active;
    panel.classList.toggle("is-active", active);
  });
  document.querySelectorAll("[data-view]").forEach((button) => {
    const active = button.dataset.view === view;
    button.classList.toggle("is-active", active);
    if (button.classList.contains("nav-item")) {
      if (active) button.setAttribute("aria-current", "page");
      else button.removeAttribute("aria-current");
    }
  });
  if (view === "menu") renderMenu();
  if (view === "records") renderRecords();
  if (updateHash) history.replaceState(null, "", `#${view}`);
  window.scrollTo({ top: 0, behavior: "smooth" });
  document.getElementById("main-content").focus({ preventScroll: true });
}

function loadRecords() {
  try {
    const value = JSON.parse(localStorage.getItem(RECORDS_KEY) || "[]");
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

function currentFingerprint(plan = state.currentPlan) {
  if (!plan?.ids?.length) return null;
  const day = new Date().toISOString().slice(0, 10);
  return `${day}:${plan.ids.join(",")}`;
}

function isCurrentPlanSaved(plan = state.currentPlan) {
  const fingerprint = currentFingerprint(plan);
  return Boolean(fingerprint && state.records.some((record) => record.fingerprint === fingerprint));
}

function saveCurrentPlan() {
  if (!state.currentPlan) return;
  const fingerprint = currentFingerprint();
  if (state.records.some((record) => record.fingerprint === fingerprint)) {
    showToast("这份餐盘今天已经记录过，没有重复保存。");
    return;
  }
  const record = {
    id: `record-${Date.now()}`,
    fingerprint,
    savedAt: new Date().toISOString(),
    meal: "午餐",
    title: state.currentPlan.title,
    price_fen: state.currentPlan.price_fen,
    items: state.currentPlan.items.map((dish) => ({ id: dish.id, name: dish.name, category: dish.category })),
    origin: "local"
  };
  state.records = [record, ...state.records];
  persistRecords();
  renderResults();
  renderRecords();
  showToast("已记入今天 · 当前仅保存在本机浏览器。");
}

function removeRecord(id) {
  state.records = state.records.filter((record) => record.id !== id);
  persistRecords();
  renderResults();
  renderRecords();
  showToast("本机记录已移除。");
}

function persistRecords() {
  try {
    localStorage.setItem(RECORDS_KEY, JSON.stringify(state.records));
  } catch {
    showToast("浏览器无法保存本机记录。", "error");
  }
}

function renderRecords() {
  if (!state.records.length) {
    dom["records-list"].innerHTML = `
      <div class="records-empty">
        ${icon("notebook")}
        <h3>还没有记录</h3>
        <p>确认一份餐盘后，点“记入今天”即可在本机留下记录。</p>
        <button class="button button-primary" type="button" data-view-link="plan">去配一餐</button>
      </div>
    `;
    const button = dom["records-list"].querySelector("[data-view-link]");
    button?.addEventListener("click", () => switchView("plan"));
    hydrateIcons(dom["records-list"]);
    return;
  }
  dom["records-list"].innerHTML = state.records.map((record) => {
    const date = new Date(record.savedAt);
    return `
      <article class="record-card" data-record-id="${escapeHTML(record.id)}">
        <div class="record-card-head">
          <div>
            <small>${escapeHTML(formatFullDateTime(date))} · ${escapeHTML(record.meal)}</small>
            <strong>${escapeHTML(record.title)}</strong>
          </div>
          <span class="record-price">¥${escapeHTML(formatFen(record.price_fen))}</span>
        </div>
        <div class="record-dishes">
          ${(record.items || []).map((dish) => `<span>${escapeHTML(dish.name)}</span>`).join("")}
        </div>
        <div class="record-card-foot">
          <span>本机保存 · 未同步服务端</span>
          <button type="button" data-record-action="remove">移除</button>
        </div>
      </article>
    `;
  }).join("");
}

function showToast(message, kind = "success") {
  const toast = document.createElement("div");
  toast.className = `toast${kind === "error" ? " is-error" : ""}`;
  toast.setAttribute("role", kind === "error" ? "alert" : "status");
  toast.innerHTML = `${icon(kind === "error" ? "alert" : "check")}<span>${escapeHTML(message)}</span>`;
  dom["toast-region"].append(toast);
  setTimeout(() => toast.remove(), 4200);
}

function init() {
  cacheDom();
  hydrateIcons();
  dom["today-date"].textContent = formatDateTime();
  bindEvents();
  renderConditionSummary();
  renderRecords();
  const initialView = location.hash.replace("#", "");
  if (["menu", "records"].includes(initialView)) switchView(initialView, false);
  initializeApp();
}

window.NutriCampus = {
  state,
  formatFen,
  inferSwapTarget,
  nutritionDelta,
  createSwapPreview,
  buildRuleFallbackPayload
};

init();
