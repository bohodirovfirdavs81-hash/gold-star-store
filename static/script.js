(() => {
  "use strict";

  const tg = window.Telegram?.WebApp;

  if (tg) {
    tg.ready();
    tg.expand();

    try {
      tg.setHeaderColor("#090909");
      tg.setBackgroundColor("#090909");
    } catch (_) {}
  }

  const $ = (selector, root = document) =>
    root.querySelector(selector);

  const $$ = (selector, root = document) =>
    [...root.querySelectorAll(selector)];

  const API = "/api";

  const state = {
    tab: "home",
    categories: [],
    products: [],
    category: "all",
    profile: null
  };

  function money(value) {
    const number = Number(value);

    return Number.isFinite(number)
      ? new Intl.NumberFormat("ru-RU", {
          maximumFractionDigits: 0
        }).format(number)
      : "—";
  }

  function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    })[char]);
  }

  function unwrap(payload) {
    return payload?.data ?? payload;
  }

  function toast(message) {
    const element = $("#toast");

    element.textContent = message;
    element.classList.add("show");

    clearTimeout(toast.timer);

    toast.timer = setTimeout(() => {
      element.classList.remove("show");
    }, 2600);
  }

  function makeIdempotencyKey() {
    return "gss-" +
      Date.now().toString(36) +
      "-" +
      Math.random().toString(36).slice(2, 10);
  }

  async function api(path, options = {}) {
    const headers = {
      Accept: "application/json",
      ...(options.headers || {})
    };

    const initData = tg?.initData || "";

    if (initData) {
      headers["X-Telegram-Init-Data"] = initData;
    }

    if (options.body) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(API + path, {
      ...options,
      headers
    });

    let body = {};

    try {
      body = await response.json();
    } catch (_) {}

    if (response.status === 403) {
      const error = new Error(
        body.error ||
        "Подпишитесь на обязательный канал @GoldStarUz_News."
      );

      error.subscription = true;
      throw error;
    }

    if (!response.ok || body.ok === false) {
      throw new Error(
        body.error ||
        body.message ||
        `Ошибка запроса: ${response.status}`
      );
    }

    return unwrap(body);
  }

  function showAccess(message, retry = false) {
    [
      "homeScreen",
      "catalogScreen",
      "ratingScreen",
      "bonusesScreen",
      "profileScreen"
    ].forEach(id => {
      $("#" + id).classList.add("hidden");
    });

    $("#accessScreen").classList.remove("hidden");
    $("#accessMessage").textContent = message;
    $("#retryButton").classList.toggle("hidden", !retry);
  }

  function showTab(tab) {
    state.tab = tab;

    const screens = {
      home: "homeScreen",
      catalog: "catalogScreen",
      rating: "ratingScreen",
      bonuses: "bonusesScreen",
      profile: "profileScreen"
    };

    Object.entries(screens).forEach(([key, id]) => {
      $("#" + id).classList.toggle("hidden", key !== tab);
    });

    $("#accessScreen").classList.add("hidden");

    $$(".nav-item").forEach(button => {
      button.classList.toggle(
        "active",
        button.dataset.tab === tab
      );
    });

    if (tab === "catalog" && !state.products.length) {
      loadProducts();
    }

    if (tab === "profile") {
      renderProfile();
    }

    window.scrollTo({
      top: 0,
      behavior: "smooth"
    });
  }

  function getUser(profile) {
    return profile?.user ||
      profile?.telegram_user ||
      profile ||
      {};
  }

  function getBalance(profile) {
    return profile?.wallet?.balance ??
      profile?.balance ??
      profile?.wallet_balance ??
      profile?.user?.balance ??
      0;
  }

  function renderProfile() {
    if (!state.profile) return;

    const user = getUser(state.profile);

    const name = [
      user.first_name,
      user.last_name
    ].filter(Boolean).join(" ") ||
      user.name ||
      "Пользователь";

    const balance = money(getBalance(state.profile));

    const orders =
      state.profile?.orders_count ??
      state.profile?.order_count ??
      state.profile?.stats?.orders_count ??
      "—";

    const spentValue =
      state.profile?.spent_total ??
      state.profile?.total_spent ??
      state.profile?.stats?.spent_total;

    const spent = spentValue == null
      ? "—"
      : money(spentValue);

    $("#profileName").textContent = name;

    $("#profileUsername").textContent =
      user.username
        ? "@" + user.username
        : "Telegram аккаунт";

    $("#profileAvatar").textContent =
      (name.trim()[0] || "G").toUpperCase();

    $("#welcomeName").textContent =
      `Здравствуйте, ${name.split(" ")[0]}`;

    $("#balanceValue").textContent = balance;

    $("#ordersCount").textContent = orders;

    $("#spentValue").textContent =
      spent === "—" ? "—" : spent + " сум";

    $("#profileBalance").textContent =
      balance + " сум";

    $("#profileOrders").textContent = orders;

    $("#profileSpent").textContent =
      spent === "—" ? "—" : spent + " сум";
  }

  async function loadMe() {
    try {
      state.profile = await api("/me");

      renderProfile();

      return true;

    } catch (error) {
      if (error.subscription) {
        showAccess(
          "Чтобы пользоваться Gold Star, подпишитесь на @GoldStarUz_News, затем нажмите «Повторить».",
          true
        );
      } else {
        showAccess(
          error.message ||
          "Не удалось загрузить профиль.",
          true
        );
      }

      return false;
    }
  }

  function categoryId(category) {
    return String(
      category?.id ??
      category?.category_id ??
      category?.slug ??
      category?.name ??
      ""
    );
  }

  function categoryName(category) {
    return String(
      category?.title ??
      category?.name ??
      category?.label ??
      "Категория"
    );
  }

  async function loadCategories() {
    try {
      const data = await api("/categories");

      state.categories = Array.isArray(data)
        ? data
        : data?.items || data?.categories || [];

    } catch (error) {
      state.categories = [];

      toast("Ошибка категорий: " + error.message);
    }

    renderCategories();
  }

  function renderCategories() {
    const list = $("#categoryList");

    const items = [
      {
        id: "all",
        name: "Все"
      },
      ...state.categories.map(category => ({
        id: categoryId(category),
        name: categoryName(category)
      }))
    ];

    list.innerHTML = items.map(category => `
      <button
        class="category-chip ${
          String(state.category) === String(category.id)
            ? "active"
            : ""
        }"
        data-category="${escapeHTML(category.id)}"
        type="button"
      >
        ${escapeHTML(category.name)}
      </button>
    `).join("");
  }

  function productId(product) {
    return product?.id ??
      product?.product_id ??
      product?.uuid;
  }

  function productTitle(product) {
    return product?.title ??
      product?.name ??
      product?.product_name ??
      "Товар";
  }

  function productDescription(product) {
    return product?.description ??
      product?.short_description ??
      product?.subtitle ??
      "Цифровой товар Gold Star";
  }

  function productQuantity(product) {
    return product?.quantity ??
      product?.amount ??
      product?.stars ??
      product?.count ??
      product?.value ??
      "";
  }

  function productPrice(product) {
    return product?.price_uzs ??
      product?.price ??
      product?.price_sum ??
      product?.cost ??
      product?.amount_uzs ??
      null;
  }

  async function loadProducts() {
    $("#catalogCount").textContent = "Загрузка товаров…";

    try {
      const query = state.category === "all"
        ? ""
        : "?category=" + encodeURIComponent(state.category);

      const data = await api("/products" + query);

      state.products = Array.isArray(data)
        ? data
        : data?.items || data?.products || [];

      renderProducts();

    } catch (error) {
      $("#catalogCount").textContent =
        "Не удалось загрузить каталог";

      $("#productGrid").innerHTML = "";

      $("#catalogEmpty").classList.remove("hidden");

      $("#catalogEmpty").querySelector("b").textContent =
        "Ошибка загрузки";

      $("#catalogEmpty").querySelector("small").textContent =
        error.message;
    }
  }

  function renderProducts() {
    const grid = $("#productGrid");

    const filtered = state.category === "all"
      ? state.products
      : state.products.filter(product =>
          String(
            product.category_id ??
            product.category ??
            product.category_slug ??
            ""
          ) === String(state.category)
        );

    $("#catalogCount").textContent =
      `${filtered.length} товаров`;

    $("#catalogEmpty").classList.toggle(
      "hidden",
      filtered.length !== 0
    );

    grid.innerHTML = filtered.map((product, index) => {
      const quantity = productQuantity(product);
      const price = productPrice(product);

      const unit = product.unit ??
        product.type_label ??
        (
          String(productTitle(product))
            .toLowerCase()
            .includes("star")
            ? "Stars"
            : ""
        );

      return `
        <button
          class="product-card"
          data-product-index="${index}"
          type="button"
        >
          <span class="product-symbol">
            ${/premium/i.test(productTitle(product)) ? "✦" : "★"}
          </span>

          <span class="product-name">
            ${escapeHTML(productTitle(product))}
          </span>

          <span class="product-desc">
            ${escapeHTML(productDescription(product))}
          </span>

          <span class="product-meta">
            <span>
              ${
                quantity !== ""
                  ? `
                    <b class="product-qty">
                      ${escapeHTML(quantity)}
                    </b>
                    ${
                      unit
                        ? `<small class="product-unit">${escapeHTML(unit)}</small>`
                        : ""
                    }
                  `
                  : ""
              }
            </span>

            <span class="price-pill">
              ${
                price !== null
                  ? money(price) + " сум"
                  : "Цена уточняется"
              }
            </span>
          </span>
        </button>
      `;
    }).join("");

    $$(".product-card", grid).forEach(button => {
      button.addEventListener("click", () => {
        const product =
          filtered[Number(button.dataset.productIndex)];

        openProduct(product);
      });
    });
  }

  function openModal(title, content, eyebrow = "GOLD STAR") {
    $("#modalTitle").textContent = title;
    $("#modalEyebrow").textContent = eyebrow;
    $("#modalContent").innerHTML = content;

    $("#modalBackdrop").classList.remove("hidden");

    document.body.style.overflow = "hidden";
  }

  function closeModal() {
    $("#modalBackdrop").classList.add("hidden");
    document.body.style.overflow = "";
  }

  function openProduct(product) {
    const price = productPrice(product);
    const id = productId(product);

    openModal(
      "Оформление заказа",
      `
        <div class="product-detail">
          <span class="product-symbol">★</span>
          <div>
            <b>${escapeHTML(productTitle(product))}</b>
            <p>${escapeHTML(productDescription(product))}</p>
          </div>
        </div>

        <label class="field-label" for="orderQuantity">
          Количество
        </label>

        <input
          class="field"
          id="orderQuantity"
          type="number"
          min="1"
          max="100"
          value="1"
          inputmode="numeric"
        >

        <label class="field-label" for="recipientInput">
          Получатель (Telegram ID или username)
        </label>

        <input
          class="field"
          id="recipientInput"
          type="text"
          placeholder="@username или Telegram ID"
          autocomplete="off"
        >

        <p class="modal-note">
          ${
            price !== null
              ? `Цена за единицу: ${money(price)} сум. Итоговую сумму рассчитает сервер.`
              : "Стоимость и доступность проверяются сервером."
          }
        </p>

        <button class="primary-button" id="submitOrder">
          Подтвердить заказ
        </button>
      `
    );

    $("#submitOrder").addEventListener("click", async () => {
      const quantity = Number($("#orderQuantity").value);

      const recipient =
        $("#recipientInput").value.trim();

      if (
        !Number.isInteger(quantity) ||
        quantity < 1 ||
        quantity > 100
      ) {
        toast("Укажите количество от 1 до 100.");
        return;
      }

      if (!recipient) {
        toast("Укажите получателя.");
        return;
      }

      if (id === undefined || id === null) {
        toast("У товара отсутствует идентификатор.");
        return;
      }

      const button = $("#submitOrder");

      button.disabled = true;
      button.textContent = "Отправка…";

      try {
        const result = await api("/orders", {
          method: "POST",

          body: JSON.stringify({
            product_id: id,
            quantity,
            recipient,
            idempotency_key: makeIdempotencyKey()
          })
        });

        closeModal();

        toast(
          result?.message ||
          "Заказ отправлен."
        );

        await loadMe();

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = "Подтвердить заказ";
      }
    });
  }

  function openTopup() {
    const min =
      state.profile?.topup_min_uzs ??
      state.profile?.topup_min ??
      1000;

    const max =
      state.profile?.topup_max_uzs ??
      state.profile?.topup_max ??
      "";

    openModal(
      "Пополнение баланса",
      `
        <label class="field-label" for="topupAmount">
          Сумма пополнения, сум
        </label>

        <input
          class="field"
          id="topupAmount"
          type="number"
          min="${Number(min) || 1000}"
          ${max ? `max="${Number(max)}"` : ""}
          placeholder="Например, 50 000"
          inputmode="numeric"
        >

        <p class="modal-note">
          Минимальная сумма: ${money(min)} сум.
          ${
            max
              ? `Максимальная: ${money(max)} сум.`
              : ""
          }
        </p>

        <button class="primary-button" id="submitTopup">
          Создать заявку
        </button>

        <p class="modal-note">
          Это заявка на ручное пополнение,
          а не автоматическая оплата картой.
        </p>
      `
    );

    $("#submitTopup").addEventListener("click", async () => {
      const amount = Number($("#topupAmount").value);

      if (
        !Number.isInteger(amount) ||
        amount < Number(min) ||
        (max && amount > Number(max))
      ) {
        toast("Проверьте сумму пополнения.");
        return;
      }

      const button = $("#submitTopup");

      button.disabled = true;
      button.textContent = "Создание заявки…";

      try {
        const result = await api("/topups", {
          method: "POST",

          body: JSON.stringify({
            amount_uzs: amount,
            idempotency_key: makeIdempotencyKey()
          })
        });

        const topup = result?.topup || result;

        const requisites =
          result?.requisites ??
          result?.payment_details ??
          "";

        const requisitesText =
          typeof requisites === "string"
            ? requisites
            : JSON.stringify(requisites, null, 2);

        openModal(
          "Заявка создана",
          `
            <div class="notice-card">
              <span class="notice-icon">✓</span>
              <div>
                <b>Заявка на пополнение создана</b>
                <p>
                  Сумма: ${money(amount)} сум.
                  ID заявки:
                  ${escapeHTML(topup?.id ?? topup?.topup_id ?? "—")}.
                </p>
              </div>
            </div>

            ${
              requisitesText
                ? `
                  <label class="field-label">
                    Реквизиты для оплаты
                  </label>

                  <div class="field" style="white-space:pre-wrap;overflow-wrap:anywhere">
                    ${escapeHTML(requisitesText)}
                  </div>
                `
                : `
                  <p class="modal-note">
                    Реквизиты не переданы сервером.
                    Обратитесь в поддержку.
                  </p>
                `
            }

            <button class="primary-button" id="topupDone">
              Понятно
            </button>
          `
        );

        $("#topupDone").addEventListener("click", closeModal);

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = "Создать заявку";
      }
    });
  }

  async function openHistory() {
    openModal(
      "История операций",
      `<p class="modal-note">Загрузка истории…</p>`
    );

    try {
      const data = await api("/history");

      const normalized = [];

      [
        "orders",
        "topups",
        "transactions",
        "wallet_transactions"
      ].forEach(key => {
        if (Array.isArray(data?.[key])) {
          data[key].forEach(item => {
            normalized.push({
              ...item,
              _kind: key
            });
          });
        }
      });

      const items = normalized.length
        ? normalized
        : Array.isArray(data)
          ? data
          : data?.items || data?.history || [];

      if (!items.length) {
        $("#modalContent").innerHTML = `
          <div class="empty-state">
            <span>▤</span>
            <b>История пока пуста</b>
            <small>Здесь появятся ваши операции.</small>
          </div>
        `;

        return;
      }

      $("#modalContent").innerHTML = `
        <div class="history-list">
          ${items.slice(0, 50).map(item => {
            const label =
              item.title ||
              item.product_name ||
              item.type ||
              item.status ||
              "Операция";

            const amount =
              item.amount_uzs ??
              item.amount ??
              item.total_price ??
              item.price ??
              "";

            const date =
              item.created_at ||
              item.created ||
              item.date ||
              "";

            return `
              <div class="history-item">
                <div>
                  <b>${escapeHTML(label)}</b>
                  <small>
                    ${escapeHTML(date)}
                    ${item.id ? " · #" + escapeHTML(item.id) : ""}
                  </small>
                </div>

                <strong>
                  ${amount !== "" ? money(amount) + " сум" : "—"}
                </strong>
              </div>
            `;
          }).join("")}
        </div>
      `;

    } catch (error) {
      $("#modalContent").innerHTML = `
        <div class="notice-card">
          <span class="notice-icon">!</span>
          <div>
            <b>Не удалось загрузить историю</b>
            <p>${escapeHTML(error.message)}</p>
          </div>
        </div>
      `;
    }
  }

  function support() {
    const url =
      window.GOLD_STAR_SUPPORT_URL ||
      document.querySelector(
        'meta[name="gold-star-support"]'
      )?.content ||
      "";

    if (url) {
      if (tg?.openTelegramLink && url.startsWith("https://t.me/")) {
        tg.openTelegramLink(url);
      } else if (tg?.openLink && url.startsWith("https://")) {
        tg.openLink(url);
      } else {
        window.open(url, "_blank", "noopener");
      }

      return;
    }

    openModal(
      "Поддержка",
      `
        <div class="notice-card">
          <span class="notice-icon">◉</span>
          <div>
            <b>Связь с поддержкой</b>
            <p>
              Ссылка поддержки пока не настроена.
              Её необходимо добавить в конфигурацию интерфейса.
            </p>
          </div>
        </div>

        <button class="secondary-button" id="supportClose">
          Закрыть
        </button>
      `
    );

    $("#supportClose").addEventListener("click", closeModal);
  }

  function bindEvents() {
    $$(".nav-item").forEach(button => {
      button.addEventListener("click", () => {
        showTab(button.dataset.tab);
      });
    });

    $$("[data-tab]").forEach(button => {
      if (!button.classList.contains("nav-item")) {
        button.addEventListener("click", () => {
          showTab(button.dataset.tab);
        });
      }
    });

    $$("[data-action='topup']").forEach(button => {
      button.addEventListener("click", openTopup);
    });

    $$("[data-action='history']").forEach(button => {
      button.addEventListener("click", openHistory);
    });

    $("#supportButton").addEventListener("click", support);
    $("#profileSupport").addEventListener("click", support);

    $("#closeModal").addEventListener("click", closeModal);

    $("#modalBackdrop").addEventListener("click", event => {
      if (event.target === $("#modalBackdrop")) {
        closeModal();
      }
    });

    $("#refreshProducts").addEventListener("click", loadProducts);

    $("#categoryList").addEventListener("click", event => {
      const button = event.target.closest("[data-category]");

      if (!button) return;

      state.category = button.dataset.category;

      renderCategories();
      loadProducts();
    });

    $("#retryButton").addEventListener("click", boot);

    $("#languageButton").addEventListener("click", () => {
      toast("Переключение языков пока не подключено.");
    });
  }

  async function boot() {
    showAccess("Проверяем доступ к Gold Star…");

    const authorized = await loadMe();

    if (!authorized) return;

    await loadCategories();

    showTab("home");
  }

  bindEvents();
  boot();

})();