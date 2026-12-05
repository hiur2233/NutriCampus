import { createApiAdapter } from "./api-adapter.js";

const RECORDS_KEY = "nutricampus.task-011.records.v1";
const MENU_PAGE_SIZE = 40;

const ICON_PATHS = {
  activity: '<path d="M3 12h4l2-7 4 14 2-7h6"/>',
  alert: '<path d="M12 9v4"/><path d="M12 17h.01"/><path d="m10.3 3.8-8 13.8A2 2 0 0 0 4 20.6h16a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/>',
  "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
  "arrow-up": '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
  bowl: '<path d="M4 11h16"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M8 7c0-1 1-2 2-2"/><path d="M13 7c0-1 1-2 2-2"/>',
  check: '<path d="m20 6-11 11-5-5"/>',
  "check-circle": '<circle cx="12" cy="12" r="9"/><path d="m8 12 2.5 2.5L16 9"/>',
  "chevron-down": '<path d="m6 9 6 6 6-6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
  dumbbell: '<path d="m6.5 6.5 11 11"/><path d="m21 21-1-1"/><path d="m3 3 1 1"/><path d="m18 22 4-4"/><path d="m2 6 4-4"/><path d="m3 10 7-7"/><path d="m14 21 7-7"/>',
  building: '<path d="M3 21h18"/><path d="M5 21V7l7-4 7 4v14"/><path d="M9 21v-5h6v5"/><path d="M9 9h.01"/><path d="M15 9h.01"/><path d="M9 13h.01"/><path d="M15 13h.01"/>',
  egg: '<path d="M12 22c4 0 7-3.6 7-8.1C19 8.7 15.9 2 12 2S5 8.7 5 13.9C5 18.4 8 22 12 22Z"/>',
  flask: '<path d="M9 3h6"/><path d="M10 3v5l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3"/><path d="M7.5 15h9"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.1 2.3c-.9.6-1.5 1.1-1.5 2.2"/><path d="M12 17h.01"/>',
  home: '<path d="m3 11 9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M9 20v-6h6v6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
  leaf: '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5.2 19 3 21 2c0 2-1.4 8-4 12-2 3-4 5-6 6Z"/><path d="M2 21c3.5-7 7-11 14-14"/>',
  menu: '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h10"/>',
  mushroom: '<path d="M4 13a8 8 0 0 1 16 0Z"/><path d="M9 13v5a3 3 0 0 0 6 0v-5"/>',
  notebook: '<path d="M6 3h13a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M8 3v18"/><path d="M12 8h5"/><path d="M12 12h5"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>',
  route: '<circle cx="6" cy="19" r="3"/><path d="M9 19h6a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h4"/><circle cx="18" cy="7" r="3"/>',
  scan: '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><path d="m8 12 2.5 2.5L16 9"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
  "shield-check": '<path d="M20 13c0 5-3.5 7.5-8 9-4.5-1.5-8-4-8-9V5l8-3 8 3Z"/><path d="m8.5 12 2.3 2.3 4.7-5"/>',
  sliders: '<path d="M4 5h8"/><path d="M16 5h4"/><path d="M14 3v4"/><path d="M4 12h2"/><path d="M10 12h10"/><path d="M8 10v4"/><path d="M4 19h10"/><path d="M18 19h2"/><path d="M16 17v4"/>',
  sparkles: '<path d="m12 3-1.2 3.2L8 7.5l2.8 1.3L12 12l1.2-3.2L16 7.5l-2.8-1.3Z"/><path d="m5 14-.8 2.2L2 17l2.2.8L5 20l.8-2.2L8 17l-2.2-.8Z"/><path d="m19 14-.8 2.2L16 17l2.2.8L19 20l.8-2.2L22 17l-2.2-.8Z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.9 4.9 1.4 1.4"/><path d="m17.7 17.7 1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m4.9 19.1 1.4-1.4"/><path d="m17.7 6.3 1.4-1.4"/>',
  swap: '<path d="M7 4 3 8l4 4"/><path d="M3 8h13a4 4 0 0 1 4 4"/><path d="m17 20 4-4-4-4"/><path d="M21 16H8a4 4 0 0 1-4-4"/>',
  "test-tube": '<path d="M9 3h6"/><path d="M10 3v6l-4.7 8.2A2 2 0 0 0 7 20h10a2 2 0 0 0 1.7-2.8L14 9V3"/><path d="M7 15h10"/>',
  upload: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  utensils: '<path d="M4 3v7"/><path d="M8 3v7"/><path d="M4 7h4"/><path d="M6 10v11"/><path d="M15 3v18"/><path d="M15 3c4 1 4 7 0 8"/>',
  wand: '<path d="m15 4 1 2 2 1-2 1-1 2-1-2-2-1 2-1Z"/><path d="m5 19 9-9"/><path d="m4 14 .7 1.3L6 16l-1.3.7L4 18l-.7-1.3L2 16l1.3-.7Z"/>',
  wheat: '<path d="M12 21V8"/><path d="M12 8c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 8c0-3-2-5-4-5 0 3 2 5 4 5Z"/><path d="M12 13c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 13c0-3-2-5-4-5 0 3 2 5 4 5Z"/><path d="M12 18c0-3 2-5 4-5 0 3-2 5-4 5Z"/><path d="M12 18c0-3-2-5-4-5 0 3 2 5 4 5Z"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'
};

const initialAdapterMode = new URLSearchParams(location.search).get("mode") === "mock" ? "mock" : "http";
const api = createApiAdapter({ mode: initialAdapterMode });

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
  adapterMode: initialAdapterMode,
  status: null,
  menu: [],
  menuMeta: {
    menu_mode: "snapshot",
    school: "浙江工业大学",
    notice: "菜单价格和供应情况以食堂实际为准。"
  },
  menuVisibleLimit: MENU_PAGE_SIZE,
  menuFilteredCount: 0,
  conditions: {
    budget_fen: 2000,
    canteen: "",
    taste: "all",
    goal: "balanced",
    prefs: [],
    excluded_ids: [],
    previous_ids: [],
    required_ids: []
  },
  recommendationHistory: [],
  recommendationSignature: null,
  menuVersion: null,
  result: null,
  currentPlan: null,
  selectedPlanIndex: 0,
  preview: null,
  busy: false,
  requestSequence: 0,
  lastRequest: null,
  decisionResult: null,
  lastEvents: [],
  previewFile: null,
  previewDraft: null,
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

function dishFloor(dish) {
  const value = dish?.floor ?? dish?.canteen_floor ?? dish?.floor_name ?? dish?.level ?? dish?.window_floor;
  if (typeof value === "number" && Number.isFinite(value)) return `${value}楼`;
  if (typeof value === "string" && value.trim()) return value.trim();
  const match = String(dish?.window || "").match(/(?:^|\/)((?:B?\d{1,2}|[一二三四五六七八九十]+)楼)(?:\/|$)/i);
  return match?.[1] || "";
}

function dishLocation(dish) {
  return [dish?.canteen, dishFloor(dish), dish?.window].filter(Boolean).join(" · ");
}

function priceSearchTexts(dish) {
  const fen = Number(dish?.price_fen);
  if (!Number.isFinite(fen)) return [];
  return [formatFen(fen), (fen / 100).toFixed(2), `¥${formatFen(fen)}`];
}

function dishPriceLabel(dish) {
  const unit = typeof dish?.price_unit === "string" && dish.price_unit.trim() ? dish.price_unit.trim() : "";
  return `¥${formatFen(dish?.price_fen)}${unit ? ` / ${unit}` : ""}`;
}

function dishVerificationLabel(dish) {
  const review = String(dish?.review_state || dish?.reviewStatus || "").toLowerCase();
  const source = String(dish?.source || "").toLowerCase();
  if (dish?.origin === "demo") return "演示数据";
  if (review === "verified") return "已采集 · 人工核验";
  if (review === "needs_review") return "OCR 整理 · 待人工核验";
  if (["draft", "pending", "unverified", "unknown"].includes(review)) return "已采集 · 待核验";
  if (
    source.includes("ocr") ||
    source.includes("识别") ||
    source.includes("image") ||
    source.includes("photo")
  ) return "OCR 来源 · 待核验";
  if (dish?.origin === "collected") return "已采集 · 核验状态未知";
  return "来源未知";
}

function dishNutritionLabel(dish) {
  const nutrition = dish?.nutrition;
  if (!nutrition || !["protein", "carbs", "fiber", "fat"].some((key) => Array.isArray(nutrition[key]))) {
    return "营养未知";
  }
  if (nutrition.method === "reference_template_estimate") {
    return `${nutritionMethodLabel(nutrition.method, nutrition.quality)} · ${nutrition.reference_serving_g} g`;
  }
  return nutrition.method === "recipe_estimate" ? "配方估算营养" : "营养区间有来源";
}

function dishNutritionRanges(nutrition) {
  if (nutrition?.method !== "reference_template_estimate") return "";
  const ranges = ["protein", "carbs", "fiber", "fat"].map((key) =>
    `${NUTRIENT_LABELS[key]} ${nutrition[key][0]}–${nutrition[key][1]} g`);
  return ranges.join(" · ");
}

function dishIngredientReference(reference) {
  if (!reference) return "";
  const labels = { likely_present: "可能含有", likely_absent: "可能不含", unknown: "未知" };
  return `配料参考 · 肉：${labels[reference.meat] || "未知"} · 蛋：${labels[reference.egg] || "未知"} · 菌菇：${labels[reference.mushroom] || "未知"}`;
}

function cacheDom() {
  const ids = [
    "today-date", "service-dot", "service-mini-title", "service-mini-copy", "service-pill",
    "offline-banner", "offline-retry", "retry-connection", "conditions-form", "custom-budget",
    "canteen-select", "goal-grid", "pref-chips", "ingredient-mode", "confirmed-ingredients-only", "condition-summary", "generate-button",
    "condition-hint", "results-content", "candidate-tabs", "candidate-note", "menu-count", "menu-search",
    "menu-canteen", "menu-floor", "menu-category", "menu-list", "menu-available-count",
    "menu-result-summary", "menu-clear-filters", "assistant-mode", "reset-conversation",
    "assistant-thread", "quick-prompts", "swap-preview", "chat-form", "chat-input",
    "chat-submit", "assistant-footnote", "events-toggle", "events-content", "event-count",
    "events-empty", "events-list", "event-request-meta", "source-summary", "records-list",
    "help-button", "help-dialog", "help-close", "help-confirm", "toast-region",
    "adapter-mode-toggle", "mock-banner", "mock-to-http", "site-disclaimer-text", "menu-intro",
    "overview-dish-count",
    "overview-canteen-count", "overview-available-count", "overview-record-count",
    "overview-mode", "overview-source-mix", "overview-data-note", "overview-meal",
    "overview-quality", "menu-image-input", "menu-image-button", "menu-image-name",
    "menu-preview-submit", "draft-result", "decision-mode", "decision-event-count",
    "decision-events", "decision-request", "decision-facts", "decision-pipeline",
    "knowledge-form", "knowledge-question", "knowledge-submit", "knowledge-result", "knowledge-sources"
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
      const nextBudget = Number(button.dataset.budget);
      if (nextBudget !== state.conditions.budget_fen) clearRecommendationHistory();
      state.conditions.budget_fen = nextBudget;
      dom["custom-budget"].value = formatFen(state.conditions.budget_fen).padStart(2, "0");
      selectBudgetButton(button);
      renderConditionSummary();
    });
  });

  dom["custom-budget"].addEventListener("input", () => {
    const yuan = Number(dom["custom-budget"].value);
    if (Number.isFinite(yuan) && yuan > 0) {
      const nextBudget = Math.round(yuan * 100);
      if (nextBudget !== state.conditions.budget_fen) clearRecommendationHistory();
      state.conditions.budget_fen = nextBudget;
    }
    selectBudgetButton(null);
    renderConditionSummary();
  });

  dom["canteen-select"].addEventListener("change", () => {
    const nextCanteen = dom["canteen-select"].value;
    if (nextCanteen !== state.conditions.canteen) clearRecommendationHistory();
    state.conditions.canteen = nextCanteen;
    renderConditionSummary();
  });

  document.querySelectorAll("[data-taste]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.taste !== state.conditions.taste) clearRecommendationHistory();
      state.conditions.taste = button.dataset.taste;
      document.querySelectorAll("[data-taste]").forEach((candidate) => {
        candidate.classList.toggle("is-selected", candidate === button);
      });
      renderConditionSummary();
    });
  });

  document.querySelectorAll("[data-goal]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.goal !== state.conditions.goal) clearRecommendationHistory();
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
      clearRecommendationHistory();
      button.setAttribute("aria-pressed", String(selected));
      renderConditionSummary();
    });
  });
  dom["confirmed-ingredients-only"].addEventListener("change", () => {
    clearRecommendationHistory();
    renderConditionSummary();
  });

  dom["conditions-form"].addEventListener("submit", (event) => {
    event.preventDefault();
    generatePlan();
  });

  [dom["offline-retry"], dom["retry-connection"], dom["service-pill"]].forEach((button) => {
    button.addEventListener("click", initializeApp);
  });
  dom["adapter-mode-toggle"].addEventListener("click", () => {
    setAdapterMode(state.adapterMode === "mock" ? "http" : "mock");
  });
  dom["mock-to-http"].addEventListener("click", () => setAdapterMode("http"));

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
      clearRecommendationHistory();
      dom["custom-budget"].value = formatFen(state.conditions.budget_fen);
      selectBudgetButton(document.querySelector(`[data-budget="${state.conditions.budget_fen}"]`));
      renderConditionSummary();
      generatePlan();
    } else if (action === "clear-prefs") {
      state.conditions.prefs = [];
      clearRecommendationHistory();
      document.querySelectorAll("[data-pref]").forEach((button) => button.setAttribute("aria-pressed", "false"));
      renderConditionSummary();
      generatePlan();
    } else if (action === "reset-taste") {
      state.conditions.taste = "all";
      clearRecommendationHistory();
      syncConditionControls();
      generatePlan();
    } else if (action === "clear-canteen") {
      state.conditions.canteen = "";
      clearRecommendationHistory();
      syncConditionControls();
      generatePlan();
    } else if (action === "open-menu-sources") {
      switchView("menu");
      dom["menu-canteen"].value = state.conditions.canteen;
      dom["menu-category"].value = "";
      dom["menu-floor"].value = "";
      resetMenuView();
    } else if (action === "choose-swap") {
      const dishId = event.target.closest("[data-dish-id]")?.dataset.dishId;
      const dish = state.currentPlan?.items?.find((item) => item.id === dishId);
      if (!dish) return;
      state.manualSwapTargetId = dish.id;
      dom["chat-input"].value = `换掉${dish.name}`;
      dom["chat-input"].focus();
      dom["chat-input"].scrollIntoView({ behavior: "smooth", block: "center" });
    } else if (action === "toggle-required") {
      const dishId = event.target.closest("[data-dish-id]")?.dataset.dishId;
      if (dishId) toggleRequiredDish(dishId);
    } else if (action === "save-plan") {
      saveCurrentPlan();
    }
  });

  dom["quick-prompts"].addEventListener("click", (event) => {
    const button = event.target.closest("[data-prompt]");
    if (!button) return;
    state.manualSwapTargetId = null;
    dom["chat-input"].value = button.hasAttribute("data-current-budget")
      ? `预算${formatFen(state.conditions.budget_fen)}元，${button.dataset.prompt}`
      : button.dataset.prompt;
    dom["chat-input"].focus();
  });

  dom["chat-form"].addEventListener("submit", (event) => {
    event.preventDefault();
    previewSwap(dom["chat-input"].value);
  });

  dom["knowledge-form"].addEventListener("submit", (event) => {
    event.preventDefault();
    askKnowledge();
  });

  dom["chat-input"].addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      dom["chat-form"].requestSubmit();
    }
  });

  dom["assistant-thread"].addEventListener("click", (event) => {
    const retry = event.target.closest("[data-chat-retry]");
    if (!retry) return;
    dom["chat-input"].value = retry.dataset.chatRetry;
    dom["chat-form"].requestSubmit();
  });
  dom["reset-conversation"].addEventListener("click", resetConversation);

  dom["swap-preview"].addEventListener("click", (event) => {
    const option = event.target.closest("[data-swap-plan-index]");
    if (option) {
      selectSwapPreviewPlan(Number(option.dataset.swapPlanIndex));
      return;
    }
    const action = event.target.closest("[data-swap-action]")?.dataset.swapAction;
    if (action === "apply") applySwap();
    if (action === "cancel") cancelSwap();
  });

  dom["events-toggle"].addEventListener("click", () => {
    const expanded = dom["events-toggle"].getAttribute("aria-expanded") === "true";
    dom["events-toggle"].setAttribute("aria-expanded", String(!expanded));
    dom["events-content"].hidden = expanded;
  });

  dom["menu-search"].addEventListener("input", resetMenuView);
  dom["menu-canteen"].addEventListener("change", resetMenuView);
  dom["menu-floor"].addEventListener("change", resetMenuView);
  dom["menu-category"].addEventListener("change", resetMenuView);
  dom["menu-clear-filters"].addEventListener("click", clearMenuFilters);
  dom["menu-list"].addEventListener("click", (event) => {
    if (!event.target.closest("[data-menu-action='load-more']")) return;
    state.menuVisibleLimit += MENU_PAGE_SIZE;
    renderMenu();
  });
  dom["menu-image-button"].addEventListener("click", () => dom["menu-image-input"].click());
  dom["menu-image-input"].addEventListener("change", () => {
    handlePreviewFile(dom["menu-image-input"].files?.[0] || null);
  });
  dom["menu-preview-submit"].addEventListener("click", submitMenuPreview);
  dom["draft-result"].addEventListener("click", (event) => {
    if (event.target.closest("[data-draft-action='retry']")) submitMenuPreview();
  });

  dom["records-list"].addEventListener("click", (event) => {
    const action = event.target.closest("[data-record-action]")?.dataset.recordAction;
    if (action === "remove") {
      const id = event.target.closest("[data-record-id]")?.dataset.recordId;
      removeRecord(id);
    }
  });
  dom["overview-meal"].addEventListener("click", (event) => {
    const view = event.target.closest("[data-overview-target]")?.dataset.overviewTarget;
    if (view) switchView(view);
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
    if (["overview", "plan", "menu", "decision", "records"].includes(view)) switchView(view, false);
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
  const requiredNames = conditions.required_ids
    .map((id) => state.menu.find((dish) => dish.id === id)?.name)
    .filter(Boolean);
  dom["condition-summary"].innerHTML = `
    <span class="summary-prefix">当前条件</span>
    <span class="summary-chip">${escapeHTML(`¥${formatFen(conditions.budget_fen)} 以内`)}</span>
    <span class="summary-chip">${escapeHTML(canteen)}</span>
    <span class="summary-chip">${escapeHTML(TASTE_LABELS[conditions.taste])}</span>
    <span class="summary-chip">${escapeHTML(GOAL_LABELS[conditions.goal])}</span>
    <span class="summary-chip">${escapeHTML(prefs)}</span>
    ${requiredNames.length ? `<span class="summary-chip summary-lock">锁定 ${escapeHTML(requiredNames.join("、"))}</span>` : ""}
  `;
  dom["condition-hint"].textContent = state.connection === "offline"
    ? "服务未连接，恢复连接后才能生成真实餐盘。"
    : "将选择同一食堂、未售罄且不超预算的组合。";
}

function toggleRequiredDish(dishId) {
  const dish = state.currentPlan?.items?.find((item) => item.id === dishId);
  if (!dish) return;
  const required = state.conditions.required_ids;
  if (required.includes(dishId)) {
    state.conditions.required_ids = required.filter((id) => id !== dishId);
    showToast(`已取消锁定“${dish.name}”。`);
  } else {
    if (required.length >= 3) {
      showToast("最多明确锁定 3 道菜。", "error");
      return;
    }
    state.conditions.required_ids = [...required, dishId];
    showToast(`已锁定“${dish.name}”，后续餐盘必须保留。`);
  }
  clearRecommendationHistory();
  renderConditionSummary();
  renderResults();
}

function clearRecommendationHistory() {
  state.recommendationHistory = [];
  state.recommendationSignature = null;
}

function currentPreferenceBasis(base = state.conditions) {
  const referenceAvailable = state.adapterMode !== "mock" &&
    !dom["ingredient-mode"].hidden &&
    state.menuMeta.menu_mode === "campus";
  return referenceAvailable && base.prefs.length && !dom["confirmed-ingredients-only"].checked
    ? "reference"
    : "strict";
}

function recommendationSignature(base, preferenceBasis) {
  return JSON.stringify({
    menuVersion: state.menuVersion || "",
    budget_fen: base.budget_fen,
    canteen: base.canteen,
    taste: base.taste,
    goal: base.goal,
    prefs: [...base.prefs].sort(),
    excluded_ids: [...base.excluded_ids].sort(),
    required_ids: [...base.required_ids].sort(),
    preference_basis: preferenceBasis
  });
}

function recommendationContextFor(base = state.conditions, preferenceBasis = currentPreferenceBasis(base)) {
  const signature = recommendationSignature(base, preferenceBasis);
  if (state.recommendationSignature && state.recommendationSignature !== signature) {
    state.recommendationHistory = [];
  }
  state.recommendationSignature = signature;
  return {
    recent_plan_ids: state.recommendationHistory.map((ids) => [...ids]),
    required_ids: [...base.required_ids]
  };
}

function validPlanIds(plan) {
  const ids = plan?.ids;
  if (!Array.isArray(ids) || ![1, 3].includes(ids.length)) return null;
  if (ids.some((id) => typeof id !== "string") || new Set(ids).size !== ids.length) return null;
  return [...ids];
}

function recordDisplayedPlans(result, base = state.conditions, preferenceBasis = currentPreferenceBasis(base)) {
  const plans = (result?.plans || []).map(validPlanIds).filter(Boolean);
  if (!plans.length) return;
  const signature = recommendationSignature(base, preferenceBasis);
  if (state.recommendationSignature && state.recommendationSignature !== signature) {
    state.recommendationHistory = [];
  }
  state.recommendationHistory = [...state.recommendationHistory, ...plans].slice(-20);
  state.recommendationSignature = signature;
}

function menuVersionFor(menu) {
  let hash = 2166136261;
  const source = menu
    .map((dish) => [dish.id, dish.name, dish.canteen, dish.category, dish.price_fen].join("\u0001"))
    .join("\u0002");
  for (let index = 0; index < source.length; index += 1) {
    hash ^= source.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return `${state.menuMeta.menu_mode}:${menu.length}:${hash >>> 0}`;
}

function getConditionsPayload(extra = {}, base = state.conditions, preferenceBasis = currentPreferenceBasis(base)) {
  return {
    budget_fen: base.budget_fen,
    canteen: base.canteen,
    taste: base.taste,
    goal: base.goal,
    prefs: [...base.prefs],
    excluded_ids: [...base.excluded_ids],
    previous_ids: [...base.previous_ids],
    recommendation_context: recommendationContextFor(base, preferenceBasis),
    ...extra
  };
}

function conditionsForRequest(understanding) {
  return {
    ...state.conditions,
    ...understanding.updates,
    prefs: [...(understanding.updates.prefs || state.conditions.prefs)],
    excluded_ids: [...state.conditions.excluded_ids],
    previous_ids: [...state.conditions.previous_ids],
    required_ids: [...new Set([
      ...state.conditions.required_ids,
      ...understanding.preserveIds
    ])]
  };
}

function confirmedConditionsFromResult(result, submitted) {
  if (result?.confirmed_conditions === null) return null;
  const suggested = result?.confirmed_conditions;
  const source = suggested && typeof suggested === "object" ? suggested : {};
  const pick = (key) => Object.hasOwn(source, key) ? source[key] : submitted[key];
  const budget = pick("budget_fen");
  const canteen = pick("canteen");
  const taste = pick("taste");
  const goal = pick("goal");
  const prefs = pick("prefs");
  const excluded = pick("excluded_ids");
  const previous = pick("previous_ids");
  const required = pick("required_ids");
  const submittedRequired = Array.isArray(submitted.required_ids)
    ? submitted.required_ids
    : submitted.recommendation_context?.required_ids || [];
  return {
    budget_fen: Number.isInteger(budget) && budget >= 1 && budget <= 100000
      ? budget : submitted.budget_fen,
    canteen: typeof canteen === "string" ? canteen : submitted.canteen,
    taste: ["all", "mild", "spicy"].includes(taste) ? taste : submitted.taste,
    goal: ["balanced", "strength", "activity"].includes(goal) ? goal : submitted.goal,
    prefs: Array.isArray(prefs)
      ? [...new Set(prefs.filter((pref) => ["noEgg", "noMeat", "noMushroom"].includes(pref)))]
      : [...submitted.prefs],
    excluded_ids: Array.isArray(excluded)
      ? [...new Set(excluded.filter((id) => typeof id === "string"))]
      : [...submitted.excluded_ids],
    previous_ids: Array.isArray(previous)
      ? [...new Set(previous.filter((id) => typeof id === "string"))]
      : [...submitted.previous_ids],
    required_ids: Array.isArray(required)
      ? [...new Set(required.filter((id) => typeof id === "string"))]
      : [...submittedRequired]
  };
}

function commitConfirmedConditions(conditions) {
  state.conditions = {
    ...state.conditions,
    budget_fen: conditions.budget_fen,
    canteen: conditions.canteen,
    taste: conditions.taste,
    goal: conditions.goal,
    prefs: [...conditions.prefs],
    excluded_ids: [...conditions.excluded_ids],
    previous_ids: [...conditions.previous_ids],
    required_ids: [...conditions.required_ids]
  };
  syncConditionControls();
}

function rememberRequest(meta, endpoint, payload = null, result = null) {
  state.lastRequest = {
    ...meta,
    endpoint: state.adapterMode === "mock" ? `Mock · ${endpoint}` : endpoint,
    at: new Date(),
    payload,
    adapter: state.adapterMode
  };
  state.decisionResult = result;
}

function setBusy(busy, label = "生成我的午餐") {
  state.busy = busy;
  dom["generate-button"].disabled = busy || state.connection === "offline";
  dom["generate-button"].classList.toggle("is-loading", busy);
  dom["generate-button"].querySelector("span:nth-child(2)").textContent = busy ? "正在核验条件…" : label;
  dom["chat-submit"].disabled = busy || state.connection === "offline";
}

function setAdapterMode(mode) {
  state.requestSequence += 1;
  state.busy = false;
  state.adapterMode = mode === "mock" ? "mock" : "http";
  api.setMode(state.adapterMode);
  const url = new URL(location.href);
  if (state.adapterMode === "mock") url.searchParams.set("mode", "mock");
  else url.searchParams.delete("mode");
  history.replaceState(null, "", `${url.pathname}${url.search}${url.hash || "#overview"}`);
  state.status = null;
  state.menu = [];
  state.result = null;
  state.currentPlan = null;
  state.preview = null;
  state.lastRequest = null;
  state.decisionResult = null;
  state.lastEvents = [];
  state.previewFile = null;
  state.previewDraft = null;
  dom["assistant-thread"].innerHTML = `
    <div class="message message-assistant">
      <span class="message-avatar" aria-hidden="true"><span data-icon="sparkles"></span></span>
      <div><p>告诉我预算、食堂、想保留的菜，或直接说想换什么。我会先整理条件，再请求 Agent 或规则方案。</p></div>
    </div>
  `;
  hydrateIcons(dom["assistant-thread"]);
  dom["swap-preview"].innerHTML = "";
  dom["draft-result"].innerHTML = `<div class="events-empty"><span data-icon="info"></span><p>识别结果会显示在这里，包括低置信度警告和未知字段。</p></div>`;
  hydrateIcons(dom["draft-result"]);
  dom["menu-image-input"].value = "";
  dom["menu-image-name"].textContent = "JPEG 或 PNG，单张上传";
  dom["menu-preview-submit"].disabled = true;
  renderEvents([], null);
  initializeApp();
}

function setConnection(mode, status = null) {
  state.connection = mode;
  if (status) state.status = status;
  const online = mode === "online";
  const mock = state.adapterMode === "mock" && online;
  const label = mock
    ? "Mock 合同 · 不调接口"
    : online
      ? (status?.model_configured ? "服务在线 · 对话可用" : "服务在线 · 规则模式")
    : mode === "offline" ? "服务未连接" : "连接中";

  dom["service-dot"].className = `service-dot ${mock ? "is-mock" : online ? "is-online" : mode === "offline" ? "is-offline" : ""}`;
  dom["service-mini-title"].textContent = mock ? "Mock 合同演示" : online ? "配餐服务在线" : mode === "offline" ? "配餐服务离线" : "正在连接";
  dom["service-mini-copy"].textContent = mock
    ? "读取明确标注的合同夹具，不发送真实配餐请求"
    : online
      ? `API v${status?.api_version || "?"} · ${status?.model_configured ? "文本模型已配置" : "文本模型未配置，使用规则回退"}`
    : mode === "offline" ? "菜单和配餐请求不可用" : "检查本地菜单与配餐服务";
  dom["service-pill"].classList.toggle("is-online", online);
  dom["service-pill"].classList.toggle("is-mock", mock);
  dom["service-pill"].classList.toggle("is-offline", mode === "offline");
  dom["service-pill"].querySelector("span:last-child").textContent = label;
  dom["offline-banner"].hidden = mode !== "offline";
  dom["mock-banner"].hidden = !mock;
  dom["adapter-mode-toggle"].textContent = state.adapterMode === "mock" ? "切回 HTTP" : "切换 Mock";
  dom["assistant-mode"].textContent = mock
    ? "Mock 合同"
    : online
      ? (status?.model_configured ? "对话可用" : "规则回退")
    : mode === "offline" ? "离线" : "检查中";
  dom["assistant-footnote"].textContent = mock
    ? "Mock 模式只读取合同示例，不调用真实对话或求解接口。"
    : online
      ? (status?.model_configured
        ? "自然语言请求发送至 /api/chat；预览确认后才会改变当前餐盘。"
        : "服务端未配置文本模型。自然语言请求仍会发送，未确认时明确回退为菜单匹配与规则配餐。")
    : mode === "offline"
      ? "无法连接 /api，换菜与事件时间线保持不可用。"
      : "正在读取服务配置。";
  dom["generate-button"].disabled = state.busy || mode === "offline";
  dom["chat-submit"].disabled = state.busy || mode === "offline";
  renderConditionSummary();
}

function populateCanteens() {
  const canteens = [...new Set(state.menu.map((dish) => dish.canteen).filter(Boolean))].sort();
  const options = canteens.map((canteen) => `<option value="${escapeHTML(canteen)}">${escapeHTML(canteen)}</option>`).join("");
  dom["canteen-select"].innerHTML = `<option value="">所有食堂</option>${options}`;
  dom["menu-canteen"].innerHTML = `<option value="">全部食堂</option>${options}`;
  const floors = [...new Set(state.menu.map(dishFloor).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, "zh-CN", { numeric: true })
  );
  dom["menu-floor"].innerHTML = `<option value="">全部楼层</option>${floors.map((floor) =>
    `<option value="${escapeHTML(floor)}">${escapeHTML(floor)}</option>`
  ).join("")}`;
  dom["menu-floor"].closest("label").hidden = floors.length === 0;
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
      api.status(),
      api.menu()
    ]);
    const menuPayload = menuResponse.payload || {};
    const menu = menuPayload.dishes;
    if (!Array.isArray(menu)) {
      throw Object.assign(new Error("菜单响应缺少 dishes 数组"), { kind: "protocol" });
    }
    state.menu = menu;
    state.menuMeta = {
      menu_mode: menuPayload.menu_mode || statusResponse.payload?.menu_mode || "snapshot",
      school: menuPayload.school || "浙江工业大学",
      notice: menuPayload.notice || "菜单价格和供应情况以食堂实际为准。"
    };
    const nextMenuVersion = menuVersionFor(menu);
    if (state.menuVersion && state.menuVersion !== nextMenuVersion) {
      clearRecommendationHistory();
      state.conditions.previous_ids = [];
      state.conditions.excluded_ids = [];
      state.conditions.required_ids = [];
      state.currentPlan = null;
      state.result = null;
      state.preview = null;
      state.selectedPlanIndex = 0;
      state.lastRequest = null;
      state.decisionResult = null;
      state.lastEvents = [];
    }
    state.menuVersion = nextMenuVersion;
    dom["ingredient-mode"].hidden = state.adapterMode !== "http" || state.menuMeta.menu_mode !== "campus";
    dom["site-disclaimer-text"].textContent = state.menuMeta.notice;
    dom["menu-intro"].textContent = `${state.menuMeta.school}校园菜单：浏览食堂、楼层、档口、价格与供应；超过千条菜单时分批展示。`;
    state.menuVisibleLimit = MENU_PAGE_SIZE;
    setConnection("online", statusResponse.payload);
    populateCanteens();
    dom["menu-count"].textContent = String(menu.length);
    dom["menu-available-count"].textContent = String(menu.filter((dish) => dish.available === true).length);
    renderMenu();
    renderSourceSummary();
    renderOverview();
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
  state.manualSwapTargetId = null;
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  setBusy(true);
  const requestId = ++state.requestSequence;
  try {
    const preferenceBasis = currentPreferenceBasis();
    const payload = getConditionsPayload({}, state.conditions, preferenceBasis);
    if (preferenceBasis === "reference") {
      payload.preference_basis = "reference";
    }
    const requestSignature = state.recommendationSignature;
    const { payload: result, meta } = await api.plan(payload);
    if (!["ok", "infeasible", "needs_clarification", "degraded"].includes(result?.status)) {
      throw Object.assign(new Error("配餐响应状态无法识别"), { kind: "protocol" });
    }
    if (requestId !== state.requestSequence || requestSignature !== state.recommendationSignature) return;
    state.result = result;
    state.selectedPlanIndex = 0;
    state.currentPlan = result.plans?.[0] || null;
    const confirmed = result.status === "needs_clarification"
      ? null
      : confirmedConditionsFromResult(result, payload);
    if (confirmed) {
      confirmed.previous_ids = state.currentPlan?.ids || [];
      commitConfirmedConditions(confirmed);
    } else {
      state.conditions.previous_ids = state.currentPlan?.ids || [];
    }
    recordDisplayedPlans(
      result,
      state.conditions,
      result.preference_basis === "reference" ? "reference" : "strict"
    );
    state.lastRequest = {
      ...meta,
      endpoint: state.adapterMode === "mock" ? "Mock · plan.response" : "POST /api/plan",
      at: new Date(),
      payload,
      adapter: state.adapterMode
    };
    state.decisionResult = result;
    renderResults();
    renderEvents(result.events || [], state.lastRequest);
    renderSourceSummary();
    renderOverview();
    renderDecisionLab();
    if (result.status === "degraded") {
      appendAssistantMessage(`配餐服务处于降级模式：${(result.warnings || []).join("；") || "请核对当前条件。"}`);
    } else if (!auto) {
      showToast("餐盘已根据当前条件重新生成。");
    }
  } catch (error) {
    if (requestId === state.requestSequence) {
      state.currentPlan = null;
      state.result = null;
      renderError(error);
      if (error.kind === "network") setConnection("offline");
      showToast(error.message, "error");
    }
  } finally {
    if (requestId === state.requestSequence) setBusy(false);
  }
}

function selectPlan(index) {
  if (!state.result?.plans?.[index]) return;
  state.selectedPlanIndex = index;
  state.currentPlan = state.result.plans[index];
  state.conditions.previous_ids = [...state.currentPlan.ids];
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  renderResults();
}

function renderResults() {
  const categories = new Set(state.currentPlan?.items.map((dish) => dish.category));
  dom["quick-prompts"].querySelector("[data-needs-plate]").hidden =
    !categories.has("主食") || !categories.has("配菜");
  const result = state.result;
  if (!result) {
    dom["candidate-tabs"].innerHTML = "";
    dom["candidate-note"].hidden = true;
    return;
  }
  if (!result.plans?.length) {
    dom["candidate-tabs"].innerHTML = "";
    dom["candidate-note"].hidden = true;
    renderPlanState(result);
    return;
  }
  dom["candidate-tabs"].innerHTML = result.plans.map((_, index) => `
    <button class="candidate-tab ${index === state.selectedPlanIndex ? "is-selected" : ""}"
      type="button" role="tab" aria-selected="${index === state.selectedPlanIndex}"
      data-plan-index="${index}"><strong>0${index + 1}</strong><small>¥${escapeHTML(formatFen(result.plans[index].price_fen))}</small></button>
  `).join("");
  dom["candidate-tabs"].setAttribute("aria-label", `共 ${result.plans.length} 个候选餐盘`);
  const prices = result.plans.map((plan) => Number(plan.price_fen));
  const uniquePrices = [...new Set(prices)];
  const notes = [];
  if (result.policy === "budget_first_v2" && result.plans.length >= 3) {
    const maxPrice = Number.isInteger(result.max_feasible_price_fen)
      ? `已证明最高可行价 ¥${formatFen(result.max_feasible_price_fen)}；`
      : "";
    notes.push(`${maxPrice}前两个候选接近预算，最后一个为省钱方案，顺序按服务端返回展示。`);
  } else if (result.plans.length > 1 && uniquePrices.length === 1) {
    notes.push(`当前 ${result.plans.length} 个候选价格均为 ¥${formatFen(uniquePrices[0])}；排序由求解器决定。`);
  } else if (uniquePrices.length > 1) {
    notes.push(`候选参考价：${prices.map((price) => `¥${formatFen(price)}`).join(" / ")}`);
  }
  if (Number.isInteger(result.recent_plate_count) && result.recent_plate_count > 0) {
    notes.push(`服务端已参考最近 ${result.recent_plate_count} 盘。`);
  }
  const historyWarnings = (result.warnings || []).filter((warning) =>
    /近期|历史|重复|不足|轮换/.test(warning)
  );
  if (historyWarnings.length) notes.push(historyWarnings.join("；"));
  dom["candidate-note"].hidden = !notes.length;
  dom["candidate-note"].textContent = notes.join(" ");
  dom["results-content"].innerHTML = renderPlanCard(state.currentPlan || result.plans[0], result);
  hydrateIcons(dom["results-content"]);
  dom["chat-submit"].disabled = state.busy || state.connection === "offline";
}

function hasUsablePlans(result) {
  return ["ok", "degraded"].includes(result?.status) && Boolean(result.plans?.length);
}

function degradedInfo(result) {
  if (result?.status !== "degraded") return null;
  const events = Array.isArray(result.events) ? result.events : [];
  const reviewFailed = events.some((event) =>
    String(event.node || "").toLowerCase().includes("review") && event.status === "failed"
  );
  const solverTimedOut = ["timeout", "feasible_timeout"].includes(result.termination)
    || events.some((event) => {
      const node = String(event.node || "").toLowerCase();
      const detail = String(event.detail || "").toLowerCase();
      return ["solve", "optimizer", "cp_sat"].some((part) => node.includes(part))
        && /timeout|超时|时限/.test(detail);
    });
  if (reviewFailed) {
    return {
      kind: "review",
      title: "Review 解释降级",
      detail: "餐盘已通过预算、食堂、排除条件和独立校验；Review 模型解释失败，当前使用规则说明。本次不是完整的模型成功调用。",
      icon: "info"
    };
  }
  if (solverTimedOut) {
    return {
      kind: "solver_timeout",
      title: "时限内可行方案",
      detail: "求解达到时限，以下餐盘已通过独立校验，但未完成全部最优性证明。",
      icon: "clock"
    };
  }
  return {
    kind: "service",
    title: "服务降级",
    detail: "返回餐盘已通过服务端独立校验，但本次请求存在降级项。",
    icon: "alert"
  };
}

function degradedChatMessage(result) {
  const info = degradedInfo(result);
  if (info?.kind === "review") {
    return "Review 解释生成失败，已保留通过独立校验的合规餐盘并使用规则说明；这不是完整的 AI 调用成功。";
  }
  if (info?.kind === "solver_timeout") {
    return "求解达到时限，已返回通过独立校验的可行餐盘，但未完成全部最优性证明。";
  }
  return "服务返回降级状态；可用餐盘已通过独立校验，请结合服务端提示核对。";
}

function renderPlanCard(plan, result) {
  if (!plan || !Array.isArray(plan.items)) {
    return renderErrorState("方案数据不完整", "服务端返回的方案缺少菜品明细，请重新生成。", "retry-plan");
  }
  const mealBudget = state.conditions.budget_fen;
  const budgetLeft = Math.max(0, mealBudget - Number(plan.price_fen || 0));
  const warnings = [...(result.warnings || [])];
  if (plan.items.some((dish) => dish.spice_evidence?.level === "reference")) {
    warnings.push(SPICE_REFERENCE_NOTE);
  }
  const isSaved = isCurrentPlanSaved(plan);
  const nutritionMethod = nutritionMethodLabel(plan.nutrition?.method, plan.nutrition?.quality);
  const requiredIds = new Set(state.conditions.required_ids);
  const dishes = plan.items.map((dish) => renderDishRow(dish, requiredIds)).join("");
  const candidateLabel = result.plans?.length > 1
    ? `候选 ${state.selectedPlanIndex + 1} / ${result.plans.length}`
    : "推荐餐盘";
  const orderLabel = result.policy === "budget_first_v2" && result.plans?.length > 1
    ? state.selectedPlanIndex === result.plans.length - 1 ? "省钱搭配" : "近预算搭配"
    : "";
  const degradation = degradedInfo(result);

  return `
    <article class="plan-card" aria-label="${escapeHTML(candidateLabel)}">
      ${degradation ? `
        <div class="plan-degraded ${escapeHTML(degradation.kind)}" role="status">
          ${icon(degradation.icon)}
          <span><strong>${escapeHTML(degradation.title)}</strong> ${escapeHTML(degradation.detail)}</span>
        </div>
      ` : ""}
      <div class="plan-top">
        <div>
          <div class="plan-label">${escapeHTML(candidateLabel)} · ${escapeHTML([orderLabel, planModeLabel(result)].filter(Boolean).join(" · "))}</div>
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

function planModeLabel(result) {
  if (state.adapterMode === "mock") return "Mock 合同夹具";
  const degradation = degradedInfo(result);
  if (degradation?.kind === "review") return "Review 降级 · 规则说明";
  if (degradation?.kind === "solver_timeout") return "求解时限降级";
  if (result.mode === "live_model") return "模型参与";
  if (result.preference_basis === "reference") return "配料参考模式";
  if (state.conditions.prefs.length) return "严格忌口模式";
  return "规则核验";
}

const SPICE_REFERENCE_NOTE = "辣度为参考，实际辣度可能因档口做法变化。不能作为过敏或严格忌辣的安全保证。";

function dishSpiceValue(dish) {
  if (typeof dish.spicy === "boolean") return dish.spicy;
  return dish.spice_evidence?.level === "reference" ? dish.spice_evidence.value : null;
}

function dishSpiceLabel(dish) {
  const value = dishSpiceValue(dish);
  if (value == null) return "辣度未知";
  const level = dish.spice_evidence?.level === "reference" ? "参考" : "已确认";
  return level + (value ? "辣" : "不辣");
}

function dishSpiceDetail(dish) {
  const basis = dish.spice_evidence?.basis || [];
  return [dishSpiceLabel(dish), ...basis].join(" · ");
}

function renderDishRow(dish, requiredIds = new Set()) {
  const style = CATEGORY_STYLE[dish.category] || CATEGORY_STYLE["配菜"];
  const spicy = dish.spice_evidence ? dishSpiceLabel(dish) : dish.spicy === true ? "辣" : dish.spicy === false ? "不辣" : "";
  const meat = dish.meat === true ? "含肉" : dish.meat === false ? "不含肉" : "";
  const required = requiredIds.has(dish.id);
  return `
    <div class="dish-row" data-dish-id="${escapeHTML(dish.id)}">
      <span class="dish-visual" style="--dish-bg:${style.bg};--dish-color:${style.color};--dish-accent:${style.accent}" aria-hidden="true">
        ${icon(style.icon)}
      </span>
      <div class="dish-copy">
        <div class="dish-name-line">
          <strong class="dish-name">${escapeHTML(dish.name)}</strong>
          <span class="category-tag">${escapeHTML(dish.category)}</span>
          <button class="lock-dish-button${required ? " is-locked" : ""}" type="button" data-action="toggle-required" aria-pressed="${required}" aria-label="${required ? "取消锁定" : "明确锁定"}${escapeHTML(dish.name)}">
            ${icon(required ? "check" : "shield-check")}<span>${required ? "已锁定" : "锁定"}</span>
          </button>
        </div>
        <div class="dish-meta">
          <span>${icon("bowl")} ${escapeHTML(dishLocation(dish) || "位置未知")}</span>
          ${spicy ? `<span>${escapeHTML(spicy)}</span>` : ""}
          ${meat ? `<span>${escapeHTML(meat)}</span>` : ""}
        </div>
      </div>
      <span class="dish-price">${escapeHTML(dishPriceLabel(dish))}</span>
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

function nutritionMethodLabel(method, quality) {
  if (method === "template_demo") return "演示模板估算";
  if (method === "recipe_estimate") return "配方估算";
  if (method === "reference_template_estimate") {
    return quality === "broad_category_fallback" ? "按参考份量粗略估算" : "按参考份量估算";
  }
  return "来源未知";
}

function diagnoseNoSolution(result = state.result) {
  const conditions = state.conditions;
  const reference = result?.preference_basis === "reference";
  const meetsPreference = (dish, tag) => dish[tag] === false || (reference && dish[tag] == null
    && dish.ingredient_reference?.[tag] === "likely_absent");
  const menu = Array.isArray(state.menu) ? state.menu : [];
  const canteenLabel = conditions.canteen || "所有食堂";
  const referenceEligible = (dish) => dish.reference_eligible === true || dish.available === true;
  const base = menu.filter((dish) =>
    referenceEligible(dish) &&
    (!conditions.canteen || dish.canteen === conditions.canteen) &&
    !conditions.excluded_ids.includes(dish.id)
  );
  const withinBudget = base.filter((dish) => Number(dish.price_fen) <= conditions.budget_fen);
  if (!base.length) {
    return {
      kind: "canteen_empty",
      title: "这个食堂没有可用参考菜",
      message: `${canteenLabel} 当前没有具备参考推荐资格的菜品。提高预算不能解决，建议切换到其他食堂或查看菜单来源。`,
      counts: { base: 0, budget: 0 },
      actions: ["clear-canteen", "open-menu-sources"]
    };
  }
  if (!withinBudget.length) {
    return {
      kind: "budget_too_low",
      title: "当前预算低于所有可选菜品",
      message: `${canteenLabel} 有 ${base.length} 道参考菜，但预算 ¥${formatFen(conditions.budget_fen)} 内没有单品。提高预算或切换条件后再试。`,
      counts: { base: base.length, budget: 0 },
      actions: ["loosen-budget", ...(conditions.prefs.length ? ["clear-prefs"] : [])]
    };
  }

  const prefRules = [
    { pref: "noEgg", tag: "egg", label: "蛋" },
    { pref: "noMeat", tag: "meat", label: "肉" },
    { pref: "noMushroom", tag: "mushroom", label: "菌菇" }
  ];
  for (const rule of prefRules) {
    if (!conditions.prefs.includes(rule.pref)) continue;
    const safe = withinBudget.filter((dish) => meetsPreference(dish, rule.tag));
    if (safe.length || base.some((dish) => meetsPreference(dish, rule.tag))) continue;
    const unknown = withinBudget.filter((dish) => dish[rule.tag] == null).length;
    return {
      kind: "ingredient_unknown",
      title: reference ? "配料参考不足" : `配料标签不足，不能满足“不吃${rule.label}”`,
      message: `${canteenLabel} 预算内共有 ${withinBudget.length} 道参考菜，其中明确不含${rule.label}的有 0 道，${rule.label}标签未知的有 ${unknown} 道。提高预算无法解决。`,
      counts: { base: base.length, budget: withinBudget.length, safe: 0, unknown },
      actions: ["clear-prefs", "open-menu-sources"],
      footnote: "需要 E 组为主食、配菜、蔬菜补充一小批人工核验的肉蛋菌菇标签，才能形成完整安全餐盘。"
    };
  }

  if (conditions.taste === "mild") {
    const knownMild = withinBudget.filter((dish) => dishSpiceValue(dish) === false);
    if (!knownMild.length) {
      const unknown = withinBudget.filter((dish) => dishSpiceValue(dish) == null).length;
      return {
        kind: "taste_unknown",
        title: "辣度标签不足，不能确认“不吃辣”",
        message: `${canteenLabel} 预算内有 ${withinBudget.length} 道参考菜，但确认或参考不辣的有 0 道，辣度未知的有 ${unknown} 道。提高预算无法解决。`,
        counts: { base: base.length, budget: withinBudget.length, safe: 0, unknown },
        actions: ["reset-taste", "open-menu-sources"],
        footnote: "未知辣度不会纳入不辣筛选。"
      };
    }
  }

  const filtered = withinBudget.filter((dish) =>
    (!conditions.prefs.includes("noEgg") || meetsPreference(dish, "egg")) &&
    (!conditions.prefs.includes("noMeat") || meetsPreference(dish, "meat")) &&
    (!conditions.prefs.includes("noMushroom") || meetsPreference(dish, "mushroom")) &&
    (conditions.taste !== "mild" || dishSpiceValue(dish) === false)
  );
  const categories = new Set(filtered.map((dish) => dish.category));
  const hasCombo = categories.has("套餐");
  const missing = ["主食", "配菜", "蔬菜"].filter((category) => !categories.has(category));
  if (!hasCombo && missing.length) {
    return {
      kind: "category_missing",
      title: "缺少组成完整餐盘的类别",
      message: `${canteenLabel} 在预算和限制后缺少${missing.join("、")}，也没有可用的完整套餐。提高预算未必能解决。`,
      counts: { base: base.length, budget: withinBudget.length, filtered: filtered.length },
      actions: ["clear-canteen", "open-menu-sources"]
    };
  }
  return {
    kind: "generic",
    title: "当前条件组合没有可行餐盘",
    message: `预算内仍有 ${withinBudget.length} 道单品，但预算、食堂、口味和排除条件无法组合成餐盘。请调整条件后再试。`,
    counts: { base: base.length, budget: withinBudget.length, filtered: filtered.length },
    actions: ["retry-plan", "open-menu-sources"]
  };
}

function renderInfeasibleAction(action, diagnosis) {
  const actions = {
    "loosen-budget": { label: "提高预算 ¥5", className: "button-primary", icon: "arrow-right" },
    "clear-prefs": { label: "清除饮食限制并重试", className: "button-primary", icon: "refresh" },
    "reset-taste": { label: "改用口味不限并重试", className: "button-primary", icon: "refresh" },
    "clear-canteen": { label: "改为所有食堂", className: "button-primary", icon: "refresh" },
    "open-menu-sources": { label: "查看菜单来源", className: "button-secondary", icon: "database" },
    "retry-plan": { label: "重新生成", className: "button-primary", icon: "refresh" }
  };
  const detail = actions[action];
  if (!detail) return "";
  return `<button class="button ${detail.className}" type="button" data-action="${action}">${icon(detail.icon)} ${detail.label}</button>`;
}

function renderPlanState(result) {
  const warnings = (result.warnings || []).join("；");
  if (result.status === "infeasible") {
    const diagnosis = diagnoseNoSolution(result);
    const actions = diagnosis.actions.map((action) => renderInfeasibleAction(action, diagnosis)).join("");
    dom["results-content"].innerHTML = `
      <div class="infeasible-state" data-cause="${escapeHTML(diagnosis.kind)}">
        <span class="state-icon">${icon("alert")}</span>
        <h3>${escapeHTML(diagnosis.title)}</h3>
        <p id="infeasible-reason">${escapeHTML(diagnosis.message)}</p>
        <div class="cause-counts">
          ${Object.entries(diagnosis.counts).map(([key, value]) => {
            const labels = { base: "参考菜", budget: "预算内", safe: "明确符合", unknown: "标签未知", filtered: "条件后" };
            return `<span><small>${labels[key] || key}</small><strong>${value}</strong></span>`;
          }).join("")}
        </div>
        ${diagnosis.footnote ? `<p class="cause-footnote">${escapeHTML(diagnosis.footnote)}</p>` : ""}
        <div class="state-actions">${actions}</div>
        <details class="reason-warnings">
          <summary>查看服务端原始提示</summary>
          <p>${escapeHTML(warnings || "服务端未提供额外说明。")}</p>
        </details>
      </div>
    `;
    hydrateIcons(dom["results-content"]);
    state.currentPlan = null;
    return;
  }
  if (result.status === "degraded") {
    const degradation = degradedInfo(result);
    dom["results-content"].innerHTML = `
      <div class="empty-state degraded-empty" data-cause="${escapeHTML(degradation.kind)}">
        <span class="state-icon">${icon(degradation.icon)}</span>
        <h3>${escapeHTML(degradation.title)}，未返回可用餐盘</h3>
        <p>${escapeHTML(warnings || degradation.detail)}</p>
        <div class="state-actions">
          <button class="button button-primary" type="button" data-action="retry-plan">${icon("refresh")} 重新生成</button>
          <button class="button button-secondary" type="button" data-action="open-menu-sources">${icon("database")} 查看菜单来源</button>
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
  dom["candidate-note"].hidden = true;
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
  state.lastEvents = actualEvents;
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
  renderDecisionLab(actualEvents, meta);
}

function renderOverview() {
  if (!dom["overview-dish-count"]) return;
  const menu = state.menu || [];
  const dishes = menu.length;
  const canteens = new Set(menu.map((dish) => dish.canteen).filter(Boolean)).size;
  const available = menu.filter((dish) => dish.available === true).length;
  const demo = menu.filter((dish) => dish.origin === "demo").length;
  const collected = menu.filter((dish) => dish.origin === "collected").length;
  const needsReview = menu.filter((dish) => dish.review_state === "needs_review").length;
  const verified = menu.filter((dish) => dish.review_state === "verified").length;
  const referenceEligible = menu.filter((dish) => dish.reference_eligible === true).length;
  const unknownOrigin = Math.max(0, dishes - demo - collected);
  const unknownFacts = menu.reduce(
    (count, dish) => count + ["spicy", "meat", "egg", "mushroom"].filter((key) => dish[key] == null).length,
    0
  );
  dom["overview-dish-count"].textContent = dishes ? String(dishes) : "—";
  dom["overview-canteen-count"].textContent = dishes ? String(canteens) : "—";
  dom["overview-available-count"].textContent = dishes ? String(available) : "—";
  dom["overview-record-count"].textContent = String(state.records.length);
  dom["overview-mode"].textContent = state.adapterMode === "mock"
    ? "Mock 合同"
    : state.menuMeta.menu_mode === "campus" ? "校园参考 · OCR整理" : "HTTP 菜单";

  const sourceRows = [
    { key: "collected", label: "已采集", count: collected, className: "source-collected" },
    { key: "demo", label: "演示数据", count: demo, className: "source-demo" },
    { key: "unknown", label: "来源未知", count: unknownOrigin, className: "source-unknown" }
  ];
  dom["overview-source-mix"].innerHTML = sourceRows.map((row) => `
    <div class="source-row">
      <div><span class="source-label"><i class="${row.className}"></i>${row.label}</span><strong>${row.count}</strong></div>
      <span class="source-track"><span class="${row.className}" style="width:${dishes ? Math.round((row.count / dishes) * 100) : 0}%"></span></span>
    </div>
  `).join("");
  dom["overview-data-note"].textContent = dishes
    ? `${state.adapterMode === "mock" ? "当前为合同 Mock" : `当前来自 /api/menu · ${state.menuMeta.school}`}。${
      collected ? `${collected} 道有采集来源，${needsReview} 道待人工核验，${verified} 道已核验；` : "没有已采集菜单；"
    }${referenceEligible ? `${referenceEligible} 道具备参考推荐资格；` : ""}${unknownFacts} 个配料字段为未知。`
    : "尚未读取菜单来源。";

  if (state.currentPlan) {
    const plan = state.currentPlan;
    const isSaved = isCurrentPlanSaved(plan);
    dom["overview-meal"].innerHTML = `
      <div class="today-plan">
        <div class="today-plan-top">
          <div>
            <span class="evidence-tag ${state.adapterMode === "mock" ? "demo" : "collected"}">${state.adapterMode === "mock" ? "Mock 餐盘" : "当前餐盘"}</span>
            <h3>${escapeHTML(plan.title)}</h3>
          </div>
          <strong class="today-price">¥${escapeHTML(formatFen(plan.price_fen))}</strong>
        </div>
        <div class="today-dishes">${(plan.items || []).map((dish) => `<span>${escapeHTML(dish.name)}</span>`).join("")}</div>
        <p>${escapeHTML(plan.reason || "根据当前条件生成。")}</p>
        <div class="today-actions">
          <button class="button button-primary button-small" type="button" data-overview-target="plan">${icon("sparkles")} 查看餐盘</button>
          <button class="button button-secondary button-small" type="button" data-overview-target="${isSaved ? "records" : "plan"}">${icon(isSaved ? "check" : "notebook")} ${isSaved ? "已记入今天" : "去记录"}</button>
        </div>
      </div>
    `;
  } else {
    dom["overview-meal"].innerHTML = `
      <div class="overview-empty">
        <span data-icon="bowl"></span>
        <strong>还没有当前餐盘</strong>
        <p>选择这一餐的预算、食堂和目标，生成后再回到这里查看摘要。</p>
        <button class="button button-primary button-small" type="button" data-overview-target="plan">开始配餐</button>
      </div>
    `;
  }

  const planNutritionUnknown = state.currentPlan?.nutrition?.method === "unknown" ||
    !state.currentPlan?.nutrition;
  dom["overview-quality"].innerHTML = `
    <div class="quality-list">
      <div class="quality-item"><span class="quality-icon">${icon(needsReview ? "alert" : "check")}</span><div><strong>${needsReview ? `${needsReview} 道待人工核验` : "菜单核验状态已整理"}</strong><p>${needsReview ? "OCR 整理项仅作校园参考，不冒充已核验事实。" : "已验证与未知字段分别保留。"}</p></div></div>
      <div class="quality-item"><span class="quality-icon">${icon(planNutritionUnknown ? "info" : "database")}</span><div><strong>${planNutritionUnknown ? "营养来源为未知或未生成" : nutritionMethodLabel(state.currentPlan.nutrition.method, state.currentPlan.nutrition.quality)}</strong><p>不把模板估算写成实测值。</p></div></div>
      <div class="quality-item"><span class="quality-icon">${icon(state.status?.model_configured ? "check-circle" : "info")}</span><div><strong>${state.adapterMode === "mock" ? "Mock 模式未调用产品接口" : state.status?.model_configured ? "文本模型配置完整" : "文本模型未配置"}</strong><p>${state.adapterMode === "mock" ? "页面顶部会持续提示 Mock 状态。" : "状态接口只表示配置字段齐全。"}</p></div></div>
    </div>
  `;
  hydrateIcons(dom["overview-meal"]);
  hydrateIcons(dom["overview-quality"]);
}

async function askKnowledge() {
  const question = dom["knowledge-question"].value.trim();
  const button = dom["knowledge-submit"];
  const result = dom["knowledge-result"];
  const sources = dom["knowledge-sources"];
  if (!question || button.disabled) return;
  button.disabled = true;
  sources.replaceChildren();
  result.textContent = "正在检索已复核资料…";
  try {
    const { payload } = await api.knowledge(question);
    result.textContent = knowledgeAnswerText(payload);
    appendKnowledgeSources(sources, payload.sources);
  } catch (error) {
    result.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

function knowledgeAnswerText(payload) {
  if (payload.abstained) return payload.answer;
  const mode = ["live", "live_model"].includes(payload.mode) ? "模型按来源回答" : "离线资料摘录";
  return `${mode} · ${payload.answer}`;
}

function appendKnowledgeSources(list, sources = []) {
  for (const source of sources) {
    const url = URL.canParse(source.url) ? new URL(source.url) : null;
    if (!url || url.protocol !== "https:" || url.username || url.password) continue;
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = `${source.id} · ${source.title}`;
    item.append(link, ` · ${source.scope}`);
    if (source.source_access_status === "http_verified_tls_warning") {
      item.append(" · 原站通过 HTTP 复核，HTTPS 有证书警告");
    }
    list.append(item);
  }
}

function renderDecisionLab(events = state.lastEvents.length ? state.lastEvents : state.result?.events || [], meta = state.lastRequest) {
  if (!dom["decision-events"]) return;
  const actualEvents = Array.isArray(events) ? events : [];
  const decisionResult = state.decisionResult || state.result;
  const eventByNode = (patterns) => [...actualEvents].reverse().find((event) =>
    patterns.some((pattern) => String(event.node || "").toLowerCase().includes(pattern))
  );
  const requestSummary = meta?.payload?.text || (meta?.payload
    ? `${GOAL_LABELS[meta.payload.goal] || "日常均衡"} · ¥${formatFen(meta.payload.budget_fen)}`
    : "");
  const pipeline = [
    {
      label: "用户需求",
      event: meta ? { status: "completed", detail: requestSummary || "已提交本次配餐条件" } : null
    },
    {
      label: "Supervisor",
      event: eventByNode(["supervisor"])
    },
    {
      label: "Planning / 工具",
      event: eventByNode(["planning", "menu"])
    },
    {
      label: "CP-SAT / 求解",
      event: eventByNode(["cp_sat", "solve", "optimizer"])
    },
    {
      label: "独立校验",
      event: eventByNode(["validate", "validation"])
    },
    {
      label: "Review / 解释",
      event: eventByNode(["review"])
    },
    {
      label: "最终餐盘",
      event: decisionResult ? {
        status: decisionResult.status === "infeasible" ? "completed" : decisionResult.status === "ok" ? "completed" : decisionResult.status,
        detail: decisionResult.status === "ok"
          ? `返回 ${decisionResult.plans?.length || 0} 个候选餐盘`
          : decisionResult.status === "infeasible" ? "已确认当前条件下无解" : `响应状态：${decisionResult.status}`
      } : null
    }
  ];
  const stateLabels = {
    started: "运行中",
    completed: "已完成",
    failed: "失败",
    skipped: "已跳过",
    degraded: "降级",
    not_reported: "未返回"
  };
  dom["decision-pipeline"].innerHTML = pipeline.map((stage, index) => {
    const state = stage.event?.status || "not_reported";
    return `
      <article class="pipeline-stage" data-state="${escapeHTML(state)}">
        <span class="pipeline-index">${String(index + 1).padStart(2, "0")}</span>
        <strong>${escapeHTML(stage.label)}</strong>
        <p>${escapeHTML(stage.event?.detail || "该节点未出现在本次服务端响应中")}</p>
        <span class="pipeline-state">${escapeHTML(stateLabels[state] || state.toUpperCase())}</span>
      </article>
    `;
  }).join("");
  dom["decision-mode"].textContent = state.adapterMode === "mock" ? "Mock 合同夹具" : "真实 HTTP";
  dom["decision-event-count"].textContent = `${actualEvents.length} 个事件`;
  dom["decision-events"].innerHTML = actualEvents.length
    ? actualEvents.map((event, index) => {
      const status = ["started", "completed", "failed", "skipped"].includes(event.status) ? event.status : "unknown";
      return `
        <li class="lab-event">
          <span class="lab-event-index">${String(index + 1).padStart(2, "0")}</span>
          <span class="event-icon ${status}">${icon(status === "failed" ? "alert" : status === "skipped" ? "info" : "check")}</span>
          <div>
            <div class="event-title-line"><strong>${escapeHTML(event.node || "unknown")}</strong><span class="event-status ${status}">${escapeHTML(status.toUpperCase())}</span></div>
            <p>${escapeHTML(event.detail || "服务端未提供详情")}</p>
          </div>
        </li>
      `;
    }).join("")
    : `<li class="lab-empty">${icon("route")}<div><strong>尚无本次会话事件</strong><p>生成餐盘或预览换菜后，这里只显示服务端返回的节点。</p></div></li>`;

  const requestRows = meta ? [
    ["适配器", meta.adapter === "mock" || state.adapterMode === "mock" ? "Mock 合同" : "HTTP"],
    ["端点", meta.endpoint || meta.path || "未知"],
    ["请求摘要", meta.payload?.text || "条件表单"],
    ["本机观测耗时", meta.duration_ms == null ? "未知" : `${meta.duration_ms} ms`],
    ["请求时间", meta.at ? formatFullDateTime(meta.at) : "未知"],
    ["响应状态", decisionResult?.status || "未知"]
  ] : [["状态", "尚无请求"]];
  dom["decision-request"].innerHTML = requestRows.map(([label, value]) => `<div><dt>${escapeHTML(label)}</dt><dd>${escapeHTML(value)}</dd></div>`).join("");

  const checks = Array.isArray(decisionResult?.checks) ? decisionResult.checks : [];
  const passed = checks.filter((check) => check.pass === true).length;
  const facts = [
    ["候选数量", Number.isInteger(decisionResult?.candidate_count) ? String(decisionResult.candidate_count) : "未提供"],
    ["独立校验", checks.length ? `${passed} / ${checks.length} 通过` : "未提供"],
    ["排序目标", decisionResult?.objective || "未提供"],
    ["警告", (decisionResult?.warnings || []).length ? decisionResult.warnings.join("；") : "无"]
  ];
  const citations = decisionResult?.citations || decisionResult?.knowledge?.citations;
  if (Array.isArray(citations) && citations.length) {
    facts.push(["知识引用", citations.map((citation) =>
      typeof citation === "string" ? citation : citation.title || citation.source || citation.id || "未命名来源"
    ).join("；")]);
  }
  dom["decision-facts"].innerHTML = facts.map(([label, value]) => `<div><dt>${escapeHTML(label)}</dt><dd>${escapeHTML(value)}</dd></div>`).join("");
  hydrateIcons(dom["decision-events"]);
}

function renderSourceSummary() {
  if (!state.menu.length) {
    dom["source-summary"].textContent = "尚未读取菜单来源。";
    return;
  }
  const demoCount = state.menu.filter((dish) => dish.origin === "demo").length;
  const collectedCount = state.menu.filter((dish) => dish.origin === "collected").length;
  const parts = [];
  if (state.adapterMode === "mock") parts.push("Mock 合同夹具，不代表真实菜单");
  else if (state.menuMeta.menu_mode === "campus") parts.push(`${state.menuMeta.school}校园参考模式`);
  if (demoCount) parts.push(`${demoCount} 道为演示数据`);
  if (collectedCount) parts.push(`${collectedCount} 道为已采集数据`);
  if (state.adapterMode !== "mock" && !state.status?.model_configured) parts.push("文本模型未配置");
  dom["source-summary"].textContent = `${parts.join("，")}。${state.menuMeta.notice} 未知配料和营养值保持未知。`;
}

function buildSourceDisclosure(plan) {
  const sources = plan.items.map((dish) => {
    const details = [dishVerificationLabel(dish), dish.source || "来源未提供"];
    if (dish.spice_evidence) details.push(dishSpiceDetail(dish));
    else if (typeof dish.spicy !== "boolean") details.push("辣度未知");
    if (typeof dish.meat !== "boolean") details.push("肉料未知");
    return `${dish.name} · ${details.join(" · ")}`;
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

function syncConditionControls() {
  dom["custom-budget"].value = formatFen(state.conditions.budget_fen);
  selectBudgetButton(document.querySelector(`[data-budget="${state.conditions.budget_fen}"]`));
  dom["canteen-select"].value = state.conditions.canteen;
  document.querySelectorAll("[data-taste]").forEach((button) => {
    button.classList.toggle("is-selected", button.dataset.taste === state.conditions.taste);
  });
  document.querySelectorAll("[data-goal]").forEach((button) => {
    const selected = button.dataset.goal === state.conditions.goal;
    button.classList.toggle("is-selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  document.querySelectorAll("[data-pref]").forEach((button) => {
    button.setAttribute("aria-pressed", String(state.conditions.prefs.includes(button.dataset.pref)));
  });
  renderConditionSummary();
}

function interpretRequest(text, plan = state.currentPlan, menu = state.menu) {
  const labels = [];
  const conflicts = [];
  const updates = {};
  const budgetMatch = text.match(/(?:预算|最多|不超过|控制在)\s*[¥￥]?\s*(\d{1,4}(?:\.\d{1,2})?)/)
    || text.match(/[¥￥]\s*(\d{1,4}(?:\.\d{1,2})?)/)
    || text.match(/(\d{1,4}(?:\.\d{1,2})?)\s*(?:元|块)/);
  if (budgetMatch) {
    const fen = Math.round(Number(budgetMatch[1]) * 100);
    if (fen >= 1 && fen <= 100000) {
      updates.budget_fen = fen;
      labels.push(`预算 ¥${formatFen(fen)}`);
    }
  }

  if (/所有食堂|哪个食堂都|不限食堂/.test(text)) {
    updates.canteen = "";
    labels.push("所有食堂");
  } else {
    const canteens = [...new Set(menu.map((dish) => dish.canteen).filter(Boolean))].sort((a, b) => b.length - a.length);
    const canteen = canteens.find((value) => text.includes(value));
    if (canteen) {
      updates.canteen = canteen;
      labels.push(canteen);
    }
  }

  const wantsSpicy = /想吃辣|吃点辣|来点辣|辣的/.test(text);
  const wantsMild = /不吃辣|不要辣|清淡|不辣/.test(text);
  if (wantsSpicy && wantsMild) {
    conflicts.push("同时提到“不吃辣”和“想吃辣”，需要确认口味。");
  } else if (wantsSpicy) {
    updates.taste = "spicy";
    labels.push("想吃辣");
  } else if (wantsMild) {
    updates.taste = "mild";
    labels.push("不吃辣");
  } else if (/口味不限|都可以|不忌口/.test(text)) {
    updates.taste = "all";
    labels.push("口味不限");
  }

  if (/力量|增肌|训练日|健身/.test(text)) {
    updates.goal = "strength";
    labels.push("力量训练");
  } else if (/有氧|球类|活动日|运动日/.test(text)) {
    updates.goal = "activity";
    labels.push("活动日");
  } else if (/日常均衡|休息日|普通吃饭/.test(text)) {
    updates.goal = "balanced";
    labels.push("日常均衡");
  }

  const removePrefs = new Set();
  const addPrefs = new Set();
  if (/不吃蛋|不要蛋|忌蛋|避开蛋/.test(text)) addPrefs.add("noEgg");
  if (/可以吃蛋|不用避开蛋/.test(text)) removePrefs.add("noEgg");
  if (/不吃肉|不要肉|素食|忌肉|避开肉/.test(text)) addPrefs.add("noMeat");
  if (/可以吃肉|不用避开肉/.test(text)) removePrefs.add("noMeat");
  if (/不吃菌菇|不要菌菇|忌菌菇|避开菌菇/.test(text)) addPrefs.add("noMushroom");
  if (/可以吃菌菇|不用避开菌菇/.test(text)) removePrefs.add("noMushroom");
  if (addPrefs.size || removePrefs.size) {
    updates.prefs = [...new Set([
      ...state.conditions.prefs.filter((pref) => !removePrefs.has(pref)),
      ...addPrefs
    ])];
    updates.prefs.forEach((pref) => labels.push(PREF_LABELS[pref]));
  }
  if (addPrefs.has("noMeat") && /想吃鱼|来点鱼|鱼肉/.test(text)) {
    conflicts.push("“不吃肉”和“想吃鱼”可能冲突；鱼类是否可接受需要确认。");
  }

  const preserveSegments = [...text.matchAll(/(?:保留|留下|别换|不要换)([^，。；,.!?！？]+)/g)]
    .map((match) => match[1]);
  const preserveIds = (plan?.items || [])
    .filter((dish) => preserveSegments.some((segment) => segment.includes(dish.name)))
    .map((dish) => dish.id);
  if (preserveIds.length) {
    const names = (plan?.items || []).filter((dish) => preserveIds.includes(dish.id)).map((dish) => dish.name);
    labels.push(`保留 ${names.join("、")}`);
  }

  return {
    text,
    updates,
    labels,
    conflicts,
    preserveIds,
    hasConditions: Object.keys(updates).length > 0
  };
}

function appendUnderstanding(understanding) {
  const labels = understanding.labels.length
    ? understanding.labels
    : ["继续由服务端理解你的自然语言需求"];
  const conflicts = understanding.conflicts.length
    ? `<p class="understanding-note"><strong>需要确认：</strong>${escapeHTML(understanding.conflicts.join("；"))}</p>`
    : "";
  appendMessage("assistant", `
    <div class="understanding-card">
      <div class="understanding-head">
        <strong>本次请求的条件摘要</strong>
        <span>REQUEST CONTEXT</span>
      </div>
      <div class="understanding-chips">${labels.map((label) => `<span>${escapeHTML(label)}</span>`).join("")}</div>
      ${conflicts}
      <p class="understanding-note">这些是前端从文本提炼并用于请求的条件；模型是否采纳及最终约束以服务端事件和返回方案为准。</p>
    </div>
  `);
}

function appendChatError(message, retryText) {
  appendMessage("assistant", `
    <span>${escapeHTML(message)}</span>
    <button class="chat-retry" type="button" data-chat-retry="${escapeHTML(retryText)}">${icon("refresh")} 重新尝试</button>
  `);
}

function applyGeneratedResultDirectly(result, meta, endpoint, payload, message, requestConditions = payload) {
  state.result = result;
  state.selectedPlanIndex = 0;
  state.currentPlan = result.plans?.[0] || null;
  const confirmed = confirmedConditionsFromResult(result, requestConditions);
  if (confirmed) {
    confirmed.previous_ids = state.currentPlan?.ids || [];
    commitConfirmedConditions(confirmed);
  } else {
    state.conditions.previous_ids = state.currentPlan?.ids || [];
  }
  recordDisplayedPlans(
    result,
    state.conditions,
    result.preference_basis === "reference" ? "reference" : "strict"
  );
  rememberRequest(meta, endpoint, payload, result);
  renderResults();
  renderEvents(result.events || [], state.lastRequest);
  renderSourceSummary();
  renderOverview();
  if (message) appendAssistantMessage(message);
}

function isKnowledgeQuestion(text) {
  return /[？?]|什么是|为什么|有哪些|怎么理解|有何区别|怎么样|哪些食物|有多少|有什么作用/.test(text)
    && /膳食|饮食|营养|食物|蛋白质|高蛋白|脂肪|碳水|纤维|运动|训练|食材|吃什么/.test(text)
    && !/预算|食堂|餐盘|保留|换掉|换一道|配一餐|配餐|点菜|下单/.test(text);
}

async function askKnowledgeInChat(question) {
  appendMessage("user", question);
  dom["chat-input"].value = "";
  if (/^(?:一般)?(?:饮食|营养)?知识[。！!？?]?$/.test(question)) {
    appendAssistantMessage("你想了解什么饮食知识？可以问「什么是高蛋白食物？」");
    return;
  }
  const loading = appendMessage("assistant", "正在检索已复核资料…", true);
  const requestId = ++state.requestSequence;
  setBusy(true);
  try {
    const { payload } = await api.knowledge(question);
    if (requestId !== state.requestSequence) return;
    const message = appendMessage("assistant", escapeHTML(knowledgeAnswerText(payload)));
    const sources = document.createElement("ul");
    appendKnowledgeSources(sources, payload.sources);
    if (sources.childElementCount) message.lastElementChild.append(sources);
    dom["assistant-thread"].scrollTop = dom["assistant-thread"].scrollHeight;
  } catch (error) {
    if (requestId === state.requestSequence) appendChatError(`知识问答失败：${error.message}`, question);
  } finally {
    removeLoadingMessage(loading);
    if (requestId === state.requestSequence) setBusy(false);
  }
}

function handleKeepOnly(text) {
  const match = /^(?:请)?(?:保留|留下|别换|不要换)\s*([^，。；,.!?！？]+)[。！!]?$/u.exec(text);
  if (!match) return false;
  const label = match[1].trim();
  if (/换掉|换成|换一道|预算|不吃/.test(label)) return false;
  const dishes = (state.currentPlan?.items || []).filter((dish) =>
    dish.name === label || dish.category === label
  );
  appendMessage("user", text);
  dom["chat-input"].value = "";
  state.manualSwapTargetId = null;
  if (dishes.length !== 1) {
    appendAssistantMessage("请先生成餐盘，再说要保留的完整菜名，或点击餐盘上的锁定按钮。");
    return true;
  }
  const [dish] = dishes;
  if (state.conditions.excluded_ids.includes(dish.id)) {
    appendAssistantMessage(`「${dish.name}」已在排除条件里，请先确认要保留还是排除。`);
    return true;
  }
  if (!state.conditions.required_ids.includes(dish.id)) {
    if (state.conditions.required_ids.length >= 3) {
      appendAssistantMessage("当前已锁定三道菜，请先取消其中一道再锁定。");
      return true;
    }
    state.preview = null;
    dom["swap-preview"].innerHTML = "";
    toggleRequiredDish(dish.id);
  }
  appendAssistantMessage(`已锁定「${dish.name}」。后续配餐会保留它，当前餐盘保持原样。`);
  return true;
}

async function previewSwap(rawText) {
  const text = rawText.trim();
  if (!text) {
    showToast("请先描述想吃的餐盘、预算或想换的菜。", "error");
    dom["chat-input"].focus();
    return;
  }
  if (state.connection === "offline") {
    showToast("配餐服务未连接，页面不会生成模拟结果。", "error");
    return;
  }
  if (state.busy) return;
  if (isKnowledgeQuestion(text) || /^(?:一般)?(?:饮食|营养)?知识[。！!？?]?$/.test(text)) {
    await askKnowledgeInChat(text);
    return;
  }
  if (handleKeepOnly(text)) return;

  const basePlan = state.currentPlan;
  const understanding = interpretRequest(text, basePlan, state.menu);
  const requestConditions = conditionsForRequest(understanding);
  const requestPreferenceBasis = currentPreferenceBasis(requestConditions);
  const protectedIds = [...new Set([
    ...understanding.preserveIds,
    ...requestConditions.required_ids
  ])];
  const requestTarget = basePlan
    ? inferSwapTarget(text, basePlan, state.menu, state.manualSwapTargetId, protectedIds)
    : null;
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  appendMessage("user", text);
  appendUnderstanding(understanding);
  const loadingText = state.adapterMode === "mock"
    ? "正在读取 Mock 对话合同…"
    : state.status?.model_configured
      ? "条件已整理，正在等待 Agent 与约束校验…"
      : "对话模型未启用，正在请求对话接口并准备规则回退…";
  const loading = appendMessage("assistant", loadingText, true);
  dom["chat-input"].value = "";
  setBusy(true);
  const requestId = ++state.requestSequence;
  const previousIds = [...(basePlan?.ids || [])];
  const excludedIds = [...new Set([
    ...requestConditions.excluded_ids,
    ...(requestTarget ? [requestTarget.dish.id] : [])
  ])];
  const chatPayload = getConditionsPayload({
    previous_ids: previousIds,
    excluded_ids: excludedIds,
    text
  }, requestConditions, "strict");
  let requestSignature = state.recommendationSignature;

  try {
    let chatResult;
    let chatMeta;
    try {
      const response = await api.chat(chatPayload);
      chatResult = response.payload;
      chatMeta = response.meta;
    } catch (error) {
      if (requestId !== state.requestSequence || requestSignature !== state.recommendationSignature) {
        removeLoadingMessage(loading);
        return;
      }
      if (error.kind === "network") setConnection("offline");
      removeLoadingMessage(loading);
      appendChatError(`对话请求失败：${error.message}`, text);
      showToast(error.message, "error");
      return;
    }
    if (requestId !== state.requestSequence || requestSignature !== state.recommendationSignature) {
      removeLoadingMessage(loading);
      return;
    }

    if (hasUsablePlans(chatResult)) {
      rememberRequest(chatMeta, "POST /api/chat", chatPayload, chatResult);
      renderEvents(chatResult.events || [], state.lastRequest);
      if (basePlan) {
        const preview = createSwapPreview(chatResult, basePlan, text, {
          origin: "live_model",
          endpoint: "POST /api/chat",
          meta: chatMeta,
          understanding,
          confirmedConditions: confirmedConditionsFromResult(chatResult, chatPayload),
          requestConditions,
          preferenceBasis: "strict"
        });
        showSwapPreview(preview);
        removeLoadingMessage(loading);
        appendAssistantMessage(chatResult.status === "degraded"
          ? `${degradedChatMessage(chatResult)} 价格差值如下，确认后才应用。`
          : "服务端已返回新餐盘和真实执行事件。价格差值如下，确认后才应用。");
      } else {
        removeLoadingMessage(loading);
        applyGeneratedResultDirectly(
          chatResult,
          chatMeta,
          "POST /api/chat",
          chatPayload,
          chatResult.status === "degraded"
            ? `${degradedChatMessage(chatResult)} 建议与实际事件可在下方查看。`
            : "已根据本轮条件生成配餐方案。推荐理由与实际事件可在下方查看。",
          requestConditions
        );
      }
      renderSourceSummary();
      return;
    }

    if (chatResult.status === "degraded") {
      rememberRequest(chatMeta, "POST /api/chat", chatPayload, chatResult);
      renderEvents(chatResult.events || [], state.lastRequest);
      removeLoadingMessage(loading);
      if (!basePlan) {
        state.result = chatResult;
        state.currentPlan = null;
        state.selectedPlanIndex = 0;
        renderResults();
        renderOverview();
      }
      appendAssistantMessage(`${degradedInfo(chatResult).title}：${(chatResult.warnings || []).join("；") || "服务未返回可用餐盘。"}`);
      return;
    }

    if (chatResult.status === "needs_clarification"
        && (state.status?.model_configured || state.adapterMode === "mock")) {
      rememberRequest(chatMeta, "POST /api/chat", chatPayload, chatResult);
      renderEvents(chatResult.events || [], state.lastRequest);
      removeLoadingMessage(loading);
      if (!basePlan) {
        state.result = chatResult;
        state.currentPlan = null;
        state.selectedPlanIndex = 0;
        renderResults();
        renderOverview();
      }
      appendAssistantMessage((chatResult.warnings || []).join("；") || "请再确认本次配餐条件。");
      return;
    }

    const accepted = confirmedConditionsFromResult(chatResult, chatPayload);
    const referenceFallback = chatResult.status === "infeasible"
      && chatResult.no_solution_reason === "ingredient_information"
      && accepted && currentPreferenceBasis(accepted) === "reference";

    if (chatResult.status === "infeasible" && !referenceFallback) {
      rememberRequest(chatMeta, "POST /api/chat", chatPayload, chatResult);
      renderEvents(chatResult.events || [], state.lastRequest);
      removeLoadingMessage(loading);
      if (!basePlan) {
        state.result = chatResult;
        state.currentPlan = null;
        state.selectedPlanIndex = 0;
        renderResults();
        renderOverview();
      }
      const conflictText = understanding.conflicts.length ? ` ${understanding.conflicts.join("；")}` : "";
      appendAssistantMessage(`当前条件下没有可行餐盘。${(chatResult.warnings || []).join("；") || "可以尝试提高预算、减少排除项或更换食堂。"}${conflictText}`);
      return;
    }

    if (!referenceFallback && (state.status?.model_configured || state.adapterMode === "mock")) {
      rememberRequest(chatMeta, "POST /api/chat", chatPayload, chatResult);
      renderEvents(chatResult.events || [], state.lastRequest);
      removeLoadingMessage(loading);
      const prompt = (chatResult.warnings || []).join("；") || understanding.conflicts.join("；") || "请再确认要更换的菜或预算限制。";
      appendAssistantMessage(prompt);
      return;
    }

    const target = requestTarget;
    const fallbackConditions = referenceFallback ? accepted : requestConditions;
    const fallback = referenceFallback
      ? getConditionsPayload({}, accepted, "reference")
      : basePlan && target
        ? buildRuleFallbackPayload(chatPayload, basePlan, target, state.menu, understanding)
        : { ...chatPayload, previous_ids: [...(basePlan?.ids || [])] };
    const fallbackBasis = referenceFallback ? "reference" : requestPreferenceBasis;
    if (fallbackBasis === "reference") {
      fallback.preference_basis = "reference";
    }
    requestSignature = state.recommendationSignature;
    const response = await api.plan(fallback);
    if (requestId !== state.requestSequence || requestSignature !== state.recommendationSignature) {
      removeLoadingMessage(loading);
      return;
    }
    const planResult = response.payload;
    removeLoadingMessage(loading);

    if (hasUsablePlans(planResult)) {
      rememberRequest(response.meta, "POST /api/plan", fallback, planResult);
      renderEvents(planResult.events || [], state.lastRequest);
      if (basePlan && target) {
        const preview = createSwapPreview(planResult, basePlan, text, {
          origin: "rule_fallback",
          endpoint: "POST /api/plan",
          meta: response.meta,
          target,
          understanding,
          confirmedConditions: confirmedConditionsFromResult(planResult, fallback),
          requestConditions: fallbackConditions,
          preferenceBasis: fallbackBasis
        });
        showSwapPreview(preview);
        appendAssistantMessage(planResult.status === "degraded"
          ? `${degradedChatMessage(planResult)} 价格差值如下，确认后才应用。`
          : referenceFallback
            ? "已按你选择的配料参考模式找到换菜方案。预算、忌口和锁定仍生效，确认后才应用。"
            : `对话服务未启用，已明确降级为“${target.dish.name}”的规则换菜预览。事件来自本次 /api/plan 响应。`);
      } else {
        applyGeneratedResultDirectly(
          planResult,
          response.meta,
          "POST /api/plan",
          fallback,
          planResult.status === "degraded"
            ? `${degradedChatMessage(planResult)} 建议与实际事件可在下方查看。`
            : referenceFallback
              ? "已按你选择的配料参考模式找到餐盘。预算、忌口和锁定仍生效，实际配料以食堂为准。"
              : "对话服务未启用，已按上方条件摘要生成规则餐盘；这不是模型生成内容。",
          fallbackConditions
        );
      }
      renderSourceSummary();
    } else {
      rememberRequest(response.meta, "POST /api/plan", fallback, planResult);
      renderEvents(planResult.events || [], state.lastRequest);
      if (!referenceFallback) {
        state.result = planResult;
        state.selectedPlanIndex = 0;
        state.currentPlan = null;
        renderResults();
        renderOverview();
      }
      appendAssistantMessage(`当前规则下仍没有可行方案。${(planResult.warnings || []).join("；") || "请尝试调整预算、食堂或排除条件。"}`);
    }
  } catch (error) {
    if (requestId !== state.requestSequence || requestSignature !== state.recommendationSignature) {
      removeLoadingMessage(loading);
      return;
    }
    removeLoadingMessage(loading);
    appendChatError(`请求未完成：${error.message}`, text);
    if (error.kind === "network") setConnection("offline");
    showToast(error.message, "error");
  } finally {
    if (requestId === state.requestSequence) setBusy(false);
    if (requestId === state.requestSequence) state.manualSwapTargetId = null;
  }
}

function inferSwapTarget(text, plan, menu, manualId = null, preserveIds = []) {
  if (!plan?.items?.length) return null;
  const preserved = new Set(preserveIds);
  if (manualId && !preserved.has(manualId)) {
    const dish = plan.items.find((item) => item.id === manualId);
    if (dish) return { dish, reason: "manual", desiredTerm: null };
  }
  const candidates = plan.items.filter((dish) => !preserved.has(dish.id));
  const sortedDishes = [...candidates].sort((a, b) => b.name.length - a.name.length);
  const explicit = sortedDishes.find((dish) => text.includes(dish.name));
  if (explicit) return { dish: explicit, reason: "name", desiredTerm: desiredTermFromText(text) };

  if (/最贵|贵一点|省钱|便宜/.test(text)) {
    const dish = [...candidates].sort((a, b) => Number(b.price_fen) - Number(a.price_fen))[0];
    if (dish) return { dish, reason: "price", desiredTerm: null };
  }

  const categoryMatchers = [
    ["蔬菜", /蔬菜|时蔬|青菜|素菜/],
    ["主食", /主食|米饭|饭/],
    ["配菜", /配菜|荤菜|肉菜|蛋白质/]
  ];
  const explicitSwapCategory = text.match(/换(?:掉|下|另一道|一道|个)\s*(主食|配菜|蔬菜)(?=$|[，,。；;！？!?])/u)?.[1];
  const category = explicitSwapCategory || categoryMatchers.find(([, pattern]) => pattern.test(text))?.[0];
  if (category) {
    const dish = candidates.find((item) => item.category === category);
    if (dish) return { dish, reason: "category", desiredTerm: desiredTermFromText(text) };
  }

  const desiredTerm = desiredTermFromText(text);
  const requestedDish = desiredTerm
    ? menu.find((dish) => dish.available === true && dish.name.includes(desiredTerm))
    : null;
  if (requestedDish) {
    const dish = candidates.find((item) => item.category === requestedDish.category);
    if (dish) return { dish, reason: "desired_food", desiredTerm };
  }

  const dishByName = menu.find((dish) => dish.available === true && text.includes(dish.name));
  if (dishByName) {
    const sameCategory = candidates.find((item) => item.category === dishByName.category);
    if (sameCategory) return { dish: sameCategory, reason: "name", desiredTerm: dishByName.name };
  }
  return null;
}

function desiredTermFromText(text) {
  const candidates = ["鱼", "鸡", "鸭", "牛", "猪", "豆腐", "豆干", "蛋", "玉米", "红薯", "杂粮", "西兰花", "白菜", "生菜", "包菜", "南瓜", "胡萝卜", "蘑菇", "木耳"];
  return candidates.find((term) => text.includes(term)) || null;
}

function buildRuleFallbackPayload(chatPayload, plan, target, menu, understanding = null) {
  const remainingIds = plan.items
    .filter((dish) => dish.id !== target.dish.id)
    .map((dish) => dish.id);
  const requiredIds = [...new Set([
    ...(chatPayload.recommendation_context?.required_ids || []),
    ...(understanding?.preserveIds || [])
  ])];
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
    excluded_ids: [...excludedIds],
    recommendation_context: {
      ...(chatPayload.recommendation_context || { recent_plan_ids: [] }),
      required_ids: requiredIds
    }
  };
}

function createSwapPreview(result, beforePlan, text, context, planIndex = 0) {
  const afterPlan = result.plans?.[planIndex];
  if (!afterPlan) return null;
  const beforeIds = new Set(beforePlan.ids || []);
  const afterIds = new Set(afterPlan?.ids || []);
  const removed = beforePlan.items.filter((dish) => !afterIds.has(dish.id));
  const added = (afterPlan?.items || []).filter((dish) => !beforeIds.has(dish.id));
  return {
    text,
    beforePlan,
    afterPlan,
    planIndex,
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
  if (!preview) return;
  state.preview = preview;
  const beforeNames = preview.removed.map((dish) => dish.name).join("、") || "无";
  const afterNames = preview.added.map((dish) => dish.name).join("、") || "无";
  const degradation = degradedInfo(preview.result);
  const mode = degradation?.title || (preview.context.origin === "live_model" ? "对话服务" : "规则回退");
  const warnings = preview.result.warnings || [];
  const proteinDelta = preview.nutritionDelta.protein;
  const proteinText = proteinDelta
    ? `${formatSigned(proteinDelta[0])}–${formatSigned(proteinDelta[1])} g`
    : "未知";
  dom["swap-preview"].innerHTML = `
    <div class="swap-preview-card${degradation ? " is-degraded" : ""}">
      <div class="swap-preview-top">
        <strong>换菜预览</strong>
        <span class="swap-mode">${escapeHTML(mode)}</span>
      </div>
      ${degradation ? `<div class="swap-degraded-note" role="status">
        ${icon(degradation.icon)}
        <span><strong>${escapeHTML(degradation.title)}</strong> ${escapeHTML(degradation.detail)}${warnings.length ? ` 服务端提示：${escapeHTML(warnings.join("；"))}` : ""}</span>
      </div>` : ""}
      ${preview.result.plans?.length > 1 ? `<div class="swap-plan-options" role="tablist" aria-label="可应用的已校验餐盘">
        ${preview.result.plans.map((plan, index) => `<button type="button" class="${index === preview.planIndex ? "is-selected" : ""}" data-swap-plan-index="${index}" role="tab" aria-selected="${index === preview.planIndex}">
          <span>0${index + 1}</span><small>¥${escapeHTML(formatFen(plan.price_fen))}</small>
        </button>`).join("")}
      </div>` : ""}
      <div class="swap-flow">
        <div class="swap-side"><small>替换前</small><strong>${escapeHTML(beforeNames)}</strong></div>
        ${icon("arrow-right")}
        <div class="swap-side"><small>替换后${preview.afterPlan.items.some((dish) => dish.spice_evidence?.level === "reference") ? " · 辣度为参考" : ""}</small><strong>${escapeHTML(afterNames)}</strong></div>
      </div>
      <div class="swap-diff-grid">
        <div class="swap-diff"><small>价格差值</small><strong class="${priceDeltaClass(preview.priceDelta)}">${escapeHTML(formatPriceDelta(preview.priceDelta))}</strong></div>
        <div class="swap-diff"><small>蛋白质区间差值</small><strong>${escapeHTML(proteinText)}</strong></div>
      </div>
      <p class="swap-diff-note">${degradation
        ? "该餐盘已通过预算、供应、排除与锁定条件校验；降级不影响硬约束结果，营养区间不是“健康排名”。"
        : "新餐盘仍需通过服务端预算、供应和排除条件核验。营养区间不是“健康排名”。"}</p>
      <div class="swap-actions">
        <button class="button button-secondary button-small" type="button" data-swap-action="cancel">暂不更换</button>
        <button class="button button-primary button-small" type="button" data-swap-action="apply">${icon("check")} 应用新餐盘</button>
      </div>
    </div>
  `;
  hydrateIcons(dom["swap-preview"]);
  dom["swap-preview"].scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function selectSwapPreviewPlan(index) {
  if (!state.preview || index === state.preview.planIndex) return;
  const next = createSwapPreview(
    state.preview.result,
    state.preview.beforePlan,
    state.preview.text,
    state.preview.context,
    index
  );
  showSwapPreview(next);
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
  const removedIds = state.preview.removed.map((dish) => dish.id);
  const confirmed = state.preview.context.confirmedConditions || {
    ...state.conditions
  };
  const preview = state.preview;
  const requiredIds = [...(confirmed.required_ids || state.conditions.required_ids)];
  commitConfirmedConditions({
    ...confirmed,
    previous_ids: [...(preview.afterPlan.ids || [])],
    excluded_ids: [...new Set([...(confirmed.excluded_ids || state.conditions.excluded_ids), ...removedIds])],
    required_ids: requiredIds
  });
  state.currentPlan = preview.afterPlan;
  state.result = preview.result;
  state.selectedPlanIndex = preview.planIndex;
  state.preview = null;
  recordDisplayedPlans(
    state.result,
    state.conditions,
    preview.context.preferenceBasis || (state.result.preference_basis === "reference" ? "reference" : "strict")
  );
  dom["swap-preview"].innerHTML = "";
  renderResults();
  renderSourceSummary();
  appendAssistantMessage("新餐盘已应用。你可以继续调整条件或记入今天。");
  showToast("换菜已应用，餐盘与差值已更新。");
}

function resetConversation() {
  state.requestSequence += 1;
  state.busy = false;
  clearRecommendationHistory();
  state.conditions.previous_ids = [];
  state.conditions.excluded_ids = [];
  state.conditions.required_ids = [];
  state.currentPlan = null;
  state.result = null;
  state.selectedPlanIndex = 0;
  state.preview = null;
  state.manualSwapTargetId = null;
  state.lastRequest = null;
  state.decisionResult = null;
  state.lastEvents = [];
  dom["swap-preview"].innerHTML = "";
  dom["chat-input"].value = "";
  dom["assistant-thread"].innerHTML = `
    <div class="message message-assistant">
      <span class="message-avatar" aria-hidden="true"><span data-icon="sparkles"></span></span>
      <div><p>新会话已开始。预算、食堂、口味和饮食限制仍保留在表单中，餐盘与排除历史已清空。</p></div>
    </div>
  `;
  hydrateIcons(dom["assistant-thread"]);
  dom["candidate-tabs"].innerHTML = "";
  dom["results-content"].innerHTML = `
    <div class="empty-state">
      <span class="state-icon">${icon("sparkles")}</span>
      <h3>准备生成新餐盘</h3>
      <p>上一会话的保留菜和排除菜已清除，当前表单条件保持不变。</p>
      <div class="state-actions"><button class="button button-primary" type="button" data-action="retry-plan">${icon("arrow-right")} 生成餐盘</button></div>
    </div>
  `;
  hydrateIcons(dom["results-content"]);
  syncConditionControls();
  renderEvents([], null);
  renderOverview();
  setBusy(false);
  showToast("新会话已开始，历史排除与保留状态已清除。");
}

function cancelSwap() {
  state.preview = null;
  dom["swap-preview"].innerHTML = "";
  appendAssistantMessage("已保留原餐盘。");
}

function resetMenuView() {
  state.menuVisibleLimit = MENU_PAGE_SIZE;
  renderMenu();
}

function clearMenuFilters() {
  dom["menu-search"].value = "";
  dom["menu-canteen"].value = "";
  dom["menu-floor"].value = "";
  dom["menu-category"].value = "";
  resetMenuView();
}

function renderMenu() {
  if (!state.menu.length) {
    dom["menu-list"].innerHTML = `<div class="menu-list-empty">菜单尚未加载。</div>`;
    dom["menu-result-summary"].textContent = "菜单尚未加载";
    return;
  }
  const query = dom["menu-search"].value.trim().toLowerCase();
  const compactQuery = query.replace(/[¥￥元\s]/g, "");
  const canteen = dom["menu-canteen"].value;
  const floor = dom["menu-floor"].value;
  const category = dom["menu-category"].value;
  const filtered = state.menu.filter((dish) => {
    const haystack = [
      dish.name,
      dish.window,
      dish.canteen,
      dishFloor(dish),
      dish.category,
      dish.source,
      ...priceSearchTexts(dish)
    ].filter(Boolean).join(" ").toLowerCase();
    const priceMatch = compactQuery && priceSearchTexts(dish).some((value) =>
      value.toLowerCase().includes(compactQuery)
    );
    return (!query || haystack.includes(query) || priceMatch) &&
      (!canteen || dish.canteen === canteen) &&
      (!floor || dishFloor(dish) === floor) &&
      (!category || dish.category === category);
  });
  state.menuFilteredCount = filtered.length;
  if (!filtered.length) {
    dom["menu-result-summary"].textContent = "0 条结果";
    dom["menu-list"].innerHTML = `<div class="menu-list-empty"><strong>没有符合筛选条件的菜品</strong><p>试试缩短菜名、调整价格或清除食堂与楼层筛选。</p></div>`;
    return;
  }
  const visible = filtered.slice(0, state.menuVisibleLimit);
  const hasMore = filtered.length > visible.length;
  dom["menu-result-summary"].textContent = `显示 ${visible.length} / ${filtered.length} 条结果${
    state.adapterMode === "mock" ? " · Mock 合同" : ""
  }`;
  dom["menu-list"].innerHTML = visible.map((dish) => {
    const style = CATEGORY_STYLE[dish.category] || CATEGORY_STYLE["配菜"];
    const available = dish.available === true ? "供应已确认" : dish.available === false ? "已售罄" : "供应未知";
    const availabilityClass = dish.available === true ? "collected" : dish.available === false ? "unknown" : "demo";
    const floorLabel = dishFloor(dish);
    return `
      <article class="menu-list-item" data-menu-floor="${escapeHTML(floorLabel)}" data-dish-id="${escapeHTML(dish.id)}">
        <span class="dish-visual" style="--dish-bg:${style.bg};--dish-color:${style.color};--dish-accent:${style.accent}" aria-hidden="true">${icon(style.icon)}</span>
        <div class="dish-copy">
          <div class="dish-name-line">
            <strong class="dish-name">${escapeHTML(dish.name)}</strong>
            <span class="category-tag">${escapeHTML(dish.category)}</span>
            <span class="evidence-tag ${availabilityClass}">${escapeHTML(available)}</span>
          </div>
          <div class="dish-meta">
            <span>${escapeHTML(dishLocation(dish) || "位置未知")}</span>
            <span>${escapeHTML(dishVerificationLabel(dish))}</span>
            <span>${escapeHTML(dishNutritionLabel(dish))}</span>
          </div>
          <details class="source-disclosure">
            <summary>${dish.nutrition || dish.ingredient_reference ? "营养、配料与来源" : "来源"}</summary>
            <div>
              ${escapeHTML(dish.source || "来源未提供")} · ${escapeHTML(dishVerificationLabel(dish))} · ${escapeHTML(dishNutritionLabel(dish))}
              ${dish.nutrition?.method === "reference_template_estimate" ? `<p>${escapeHTML(dishNutritionRanges(dish.nutrition))}</p>` : ""}
              ${dish.ingredient_reference ? `<p>${escapeHTML(dishIngredientReference(dish.ingredient_reference))}</p>` : ""}
              ${dish.spice_evidence ? `<p>${escapeHTML(dishSpiceDetail(dish))}</p>` : ""}
              ${dish.spice_evidence?.level === "reference" ? `<p>${escapeHTML(SPICE_REFERENCE_NOTE)}</p>` : ""}
            </div>
          </details>
        </div>
        <span class="dish-price">${escapeHTML(dishPriceLabel(dish))}</span>
      </article>
    `;
  }).join("") + (hasMore ? `
    <div class="menu-load-more">
      <button class="button button-secondary" type="button" data-menu-action="load-more">
        再显示 ${Math.min(MENU_PAGE_SIZE, filtered.length - visible.length)} 道
      </button>
    </div>
  ` : "");
  hydrateIcons(dom["menu-list"]);
}

function handlePreviewFile(file) {
  state.previewFile = file;
  state.previewDraft = null;
  if (!file) {
    dom["menu-image-name"].textContent = "JPEG 或 PNG，单张上传";
    dom["menu-preview-submit"].disabled = true;
    return;
  }
  if (!["image/jpeg", "image/png"].includes(file.type)) {
    state.previewFile = null;
    dom["menu-image-name"].textContent = "格式不支持，请选择 JPEG 或 PNG";
    dom["menu-preview-submit"].disabled = true;
    showToast("菜单图片须为 JPEG 或 PNG。", "error");
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    state.previewFile = null;
    dom["menu-image-name"].textContent = "图片超过 5 MiB";
    dom["menu-preview-submit"].disabled = true;
    showToast("菜单图片不能超过 5 MiB。", "error");
    return;
  }
  dom["menu-image-name"].textContent = `${file.name} · ${(file.size / 1024).toFixed(1)} KiB`;
  dom["menu-preview-submit"].disabled = false;
  dom["draft-result"].innerHTML = `
    <div class="draft-ready">
      <span data-icon="scan"></span>
      <div><strong>图片已选择</strong><p>点击“提交识别”后才会发送到当前适配器。</p></div>
    </div>
  `;
  hydrateIcons(dom["draft-result"]);
}

async function submitMenuPreview() {
  if (!state.previewFile) {
    showToast("请先选择一张菜单图片。", "error");
    return;
  }
  dom["menu-preview-submit"].disabled = true;
  dom["draft-result"].innerHTML = `
    <div class="draft-loading" role="status">
      <span class="typing-dots"><i></i><i></i><i></i></span>
      <span>正在读取草稿字段…</span>
    </div>
  `;
  try {
    const { payload, meta } = await api.preview(state.previewFile);
    state.previewDraft = payload;
    renderDraft(payload, meta);
  } catch (error) {
    renderDraftError(error);
  } finally {
    dom["menu-preview-submit"].disabled = !state.previewFile;
  }
}

function renderDraft(draft, meta) {
  const rows = Array.isArray(draft?.rows) ? draft.rows : [];
  const warnings = Array.isArray(draft?.warnings) ? draft.warnings : [];
  dom["draft-result"].innerHTML = `
    <div class="draft-result-head">
      <div>
        <span class="evidence-tag demo">草稿 · 未导入</span>
        <strong>${rows.length} 行待核对</strong>
      </div>
      <span class="draft-adapter">${escapeHTML(meta?.mode === "mock" ? "Mock 合同" : "服务端识别")}</span>
    </div>
    ${warnings.length ? `<div class="draft-warnings">${icon("alert")}<span>${escapeHTML(warnings.join("；"))}</span></div>` : ""}
    <div class="draft-table-wrap">
      <table class="draft-table">
        <thead><tr><th>菜名</th><th>价格文本</th><th>单位</th><th>规格</th><th>窗口</th></tr></thead>
        <tbody>
          ${rows.map((row) => `
            <tr>
              <td>${escapeHTML(row.name || "未知")}</td>
              <td>${escapeHTML(row.price_text || "未知")}</td>
              <td>${escapeHTML(row.unit || "未知")}</td>
              <td>${escapeHTML(row.spec || "未知")}</td>
              <td>${escapeHTML(row.window || "未知")}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
    <p class="draft-footnote">识别草稿不会自动替换菜单。价格、供应、来源及过敏原需人工核对，再由 A 组导入。</p>
  `;
  hydrateIcons(dom["draft-result"]);
}

function renderDraftError(error) {
  const unavailable = error.status === 503;
  dom["draft-result"].innerHTML = `
    <div class="draft-error" role="alert">
      <span class="state-icon">${icon("alert")}</span>
      <div>
        <strong>${unavailable ? "图片识别当前不可用" : "识别草稿未完成"}</strong>
        <p>${escapeHTML(error.message || "请检查服务配置后重试。")}${error.code ? ` · ${escapeHTML(error.code)}` : ""}</p>
        <button class="button button-secondary button-small" type="button" data-draft-action="retry">${icon("refresh")} 重新尝试</button>
      </div>
    </div>
  `;
  hydrateIcons(dom["draft-result"]);
}

function switchView(view, updateHash = true) {
  if (!["overview", "plan", "menu", "decision", "records"].includes(view)) return;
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
  if (view === "overview") renderOverview();
  if (view === "decision") renderDecisionLab();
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
  renderOverview();
  showToast("已记入今天 · 当前仅保存在本机浏览器。");
}

function removeRecord(id) {
  state.records = state.records.filter((record) => record.id !== id);
  persistRecords();
  renderResults();
  renderRecords();
  renderOverview();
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
  switchView(["overview", "plan", "menu", "decision", "records"].includes(initialView) ? initialView : "overview", false);
  renderOverview();
  renderDecisionLab();
  initializeApp();
}

window.NutriCampus = {
  state,
  api,
  formatFen,
  renderOverview,
  renderDecisionLab,
  diagnoseNoSolution,
  interpretRequest,
  dishFloor,
  inferSwapTarget,
  nutritionDelta,
  createSwapPreview,
  buildRuleFallbackPayload
};

init();
