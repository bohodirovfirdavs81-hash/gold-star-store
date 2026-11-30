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

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const API = "/api";

  const state = {
    profile: null,
    products: [],
    category: "stars",
    productsRequest: 0
  };

  const CATEGORY_TITLES = {
    stars: "Telegram Stars",
    gifts: "Telegram Gifts",
    premium: "Telegram Premium"
  };

  const CATEGORY_INFO = {
    stars: {
      title: "Для чего нужны Stars?",
      subtitle: "Больше возможностей в Telegram",
      hero: "🌟",
      heroLabel: "TELEGRAM STARS",
      button: "Выбрать Stars",
      benefits: [
        ["🛍️", "Покупки в Telegram", "Оплачивайте цифровые товары и услуги внутри Telegram."],
        ["❤️", "Поддержка авторов", "Отправляйте Stars авторам каналов и создателям контента."],
        ["🔓", "Платный контент", "Получайте доступ к публикациям и материалам за Stars."]
      ]
    },

    gifts: {
      title: "Что такое Telegram Gifts?",
      subtitle: "Подарки, которые можно отправлять в Telegram",
      hero: "🎁",
      heroLabel: "TELEGRAM GIFTS",
      button: "Выбрать Gifts",
      benefits: [
        ["💝", "Порадовать близких", "Отправляйте друзьям и знакомым подарки в Telegram."],
        ["✨", "Украшение профиля", "Некоторые подарки можно показывать в своём профиле."],
        ["🏆", "Коллекционные подарки", "Отдельные подарки имеют коллекционные свойства."]
      ]
    },

    premium: {
      title: "Что даёт Telegram Premium?",
      subtitle: "Дополнительные возможности Telegram",
      hero: "💎",
      heroLabel: "TELEGRAM PREMIUM",
      button: "Выбрать Premium",
      benefits: [
        ["📁", "Файлы до 4 ГБ", "Отправляйте файлы размером до 4 ГБ."],
        ["⚡", "Быстрее загрузки", "Получайте повышенные скорости скачивания."],
        ["💎", "Эксклюзивные функции", "Используйте дополнительные реакции, стикеры и возможности профиля."]
      ]
    }
  };

  const CATEGORY_DESCRIPTIONS = {
    stars: "С помощью Stars можно оплачивать цифровые товары и услуги в Telegram.",
    gifts: "Telegram Gifts — подарки, которые можно отправлять друзьям и знакомым.",
    premium: "Telegram Premium открывает дополнительные функции и возможности Telegram."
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

  function toast(message) {
    const element = $("#toast");
    if (!element) return;

    element.textContent = String(message || "");
    element.classList.add("show");

    clearTimeout(toast.timer);

    toast.timer = setTimeout(() => {
      element.classList.remove("show");
    }, 2800);
  }

  function makeIdempotencyKey() {
    return "gss-" +
      Date.now().toString(36) +
      "-" +
      Math.random().toString(36).slice(2, 11);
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

    let payload = {};

    try {
      payload = await response.json();
    } catch (_) {}

    if (response.status === 403) {
      const error = new Error(
        payload.error ||
        "Подпишитесь на обязательный канал @GoldStarUz_News."
      );

      error.subscription = true;
      throw error;
    }

    if (!response.ok || payload.ok === false) {
      throw new Error(
        payload.error ||
        payload.message ||
        `Ошибка сервера (${response.status})`
      );
    }

    return payload.data ?? payload;
  }

  function getUser(profile) {
    return profile?.user ||
      profile?.profile?.user ||
      profile?.profile ||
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

    const orders = state.profile.orders_count ??
      state.profile.order_count ??
      state.profile.stats?.orders_count ??
      0;

    const bonuses = state.profile.bonus_balance ??
      state.profile.bonuses ??
      state.profile.wallet?.bonus_balance ??
      0;

    if ($("#balanceValue")) {
      $("#balanceValue").textContent = balance;
    }

    if ($("#profileName")) {
      $("#profileName").textContent = name;
    }

    if ($("#profileId")) {
      $("#profileId").textContent =
        "Telegram ID: " + (user.telegram_id || user.id || "—");
    }

    if ($("#profileAvatar")) {
      $("#profileAvatar").textContent =
        (name[0] || "G").toUpperCase();
    }

    if ($("#profileBalance")) {
      $("#profileBalance").textContent = balance + " сум";
    }

    if ($("#ordersCount")) {
      $("#ordersCount").textContent = String(orders);
    }

    if ($("#profileBonuses")) {
      $("#profileBonuses").textContent =
        money(bonuses) + " сум";
    }

    // Не заменяем название бренда приветствием пользователя.
  }

  // Переключение между экранами приложения.
  function showPage(pageId) {
    const pages = [
      "shopSection",
      "catalogSection",
      "ratingSection",
      "bonusesSection",
      "profileSection",
      "historySection"
    ];

    if (!pages.includes(pageId)) {
      pageId = "shopSection";
    }

    pages.forEach(id => {
      const element = $("#" + id);

      if (element) {
        element.classList.toggle("hidden", id !== pageId);
      }
    });

    $$(".nav-item").forEach(button => {
      const target = button.dataset.page;

      const active = pageId === "historySection"
        ? target === "profileSection"
        : target === pageId;

      button.classList.toggle("active", active);
    });

    if (pageId === "historySection") {
      loadHistory();
    }
  }

  function openModal(title, html) {
    const modal = $("#modal");
    const content = $("#modalContent");

    if (!modal || !content) return;

    content.innerHTML =
      `<h3>${escapeHTML(title)}</h3>${html}`;

    modal.classList.remove("hidden");
    document.body.style.overflow = "hidden";
  }

  function closeModal() {
    $("#modal")?.classList.add("hidden");
    document.body.style.overflow = "";
  }

  function scrollToCatalog() {
    requestAnimationFrame(() => {
      const target = $("#catalogTitle") ||
        $("#products") ||
        $("#catalogSection");

      target?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    });
  }

  function openCategoryInfo() {
    const info = CATEGORY_INFO[state.category] || CATEGORY_INFO.stars;

    const benefits = info.benefits.map(([icon, title, description]) => `
      <div class="benefit-row">
        <div class="benefit-icon">${icon}</div>
        <div class="benefit-copy">
          <div class="benefit-title">${title}</div>
          <div class="benefit-description">${description}</div>
        </div>
      </div>
    `).join("");

    openModal(
      info.title,
      `
        <div class="benefit-sheet">
          <div class="benefit-hero">
            <div class="benefit-hero-orbit"></div>
            <div class="benefit-hero-symbol">${info.hero}</div>
            <div class="benefit-hero-label">${info.heroLabel}</div>
          </div>

          <p class="benefit-subtitle">${info.subtitle}</p>

          <div class="benefit-list">
            ${benefits}
          </div>

          <button class="primary-button benefit-cta" id="benefitChoose">
            ${info.button}
          </button>
        </div>
      `
    );

    $("#benefitChoose")?.addEventListener("click", () => {
      closeModal();
      openCategory(state.category);
    });
  }

  async function loadProfile() {
    state.profile = await api("/me");
    renderProfile();
  }

  function productId(product) {
    return product?.id ??
      product?.product_id ??
      product?.uuid;
  }

  function productTitle(product) {
    return product?.title ??
      product?.name ??
      "Товар";
  }

  function productPrice(product) {
    return product?.price_uzs ??
      product?.price ??
      product?.price_sum ??
      null;
  }

  function productQuantity(product) {
    return product?.quantity ??
      product?.amount ??
      product?.stars ??
      product?.count ??
      product?.value ??
      "";
  }

  function renderProducts() {
    const container = $("#products");

    if (!container) return;

    if (!state.products.length) {
      container.innerHTML =
        '<div class="empty-state">В этой категории пока нет товаров.</div>';
      return;
    }

    container.innerHTML = state.products.map((product, index) => {
      const title = productTitle(product);
      const quantity = productQuantity(product);
      const price = productPrice(product);
      const premium = /premium/i.test(title);

      const unit = product.unit ||
        product.type_label ||
        (premium ? "Premium" : state.category === "gifts" ? "Gift" : "Stars");

      const productIcon = premium
        ? "💎"
        : state.category === "gifts"
          ? "🎁"
          : "🌟";

      return `
        <button
          class="product-card"
          type="button"
          data-product-index="${index}"
        >
          <div class="product-amount">
            <span class="product-star">
              ${productIcon}
            </span>

            <span class="product-quantity">
              ${escapeHTML(quantity !== "" ? quantity : title)}
            </span>
          </div>

          <div class="product-label">
            ${escapeHTML(unit)}
          </div>

          <span class="product-price">
            ${price == null ? "Цена уточняется" : money(price) + " сум"}
          </span>
        </button>
      `;
    }).join("");

    $$(".product-card", container).forEach(button => {
      button.addEventListener("click", () => {
        const product =
          state.products[Number(button.dataset.productIndex)];

        if (product) openProduct(product);
      });
    });
  }

  async function loadProducts() {
    const container = $("#products");
    const requestId = ++state.productsRequest;

    if (container) {
      container.innerHTML =
        '<div class="loading">Загрузка товаров...</div>';
    }

    try {
      const query =
        "?category=" + encodeURIComponent(state.category);

      const data = await api("/products" + query);

      // Не показываем результаты устаревшего запроса.
      if (requestId !== state.productsRequest) return;

      state.products = Array.isArray(data)
        ? data
        : data.items || data.products || [];

      renderProducts();

    } catch (error) {
      if (requestId !== state.productsRequest) return;

      if (container) {
        container.innerHTML =
          `<div class="empty-state">${escapeHTML(error.message)}</div>`;
      }

      if (error.subscription) {
        showSubscriptionNotice();
      }
    }
  }

  function syncCategoryButtons(category) {
    $$("[data-category]").forEach(button => {
      const active = button.dataset.category === category;

      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
  }

  function selectCategory(category) {
    if (!CATEGORY_TITLES[category]) return;

    state.category = category;

    syncCategoryButtons(category);

    const title = $("#catalogTitle");

    if (title) {
      title.textContent = CATEGORY_TITLES[category];
    }

    const description = $("#categoryDescription");

    if (description) {
      description.textContent = CATEGORY_DESCRIPTIONS[category];
    }

    loadProducts();
  }

  // Открыть отдельный экран каталога с выбранной категорией.
  function openCategory(category) {
    if (!CATEGORY_TITLES[category]) return;

    showPage("catalogSection");
    selectCategory(category);
    scrollToCatalog();
  }

  function showSubscriptionNotice() {
    openModal(
      "Требуется подписка",
      `
        <p>
          Для использования Gold Star подпишитесь на канал
          <b>@GoldStarUz_News</b>, затем откройте приложение снова.
        </p>

        <button class="primary-button" id="openChannelButton">
          Открыть канал
        </button>
      `
    );

    $("#openChannelButton")?.addEventListener("click", () => {
      const url = "https://t.me/GoldStarUz_News";

      if (tg?.openTelegramLink) {
        tg.openTelegramLink(url);
      } else {
        window.open(url, "_blank", "noopener");
      }
    });
  }

  function openProduct(product) {
    const id = productId(product);
    const title = productTitle(product);
    const price = productPrice(product);

    openModal(
      "Оформление заказа",
      `
        <p><b>${escapeHTML(title)}</b></p>

        <p class="section-description">
          ${
            price == null
              ? "Цена будет проверена сервером."
              : "Цена за единицу: " + money(price) + " сум."
          }
        </p>

        <label for="orderQty">Количество</label>

        <input
          id="orderQty"
          type="number"
          min="1"
          max="50"
          value="1"
          inputmode="numeric"
        >

        <label for="orderRecipient">
          Получатель (@username или Telegram ID)
        </label>

        <input
          id="orderRecipient"
          type="text"
          placeholder="@username"
          autocomplete="off"
        >

        <button class="primary-button" id="confirmOrder">
          Подтвердить заказ
        </button>

        <p class="section-description">
          Заказ будет оформлен с основного баланса.
        </p>
      `
    );

    $("#confirmOrder")?.addEventListener("click", async event => {
      const button = event.currentTarget;

      const quantity = Number($("#orderQty")?.value);
      const recipient = $("#orderRecipient")?.value.trim() || "";

      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 50) {
        toast("Укажите количество от 1 до 50.");
        return;
      }

      if (!recipient) {
        toast("Укажите получателя.");
        return;
      }

      if (id == null) {
        toast("У товара отсутствует ID.");
        return;
      }

      button.disabled = true;
      button.textContent = "Отправка...";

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
          result.message ||
          "Заявка на заказ принята."
        );

        await loadProfile();

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = "Подтвердить заказ";
      }
    });
  }

  function openTopup() {
    const min = Number(
      state.profile?.topup_min_uzs ??
      state.profile?.topup_min ??
      5000
    );

    const max = Number(
      state.profile?.topup_max_uzs ??
      state.profile?.topup_max ??
      10000000
    );

    openModal(
      "Пополнение баланса",
      `
        <label for="topupAmount">
          Сумма пополнения, сум
        </label>

        <input
          id="topupAmount"
          type="number"
          min="${min}"
          max="${max}"
          placeholder="Например, 50 000"
          inputmode="numeric"
        >

        <p class="section-description">
          Минимум ${money(min)} сум ·
          Максимум ${money(max)} сум.
        </p>

        <button class="primary-button" id="createTopup">
          Создать заявку
        </button>

        <p class="section-description">
          Это заявка на ручное пополнение.
          Баланс зачисляется после проверки оплаты.
        </p>
      `
    );

    $("#createTopup")?.addEventListener("click", async event => {
      const button = event.currentTarget;
      const amount = Number($("#topupAmount")?.value);

      if (
        !Number.isInteger(amount) ||
        amount < min ||
        amount > max
      ) {
        toast("Проверьте сумму пополнения.");
        return;
      }

      button.disabled = true;
      button.textContent = "Создание...";

      try {
        const result = await api("/topups", {
          method: "POST",

          body: JSON.stringify({
            amount_uzs: amount,
            idempotency_key: makeIdempotencyKey()
          })
        });

        const topup = result.topup || result;

        const requisites =
          result.requisites ??
          result.payment_details ??
          "";

        const requisitesText =
          typeof requisites === "string"
            ? requisites
            : JSON.stringify(requisites, null, 2);

        openModal(
          "Заявка создана",
          `
            <p>
              Заявка №${escapeHTML(topup.id ?? topup.topup_id ?? "—")}
              создана на сумму <b>${money(amount)} сум</b>.
            </p>

            ${
              requisitesText
                ? `
                  <p style="white-space:pre-wrap;overflow-wrap:anywhere">
                    ${escapeHTML(requisitesText)}
                  </p>
                `
                : `
                  <p>
                    Реквизиты не получены от сервера.
                    Обратитесь в поддержку.
                  </p>
                `
            }

            <button class="primary-button" id="topupClose">
              Понятно
            </button>
          `
        );

        $("#topupClose")?.addEventListener("click", closeModal);

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = "Создать заявку";
      }
    });
  }

  async function loadHistory() {
    const list = $("#historyList");

    if (!list) return;

    list.innerHTML =
      '<div class="loading">Загрузка истории...</div>';

    try {
      const data = await api("/history");
      const entries = [];

      [
        "orders",
        "topups",
        "transactions",
        "wallet_transactions"
      ].forEach(key => {
        if (Array.isArray(data?.[key])) {
          data[key].forEach(item => entries.push(item));
        }
      });

      const items = entries.length
        ? entries
        : Array.isArray(data)
          ? data
          : data.items || data.history || [];

      if (!items.length) {
        list.innerHTML =
          '<div class="empty-state">История пока пуста.</div>';
        return;
      }

      list.innerHTML = items.slice(0, 50).map(item => {
        const title =
          item.title ||
          item.product_name ||
          item.type ||
          item.status ||
          "Операция";

        const amount =
          item.amount_uzs ??
          item.amount ??
          item.total_price ??
          item.price;

        const date =
          item.created_at ||
          item.created ||
          item.date ||
          "";

        return `
          <div class="history-item">
            <strong>${escapeHTML(title)}</strong>

            <span>
              ${escapeHTML(date)} ·
              ${amount == null ? "—" : money(amount) + " сум"}
            </span>
          </div>
        `;
      }).join("");

    } catch (error) {
      list.innerHTML =
        `<div class="empty-state">${escapeHTML(error.message)}</div>`;
    }
  }

  function support() {
    const url = window.GOLD_STAR_SUPPORT_URL || "";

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
        <p>Ссылка поддержки ещё не настроена.</p>

        <p class="section-description">
          Добавьте адрес аккаунта поддержки
          в настройку GOLD_STAR_SUPPORT_URL.
        </p>

        <button class="primary-button" id="supportOkay">
          Закрыть
        </button>
      `
    );

    $("#supportOkay")?.addEventListener("click", closeModal);
  }

  async function inviteFriend() {
    const username = window.GOLD_STAR_BOT_USERNAME || "";

    if (!username) {
      openModal(
        "Приглашение друга",
        `
          <p>
            Ссылка приглашения пока не настроена.
            Укажите username бота в параметре
            GOLD_STAR_BOT_USERNAME.
          </p>

          <button class="primary-button" id="inviteClose">
            Закрыть
          </button>
        `
      );

      $("#inviteClose")?.addEventListener("click", closeModal);
      return;
    }

    const user = getUser(state.profile);
    const userId = user.telegram_id || user.id;

    if (!userId) {
      toast("Не удалось получить Telegram ID.");
      return;
    }

    const link =
      `https://t.me/${username.replace(/^@/, "")}?start=ref_${userId}`;

    try {
      const shareUrl =
        "https://t.me/share/url?url=" +
        encodeURIComponent(link) +
        "&text=" +
        encodeURIComponent("Присоединяйся к Gold Star!");

      if (tg?.openTelegramLink) {
        tg.openTelegramLink(shareUrl);
      } else if (navigator.share) {
        await navigator.share({
          title: "Gold Star",
          text: "Присоединяйся к Gold Star!",
          url: link
        });
      } else if (navigator.clipboard) {
        await navigator.clipboard.writeText(link);
        toast("Ссылка приглашения скопирована.");
      } else {
        toast("Не удалось скопировать ссылку.");
      }

    } catch (_) {
      toast("Не удалось открыть отправку приглашения.");
    }
  }

  function bindEvents() {
    // Нижнее меню.
    $$(".nav-item").forEach(button => {
      button.addEventListener("click", () => {
        const page = button.dataset.page || "shopSection";

        showPage(page);

        if (page === "catalogSection") {
          scrollToCatalog();
        }
      });
    });

    // Все кнопки категорий: карточки главной и вкладки каталога.
    $$("[data-category]").forEach(button => {
      button.addEventListener("click", () => {
        const category = button.dataset.category;

        if (button.classList.contains("category-card")) {
          openCategory(category);
        } else {
          selectCategory(category);
        }
      });
    });

    $("#topupButton")?.addEventListener("click", openTopup);

    $("#supportButton")?.addEventListener("click", support);

    $("#profileSupportButton")?.addEventListener("click", support);

    $("#inviteButton")?.addEventListener("click", inviteFriend);

    $("#homeInviteButton")?.addEventListener("click", inviteFriend);

    $("#homeBonusesButton")?.addEventListener("click", () => {
      showPage("bonusesSection");
    });

    $("#historyButton")?.addEventListener("click", () => {
      showPage("historySection");
    });

    $("#backProfile")?.addEventListener("click", () => {
      showPage("profileSection");
    });

    $("#modalClose")?.addEventListener("click", closeModal);

    $("#modal")?.addEventListener("click", event => {
      if (event.target === $("#modal")) {
        closeModal();
      }
    });

    $(".rating-preview")?.addEventListener("click", () => {
      showPage("ratingSection");
    });

    $("#detailsButton")?.addEventListener("click", openCategoryInfo);

    $("#languageButton")?.addEventListener("click", () => {
      openModal(
        "Язык интерфейса",
        `
          <p>
            Переключение RU / UZ / EN пока не подключено
            к серверным настройкам.
          </p>

          <button class="primary-button" id="languageOkay">
            Закрыть
          </button>
        `
      );

      $("#languageOkay")?.addEventListener("click", closeModal);
    });
  }

  async function boot() {
    bindEvents();

    // Начальная категория — Stars.
    syncCategoryButtons("stars");

    const title = $("#catalogTitle");

    if (title) {
      title.textContent = CATEGORY_TITLES.stars;
    }

    const description = $("#categoryDescription");

    if (description) {
      description.textContent = CATEGORY_DESCRIPTIONS.stars;
    }

    try {
      await loadProfile();
      await loadProducts();
      showPage("shopSection");

    } catch (error) {
      if (error.subscription) {
        showSubscriptionNotice();
      } else {
        const products = $("#products");

        if (products) {
          products.innerHTML =
            `<div class="empty-state">${escapeHTML(error.message)}</div>`;
        }

        toast("Не удалось подключиться к Gold Star API.");
      }
    }
  }

  boot();
})();