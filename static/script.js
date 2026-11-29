(() => {
  "use strict";

  const tg = window.Telegram?.WebApp || null;

  if (tg) {
    tg.ready();
    tg.expand();
  }

  const initData = tg?.initData || "";

  const state = {
    tab: "shop",
    category: "all",
    me: null,
    categories: [],
    products: [],
    history: null,
    selectedProduct: null,
    submittingTopup: false,
    submittingOrder: false,
    pendingTopup: null,
    pendingOrder: null,
  };

  const $ = (id) => document.getElementById(id);

  function setText(id, value) {
    const el = $(id);
    if (el) el.textContent = String(value ?? "");
  }

  function formatUzs(value) {
    const number = Number(value || 0);

    if (!Number.isFinite(number)) return "0 UZS";

    return `${number.toLocaleString("ru-RU").replace(/\u00a0/g, " ")} UZS`;
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function showToast(message) {
    const el = $("toast");
    if (!el) return;

    el.textContent = String(message || "Произошла ошибка");
    el.classList.remove("hidden");

    clearTimeout(showToast.timer);

    showToast.timer = setTimeout(() => {
      el.classList.add("hidden");
    }, 3000);
  }

  function createIdempotencyKey(prefix) {
    let random;

    if (window.crypto?.randomUUID) {
      random = window.crypto.randomUUID();
    } else {
      const bytes = new Uint8Array(16);

      if (window.crypto?.getRandomValues) {
        window.crypto.getRandomValues(bytes);
        random = Array.from(bytes)
          .map((b) => b.toString(16).padStart(2, "0"))
          .join("");
      } else {
        random = `${Date.now()}_${Math.random()}`;
      }
    }

    return `${prefix}_${random}`;
  }

  async function apiRequest(path, options = {}) {
    if (!initData) {
      throw new Error("Откройте магазин через Telegram");
    }

    const headers = {
      "Content-Type": "application/json",
      "X-Telegram-Init-Data": initData,
      ...(options.headers || {}),
    };

    const response = await fetch(path, {
      method: options.method || "GET",
      headers,
      body: options.body !== undefined
        ? JSON.stringify(options.body)
        : undefined,
    });

    const payload = await response.json().catch(() => ({}));

    if (!response.ok || payload.ok === false) {
      throw new Error(
        payload.error ||
        payload.message ||
        `Ошибка запроса: ${response.status}`
      );
    }

    return Object.prototype.hasOwnProperty.call(payload, "data")
      ? payload.data
      : payload;
  }

  function showAuthNotice(message) {
    const notice = $("authNotice");
    if (!notice) return;

    notice.textContent = message;
    notice.classList.remove("hidden");
  }

  function hideAuthNotice() {
    $("authNotice")?.classList.add("hidden");
  }

  function switchTab(tabName) {
    const allowedTabs = [
      "shop",
      "catalog",
      "rating",
      "bonuses",
      "history",
      "profile",
    ];

    if (!allowedTabs.includes(tabName)) return;

    state.tab = tabName;

    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle(
        "active",
        panel.id === `tab-${tabName}`
      );
    });

    document.querySelectorAll(".nav-btn").forEach((button) => {
      const selected =
        button.dataset.tab === tabName ||
        (tabName === "catalog" && button.dataset.tab === "shop");

      button.classList.toggle("active", selected);
    });

    if (tabName === "history" && initData) {
      loadHistory().catch((error) => showToast(error.message));
    }

    if (tabName === "rating") {
      setText(
        "ratingList",
        "Рейтинг пока не подключён к серверу."
      );
    }

    if (tabName === "bonuses") {
      renderReferralInfo();
    }
  }

  function renderProfileAndWallet() {
    const me = state.me || {};
    const user = me.user || {};
    const wallet = me.wallet || {};
    const stats = me.stats || {};
    const limits = me.topup_config || {};

    const balance = wallet.balance_uzs ?? 0;
    const bonus = wallet.bonus_uzs ?? 0;

    const fullName = [
      user.first_name,
      user.last_name,
    ].filter(Boolean).join(" ") || "Пользователь";

    const username = user.username
      ? `@${user.username}`
      : "без username";

    setText("brandTitle", me.brand || "Gold Star Store");
    setText("profileName", fullName);
    setText(
      "profileHandle",
      `${username} · ID: ${user.id || "—"}`
    );

    setText("userChip", user.username ? `@${user.username}` : fullName);

    setText("homeBalance", formatUzs(balance));
    setText("homeBonus", formatUzs(bonus));
    setText("profileBalance", formatUzs(balance));
    setText("profileBonus", formatUzs(bonus));

    setText(
      "profileOrdersCount",
      stats.total_orders ?? 0
    );

    if (
      Number.isFinite(Number(limits.minimum)) &&
      Number.isFinite(Number(limits.maximum))
    ) {
      const min = Number(limits.minimum);
      const max = Number(limits.maximum);

      setText(
        "settingsLimits",
        `От ${formatUzs(min)} до ${formatUzs(max)}`
      );

      setText(
        "topupLimitsHint",
        `Допустимая сумма: от ${formatUzs(min)} до ${formatUzs(max)}.`
      );
    }
  }

  function renderCategories() {
    const home = $("homeCategories");
    const filters = $("categoryFilterBar");

    if (!home || !filters) return;

    home.innerHTML = "";
    filters.innerHTML = "";

    state.categories.forEach((category) => {
      const button = document.createElement("button");

      button.type = "button";
      button.className = "cat-tile";

      button.innerHTML = `
        <div class="cat-tile-title">
          ${escapeHtml(category.title)}
        </div>
        <div class="cat-tile-sub">Открыть</div>
      `;

      button.addEventListener("click", () => {
        state.category = category.slug;
        renderCatalog();
        switchTab("catalog");
      });

      home.appendChild(button);
    });

    const allButton = document.createElement("button");

    allButton.type = "button";
    allButton.className = "chip-btn";
    allButton.textContent = "Все";
    allButton.dataset.slug = "all";

    allButton.addEventListener("click", () => {
      state.category = "all";
      renderCatalog();
    });

    filters.appendChild(allButton);

    state.categories.forEach((category) => {
      const button = document.createElement("button");

      button.type = "button";
      button.className = "chip-btn";
      button.textContent = category.title;
      button.dataset.slug = category.slug;

      button.addEventListener("click", () => {
        state.category = category.slug;
        renderCatalog();
      });

      filters.appendChild(button);
    });
  }

  function buildProductCard(product) {
    const card = document.createElement("div");
    card.className = "product-card";

    const mode = product.fulfillment_mode === "manual"
      ? "Ручная обработка"
      : "Автоматическая обработка";

    card.innerHTML = `
      <div class="product-top">
        <div>
          <div class="product-title">
            ${escapeHtml(product.title)}
          </div>
          <div class="muted">
            ${escapeHtml(product.description || "")}
          </div>
        </div>
        <span class="product-mode">
          ${escapeHtml(mode)}
        </span>
      </div>

      <div class="product-bottom">
        <div class="product-price">
          ${formatUzs(product.price_uzs)}
        </div>
        <button class="btn btn-gold btn-sm" type="button">
          Купить
        </button>
      </div>
    `;

    card.querySelector("button")?.addEventListener("click", () => {
      openOrderModal(product);
    });

    return card;
  }

  function renderCatalog() {
    const popular = $("homePopular");
    const catalog = $("catalogList");

    if (!popular || !catalog) return;

    popular.innerHTML = "";
    catalog.innerHTML = "";

    state.products.slice(0, 3).forEach((product) => {
      popular.appendChild(buildProductCard(product));
    });

    document.querySelectorAll("#categoryFilterBar .chip-btn")
      .forEach((button) => {
        button.classList.toggle(
          "active",
          button.dataset.slug === state.category
        );
      });

    const products = state.category === "all"
      ? state.products
      : state.products.filter(
          (product) => product.category_slug === state.category
        );

    if (!products.length) {
      catalog.innerHTML = `
        <div class="empty-card">
          <p class="muted">В этой категории пока нет товаров.</p>
        </div>
      `;
      return;
    }

    products.forEach((product) => {
      catalog.appendChild(buildProductCard(product));
    });
  }

  function renderHistory() {
    const history = state.history || {};

    const topups = Array.isArray(history.topups)
      ? history.topups
      : [];

    const orders = Array.isArray(history.orders)
      ? history.orders
      : [];

    const transactions = Array.isArray(history.transactions)
      ? history.transactions
      : [];

    const topupsEl = $("topupsHistoryList");
    const ordersEl = $("ordersHistoryList");
    const txEl = $("txHistoryList");

    if (!topupsEl || !ordersEl || !txEl) return;

    topupsEl.innerHTML = topups.length
      ? topups.map((item) => `
          <div class="history-item">
            <div class="history-row-top">
              <span>Заявка #${escapeHtml(item.id)}</span>
              <span>${formatUzs(item.amount_uzs)}</span>
            </div>
            <div class="history-meta">
              Статус: ${escapeHtml(item.status || "—")}
            </div>
          </div>
        `).join("")
      : `<div class="empty-card"><p class="muted">Заявок пока нет.</p></div>`;

    ordersEl.innerHTML = orders.length
      ? orders.map((item) => {
          const total =
            item.total_price_uzs ??
            item.total_uzs ??
            0;

          return `
            <div class="history-item">
              <div class="history-row-top">
                <span>
                  ${escapeHtml(item.product_title || "Заказ")}
                  × ${escapeHtml(item.qty ?? item.quantity ?? 1)}
                </span>
                <span>${formatUzs(total)}</span>
              </div>
              <div class="history-meta">
                Получатель: ${escapeHtml(item.recipient || "—")}
                · Статус: ${escapeHtml(item.status || "—")}
              </div>
            </div>
          `;
        }).join("")
      : `<div class="empty-card"><p class="muted">Заказов пока нет.</p></div>`;

    txEl.innerHTML = transactions.length
      ? transactions.map((item) => {
          const title =
            item.description ||
            item.note ||
            item.transaction_type ||
            item.kind ||
            "Операция";

          const balanceAfter =
            item.balance_after ??
            item.balance_after_uzs ??
            0;

          const bonusAfter =
            item.bonus_after ??
            item.bonus_after_uzs ??
            0;

          return `
            <div class="history-item">
              <div class="history-row-top">
                <span>${escapeHtml(title)}</span>
                <span>${formatUzs(item.amount_uzs)}</span>
              </div>
              <div class="history-meta">
                Баланс после: ${formatUzs(balanceAfter)}
                · Бонусы: ${formatUzs(bonusAfter)}
              </div>
            </div>
          `;
        }).join("")
      : `<div class="empty-card"><p class="muted">Операций пока нет.</p></div>`;
  }

  async function loadMeAndProducts() {
    if (!initData) {
      showAuthNotice("Откройте Gold Star Store через Telegram.");
      return;
    }

    try {
      const [me, categories, products] = await Promise.all([
        apiRequest("/api/me"),
        apiRequest("/api/categories"),
        apiRequest("/api/products"),
      ]);

      state.me = me || {};
      state.categories = Array.isArray(categories) ? categories : [];
      state.products = Array.isArray(products) ? products : [];

      hideAuthNotice();

      renderProfileAndWallet();
      renderCategories();
      renderCatalog();
      renderReferralInfo();
    } catch (error) {
      showAuthNotice(error.message);

      if (error.message.includes("@GoldStarUz_News")) {
        showToast("Для доступа подпишитесь на @GoldStarUz_News");
      }

      throw error;
    }
  }

  async function loadHistory() {
    if (!initData) return;

    const result = await apiRequest("/api/history");

    state.history = result || {
      orders: [],
      topups: [],
      transactions: [],
    };

    renderHistory();
  }

  function openTopupModal() {
    const modal = $("topupModal");
    const amount = $("topupAmountInput");
    const requisites = $("topupRequisitesBox");

    if (amount) amount.value = "";
    requisites?.classList.add("hidden");
    modal?.classList.remove("hidden");

    state.pendingTopup = null;
  }

  function openOrderModal(product) {
    state.selectedProduct = product;
    state.pendingOrder = null;

    setText("orderModalTitle", product.title);
    setText("orderModalDesc", product.description || "");
    setText("orderModalPrice", formatUzs(product.price_uzs));

    const qty = $("orderQtyInput");
    if (qty) qty.value = "1";

    const recipient = $("orderRecipientInput");

    if (recipient && !recipient.value && state.me?.user?.username) {
      recipient.value = `@${state.me.user.username}`;
    }

    $("orderModal")?.classList.remove("hidden");
  }

  function bindClick(id, callback) {
    $(id)?.addEventListener("click", callback);
  }

  function renderReferralInfo() {
    setText(
      "referralStats",
      "Статистика и персональная реферальная ссылка пока не подключены к API."
    );
  }

  function initializeEvents() {
    document.querySelectorAll(".nav-btn").forEach((button) => {
      button.addEventListener("click", () => {
        switchTab(button.dataset.tab);
      });
    });

    document.querySelectorAll("[data-jump-tab]").forEach((button) => {
      button.addEventListener("click", () => {
        switchTab(button.dataset.jumpTab);
      });
    });

    bindClick("goCatalogBtn", () => switchTab("catalog"));

    bindClick("refreshHistoryBtn", async () => {
      try {
        await loadHistory();
        showToast("История обновлена");
      } catch (error) {
        showToast(error.message);
      }
    });

    bindClick("openTopupBtn", openTopupModal);

    bindClick("closeTopupModal", () => {
      $("topupModal")?.classList.add("hidden");
    });

    bindClick("closeOrderModal", () => {
      $("orderModal")?.classList.add("hidden");
    });

    bindClick("profileLanguageBtn", () => {
      $("languageBtn")?.click();
    });

    bindClick("languageBtn", () => {
      showToast("Переключение языка пока не подключено.");
    });

    bindClick("inviteFriendBtn", () => {
      showToast("Реферальная ссылка пока не предоставляется API.");
    });

    const topupButton = $("submitTopupBtn");

    topupButton?.addEventListener("click", async () => {
      if (state.submittingTopup) return;

      const amount = Number($("topupAmountInput")?.value);

      if (!Number.isSafeInteger(amount) || amount <= 0) {
        showToast("Введите корректную сумму");
        return;
      }

      state.submittingTopup = true;
      topupButton.disabled = true;

      try {
        if (
          !state.pendingTopup ||
          state.pendingTopup.amount !== amount
        ) {
          state.pendingTopup = {
            amount,
            key: createIdempotencyKey("topup"),
          };
        }

        const result = await apiRequest("/api/topups", {
          method: "POST",
          body: {
            amount_uzs: amount,
            idempotency_key: state.pendingTopup.key,
          },
        });

        const topup = result.topup || result;

        setText(
          "topupRequisitesText",
          result.requisites || topup.requisites || "Реквизиты не указаны."
        );

        $("topupRequisitesBox")?.classList.remove("hidden");

        showToast(`Заявка #${topup.id} создана`);

        state.pendingTopup = null;

        if (state.tab === "history") {
          await loadHistory();
        }
      } catch (error) {
        showToast(error.message);
      } finally {
        state.submittingTopup = false;
        topupButton.disabled = false;
      }
    });

    const orderButton = $("confirmOrderBtn");

    orderButton?.addEventListener("click", async () => {
      if (state.submittingOrder) return;

      if (!state.selectedProduct) {
        showToast("Сначала выберите товар");
        return;
      }

      const recipient = $("orderRecipientInput")?.value.trim() || "";
      const qty = Number($("orderQtyInput")?.value || 1);
      const productId = Number(state.selectedProduct.id);

      if (!Number.isSafeInteger(qty) || qty < 1 || qty > 50) {
        showToast("Количество должно быть от 1 до 50");
        return;
      }

      if (!Number.isSafeInteger(productId) || productId <= 0) {
        showToast("Некорректный товар");
        return;
      }

      const fingerprint = JSON.stringify({
        product_id: productId,
        qty,
        recipient,
      });

      if (
        !state.pendingOrder ||
        state.pendingOrder.fingerprint !== fingerprint
      ) {
        state.pendingOrder = {
          fingerprint,
          key: createIdempotencyKey("order"),
        };
      }

      state.submittingOrder = true;
      orderButton.disabled = true;

      try {
        const result = await apiRequest("/api/orders", {
          method: "POST",
          body: {
            product_id: productId,
            qty,
            recipient,
            idempotency_key: state.pendingOrder.key,
          },
        });

        const order = result.order || result;

        state.pendingOrder = null;

        $("orderModal")?.classList.add("hidden");

        await loadMeAndProducts();

        if (state.tab === "history") {
          await loadHistory();
        }

        showToast(`Заказ #${order.id} оформлен`);
      } catch (error) {
        showToast(error.message);
      } finally {
        state.submittingOrder = false;
        orderButton.disabled = false;
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initializeEvents();

    loadMeAndProducts().catch((error) => {
      console.error("Gold Star Store:", error);
    });
  });
})();