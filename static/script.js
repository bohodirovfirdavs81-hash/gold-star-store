(() => {
  "use strict";

  const tg = window.Telegram?.WebApp;
  const API = "/api";
  const SUPPORT_URL = "https://t.me/GoldStar_help";

  if (tg) {
    tg.ready();
    tg.expand();

    try {
      tg.setHeaderColor("#0b0713");
      tg.setBackgroundColor("#0b0713");
    } catch (_) {}
  }

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  const state = {
    profile: null,
    products: [],
    category: "stars",
    productsRequest: 0,
    language: "ru"
  };

  const LANGUAGES = {
    ru: { name: "Русский", flag: "🇷🇺", short: "RU" },
    uz: { name: "O‘zbekcha", flag: "🇺🇿", short: "UZ" },
    en: { name: "English", flag: "🇬🇧", short: "EN" }
  };

  const TRANSLATIONS = {
    uz: {
      "Добро пожаловать в Gold Star": "Gold Star'ga xush kelibsiz",
      "Пользователь": "Foydalanuvchi",
      "МОЙ БАЛАНС": "MENING BALANSIM",
      "Доступно для покупок": "Xaridlar uchun mavjud",
      "Пополнить баланс": "Balansni to‘ldirish",
      "Быстрая доставка": "Tez yetkazib berish",
      "Надёжно": "Ishonchli",
      "Низкие цены": "Arzon narxlar",
      "Топ-3 покупателя недели": "Haftaning TOP-3 xaridori",
      "Бонус 10 000 сум": "10 000 so‘m bonus",
      "Ваш рейтинг: —": "Sizning reytingingiz: —",
      "Выбери свой продукт": "Mahsulotingizni tanlang",
      "Premium подписка": "Premium obuna",
      "Бонусы и приглашения": "Bonuslar va taklifnomalar",
      "Приглашай друзей": "Do‘stlaringizni taklif qiling",
      "Делись своим приглашением": "Taklif havolangizni ulashing",
      "и получай бонусы за друзей.": "va do‘stlaringiz uchun bonus oling.",
      "Мои бонусы": "Bonuslarim",
      "Каталог": "Katalog",
      "Выбери категорию и подходящий товар.": "Kategoriya va mos mahsulotni tanlang.",
      "ВЫБИРАЙ И ПОКУПАЙ": "TANLANG VA SOTIB OLING",
      "Для чего нужны Stars?": "Stars nima uchun kerak?",
      "Что такое Telegram Gifts?": "Telegram Gifts nima?",
      "Что даёт Telegram Premium?": "Telegram Premium nima beradi?",
      "Загрузка товаров...": "Mahsulotlar yuklanmoqda...",
      "В этой категории пока нет товаров.": "Bu kategoriyada hozircha mahsulot yo‘q.",
      "Цена уточняется": "Narx aniqlashtirilmoqda",
      "Рейтинг покупателей": "Xaridorlar reytingi",
      "Топ-3 покупателя недели получают бонусы.": "Haftaning TOP-3 xaridori bonus oladi.",
      "Рейтинг пока недоступен.": "Reyting hozircha mavjud emas.",
      "Бонусы": "Bonuslar",
      "Получай дополнительные бонусы,": "Qo‘shimcha bonuslarga ega bo‘ling,",
      "приглашая друзей в Gold Star.": "do‘stlaringizni Gold Star'ga taklif qilib.",
      "REFERRAL PROGRAM": "TAKLIF DASTURI",
      "Отправь другу свою ссылку.": "Do‘stingizga havolangizni yuboring.",
      "Выполняя условия программы,": "Dastur shartlarini bajarganingizda,",
      "ты получишь бонусы на свой счёт.": "hisobingizga bonuslar olasiz.",
      "Пригласить друга": "Do‘stni taklif qilish",
      "Как получить бонусы?": "Bonuslarni qanday olish mumkin?",
      "Мой профиль": "Mening profilim",
      "Баланс": "Balans",
      "Заказы": "Buyurtmalar",
      "История операций": "Amaliyotlar tarixi",
      "Поддержка": "Yordam",
      "Назад": "Orqaga",
      "Магазин": "Do‘kon",
      "Рейтинг": "Reyting",
      "Профиль": "Profil",
      "Закрыть": "Yopish",
      "Язык интерфейса": "Interfeys tili",
      "Выберите язык приложения:": "Ilova tilini tanlang:",
      "Оформление заказа": "Buyurtmani rasmiylashtirish",
      "Количество": "Miqdor",
      "Получатель (@username или Telegram ID)": "Qabul qiluvchi (@username yoki Telegram ID)",
      "Подтвердить заказ": "Buyurtmani tasdiqlash",
      "Отправка...": "Yuborilmoqda...",
      "Создание...": "Yaratilmoqda...",
      "Пополнение баланса": "Balansni to‘ldirish",
      "Сумма пополнения, сум": "To‘ldirish summasi, so‘m",
      "Создать заявку": "Ariza yaratish",
      "Заявка создана": "Ariza yaratildi",
      "Понятно": "Tushunarli",
      "История пока пуста.": "Tarix hozircha bo‘sh.",
      "Требуется подписка": "Obuna talab qilinadi",
      "Открыть канал": "Kanalni ochish",
      "Для использования Gold Star подпишитесь на канал": "Gold Star'dan foydalanish uchun kanalga obuna bo‘ling",
      "Товар": "Mahsulot",
      "Операция": "Amaliyot",
      "Цена будет проверена сервером.": "Narx server tomonidan tekshiriladi.",
      "Заказ будет оформлен с основного баланса.": "Buyurtma asosiy balansdan rasmiylashtiriladi.",
      "Укажите количество от 1 до 50.": "1 dan 50 gacha miqdorni kiriting.",
      "Укажите получателя.": "Qabul qiluvchini kiriting.",
      "У товара отсутствует ID.": "Mahsulot ID raqamiga ega emas.",
      "Заявка на заказ принята.": "Buyurtma so‘rovi qabul qilindi.",
      "Проверьте сумму пополнения.": "To‘ldirish summasini tekshiring.",
      "Это заявка на ручное пополнение.": "Bu qo‘lda to‘ldirish uchun so‘rov.",
      "Баланс зачисляется после проверки оплаты.": "To‘lov tekshirilgandan so‘ng balans to‘ldiriladi.",
      "Реквизиты не получены от сервера.": "To‘lov rekvizitlari serverdan olinmadi.",
      "Обратитесь в поддержку.": "Yordam xizmatiga murojaat qiling.",
      "Ссылка поддержки ещё не настроена.": "Yordam havolasi sozlanmagan.",
      "Не удалось получить Telegram ID.": "Telegram ID olinmadi.",
      "Ссылка приглашения пока не настроена.": "Taklif havolasi hali sozlanmagan.",
      "Ссылка приглашения скопирована.": "Taklif havolasi nusxalandi.",
      "Не удалось скопировать ссылку.": "Havolani nusxalab bo‘lmadi.",
      "Не удалось открыть отправку приглашения.": "Taklif yuborishni ochib bo‘lmadi.",
      "Присоединяйся к Gold Star!": "Gold Star'ga qo‘shiling!",
      "Для чего нужны Stars?": "Stars nima uchun kerak?",
      "Больше возможностей в Telegram": "Telegram'da ko‘proq imkoniyatlar",
      "Покупки в Telegram": "Telegram'dagi xaridlar",
      "Оплачивайте цифровые товары и услуги внутри Telegram.": "Telegram ichida raqamli mahsulot va xizmatlar uchun to‘lang.",
      "Поддержка авторов": "Mualliflarni qo‘llab-quvvatlash",
      "Отправляйте Stars авторам каналов и создателям контента.": "Kanal mualliflari va kontent yaratuvchilarga Stars yuboring.",
      "Платный контент": "Pullik kontent",
      "Получайте доступ к публикациям и материалам за Stars.": "Stars orqali postlar va materiallardan foydalaning.",
      "Подарки, которые можно отправлять в Telegram": "Telegram orqali yuborish mumkin bo‘lgan sovg‘alar",
      "Порадовать близких": "Yaqinlaringizni xursand qiling",
      "Отправляйте друзьям и знакомым подарки в Telegram.": "Do‘stlaringizga Telegram orqali sovg‘alar yuboring.",
      "Украшение профиля": "Profil bezagi",
      "Некоторые подарки можно показывать в своём профиле.": "Ayrim sovg‘alarni profilingizda ko‘rsatishingiz mumkin.",
      "Коллекционные подарки": "Kolleksion sovg‘alar",
      "Отдельные подарки имеют коллекционные свойства.": "Ayrim sovg‘alar kolleksion xususiyatlarga ega.",
      "Дополнительные возможности Telegram": "Telegram'ning qo‘shimcha imkoniyatlari",
      "Файлы до 4 ГБ": "4 GB gacha fayllar",
      "Отправляйте файлы размером до 4 ГБ.": "4 GB gacha bo‘lgan fayllarni yuboring.",
      "Быстрее загрузки": "Tezroq yuklab olish",
      "Получайте повышенные скорости скачивания.": "Yuqori yuklab olish tezligidan foydalaning.",
      "Эксклюзивные функции": "Maxsus funksiyalar",
      "Используйте дополнительные реакции, стикеры и возможности профиля.": "Qo‘shimcha reaksiyalar, stikerlar va profil imkoniyatlaridan foydalaning.",
      "Выбрать Stars": "Stars tanlash",
      "Выбрать Gifts": "Gifts tanlash",
      "Выбрать Premium": "Premium tanlash",
      "Сум": "so‘m",
      "сум": "so‘m",
      "Ваш рейтинг: —": "Sizning reytingingiz: —"
    },

    en: {
      "Добро пожаловать в Gold Star": "Welcome to Gold Star",
      "Пользователь": "User",
      "МОЙ БАЛАНС": "MY BALANCE",
      "Доступно для покупок": "Available for purchases",
      "Пополнить баланс": "Top up balance",
      "Быстрая доставка": "Fast delivery",
      "Надёжно": "Reliable",
      "Низкие цены": "Low prices",
      "Топ-3 покупателя недели": "Top 3 customers of the week",
      "Бонус 10 000 сум": "10,000 UZS bonus",
      "Ваш рейтинг: —": "Your ranking: —",
      "Выбери свой продукт": "Choose your product",
      "Premium подписка": "Premium subscription",
      "Бонусы и приглашения": "Bonuses and referrals",
      "Приглашай друзей": "Invite friends",
      "Делись своим приглашением": "Share your invitation",
      "и получай бонусы за друзей.": "and earn bonuses for referrals.",
      "Мои бонусы": "My bonuses",
      "Каталог": "Catalog",
      "Выбери категорию и подходящий товар.": "Choose a category and a product.",
      "ВЫБИРАЙ И ПОКУПАЙ": "CHOOSE AND BUY",
      "Для чего нужны Stars?": "What are Stars used for?",
      "Что такое Telegram Gifts?": "What are Telegram Gifts?",
      "Что даёт Telegram Premium?": "What does Telegram Premium offer?",
      "Загрузка товаров...": "Loading products...",
      "В этой категории пока нет товаров.": "There are no products in this category yet.",
      "Цена уточняется": "Price to be confirmed",
      "Рейтинг покупателей": "Customer ranking",
      "Топ-3 покупателя недели получают бонусы.": "The top 3 customers of the week receive bonuses.",
      "Рейтинг пока недоступен.": "Ranking is currently unavailable.",
      "Бонусы": "Bonuses",
      "Получай дополнительные бонусы,": "Earn extra bonuses",
      "приглашая друзей в Gold Star.": "by inviting friends to Gold Star.",
      "REFERRAL PROGRAM": "REFERRAL PROGRAM",
      "Отправь другу свою ссылку.": "Send your referral link to a friend.",
      "Выполняя условия программы,": "When the program requirements are met,",
      "ты получишь бонусы на свой счёт.": "you will receive bonuses in your account.",
      "Пригласить друга": "Invite a friend",
      "Как получить бонусы?": "How to earn bonuses?",
      "Мой профиль": "My profile",
      "Баланс": "Balance",
      "Заказы": "Orders",
      "История операций": "Transaction history",
      "Поддержка": "Support",
      "Назад": "Back",
      "Магазин": "Store",
      "Рейтинг": "Ranking",
      "Профиль": "Profile",
      "Закрыть": "Close",
      "Язык интерфейса": "Interface language",
      "Выберите язык приложения:": "Choose your app language:",
      "Оформление заказа": "Place an order",
      "Количество": "Quantity",
      "Получатель (@username или Telegram ID)": "Recipient (@username or Telegram ID)",
      "Подтвердить заказ": "Confirm order",
      "Отправка...": "Sending...",
      "Создание...": "Creating...",
      "Пополнение баланса": "Balance top-up",
      "Сумма пополнения, сум": "Top-up amount, UZS",
      "Создать заявку": "Create request",
      "Заявка создана": "Request created",
      "Понятно": "Got it",
      "История пока пуста.": "Your history is empty.",
      "Требуется подписка": "Subscription required",
      "Открыть канал": "Open channel",
      "Для использования Gold Star подпишитесь на канал": "Subscribe to the channel to use Gold Star",
      "Товар": "Product",
      "Операция": "Transaction",
      "Цена будет проверена сервером.": "The price will be verified by the server.",
      "Заказ будет оформлен с основного баланса.": "The order will be paid from your main balance.",
      "Укажите количество от 1 до 50.": "Enter a quantity from 1 to 50.",
      "Укажите получателя.": "Enter the recipient.",
      "У товара отсутствует ID.": "The product ID is missing.",
      "Заявка на заказ принята.": "Your order request has been accepted.",
      "Проверьте сумму пополнения.": "Check the top-up amount.",
      "Это заявка на ручное пополнение.": "This is a manual top-up request.",
      "Баланс зачисляется после проверки оплаты.": "Funds are added after payment verification.",
      "Реквизиты не получены от сервера.": "Payment details were not received from the server.",
      "Обратитесь в поддержку.": "Please contact support.",
      "Ссылка поддержки ещё не настроена.": "The support link is not configured.",
      "Не удалось получить Telegram ID.": "Could not retrieve Telegram ID.",
      "Ссылка приглашения пока не настроена.": "The referral link is not configured yet.",
      "Ссылка приглашения скопирована.": "Referral link copied.",
      "Не удалось скопировать ссылку.": "Could not copy the link.",
      "Не удалось открыть отправку приглашения.": "Could not open referral sharing.",
      "Присоединяйся к Gold Star!": "Join Gold Star!",
      "Больше возможностей в Telegram": "More possibilities in Telegram",
      "Покупки в Telegram": "Purchases in Telegram",
      "Оплачивайте цифровые товары и услуги внутри Telegram.": "Pay for digital goods and services inside Telegram.",
      "Поддержка авторов": "Support creators",
      "Отправляйте Stars авторам каналов и создателям контента.": "Send Stars to channel owners and content creators.",
      "Платный контент": "Paid content",
      "Получайте доступ к публикациям и материалам за Stars.": "Access posts and content using Stars.",
      "Подарки, которые можно отправлять в Telegram": "Gifts you can send on Telegram",
      "Порадовать близких": "Make someone's day",
      "Отправляйте друзьям и знакомым подарки в Telegram.": "Send Telegram gifts to friends and people you know.",
      "Украшение профиля": "Profile decoration",
      "Некоторые подарки можно показывать в своём профиле.": "Some gifts can be displayed on your profile.",
      "Коллекционные подарки": "Collectible gifts",
      "Отдельные подарки имеют коллекционные свойства.": "Some gifts have collectible features.",
      "Дополнительные возможности Telegram": "Additional Telegram features",
      "Файлы до 4 ГБ": "Files up to 4 GB",
      "Отправляйте файлы размером до 4 ГБ.": "Send files up to 4 GB in size.",
      "Быстрее загрузки": "Faster downloads",
      "Получайте повышенные скорости скачивания.": "Enjoy faster download speeds.",
      "Эксклюзивные функции": "Exclusive features",
      "Используйте дополнительные реакции, стикеры и возможности профиля.": "Use additional reactions, stickers and profile features.",
      "Выбрать Stars": "Choose Stars",
      "Выбрать Gifts": "Choose Gifts",
      "Выбрать Premium": "Choose Premium",
      "сум": "UZS",
      "Сум": "UZS"
    }
  };

  function t(text) {
    const value = String(text ?? "");
    return TRANSLATIONS[state.language]?.[value] || value;
  }

  const originalTextNodes = new WeakMap();

  function translateStaticDOM() {
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT
    );

    let node;

    while ((node = walker.nextNode())) {
      const parent = node.parentElement;

      if (!parent ||
          ["SCRIPT", "STYLE"].includes(parent.tagName) ||
          parent.closest("#modalContent") ||
          parent.closest("#products") ||
          parent.closest("#historyList")) {
        continue;
      }

      if (!originalTextNodes.has(node)) {
        originalTextNodes.set(node, node.nodeValue);
      }

      const original = originalTextNodes.get(node);
      const trimmed = original.trim();

      if (!trimmed) continue;

      const translated = t(trimmed);

      const leading = original.match(/^\s*/)?.[0] || "";
      const trailing = original.match(/\s*$/)?.[0] || "";

      node.nodeValue = leading + translated + trailing;
    }

    document.documentElement.lang = state.language;

    const languageButton = $("#languageButton");

    if (languageButton) {
      const language = LANGUAGES[state.language];
      languageButton.textContent =
        language.flag + " " + language.short;
    }

    const supportButton = $("#supportButton");

    if (supportButton) {
      supportButton.setAttribute("aria-label", t("Поддержка"));
    }
  }

  function setLanguage(language) {
    if (!LANGUAGES[language]) return;

    state.language = language;

    try {
      localStorage.setItem("gold_star_language", language);
    } catch (_) {}

    translateStaticDOM();

    const title = $("#catalogTitle");

    if (title) {
      title.textContent = t(CATEGORY_TITLES[state.category]);
    }

    const detailsButton = $("#detailsButton");

    if (detailsButton) {
      detailsButton.textContent =
        t(CATEGORY_INFO[state.category].title);
    }

    renderProducts();
    renderProfile();

    if ($("#historySection") &&
        !$("#historySection").classList.contains("hidden")) {
      loadHistory();
    }

    closeModal();
  }

  function openLanguageModal() {
    const options = Object.entries(LANGUAGES).map(([code, language]) => `
      <button
        class="profile-action language-option"
        type="button"
        data-language="${code}"
        style="width:100%;margin:8px 0;${state.language === code ? "border:1px solid #e7bd58;" : ""}"
      >
        <span>${language.flag} ${language.name}</span>
        <span>${state.language === code ? "✓" : "›"}</span>
      </button>
    `).join("");

    openModal(
      t("Язык интерфейса"),
      `
        <p>${t("Выберите язык приложения:")}</p>
        ${options}
      `
    );

    $$("[data-language]", $("#modalContent")).forEach(button => {
      button.addEventListener("click", () => {
        setLanguage(button.dataset.language);
      });
    });
  }

  function money(value) {
    const number = Number(value);

    return Number.isFinite(number)
      ? new Intl.NumberFormat(
          state.language === "uz" ? "uz-UZ" :
          state.language === "en" ? "en-US" : "ru-RU",
          { maximumFractionDigits: 0 }
        ).format(number)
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

    element.textContent = t(message || "");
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
    const value =
      profile?.wallet?.balance_uzs ??
      profile?.wallet?.balance ??
      profile?.balance_uzs ??
      profile?.balance ??
      profile?.wallet_balance ??
      profile?.user?.balance_uzs ??
      profile?.user?.balance ??
      0;
    const number = Number(value);
    return Number.isFinite(number) ? number : 0;
  }

  function renderProfile() {
    if (!state.profile) return;

    const user = getUser(state.profile);

    const name = [
      user.first_name,
      user.last_name
    ].filter(Boolean).join(" ") ||
      user.name ||
      t("Пользователь");

    const firstName = name.split(" ")[0];
    const balance = money(getBalance(state.profile));

    const orders = state.profile.orders_count ??
      state.profile.order_count ??
      state.profile.stats?.total_orders ??
      state.profile.stats?.orders_count ??
      0;

    const bonuses = state.profile.wallet?.bonus_uzs ??
      state.profile.wallet?.bonus_balance ??
      state.profile.bonus_uzs ??
      state.profile.bonus_balance ??
      state.profile.bonuses ??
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
      $("#profileBalance").textContent =
        balance + " " + t("сум");
    }

    if ($("#ordersCount")) {
      $("#ordersCount").textContent = String(orders);
    }

    if ($("#profileBonuses")) {
      $("#profileBonuses").textContent =
        money(bonuses) + " " + t("сум");
    }

    const subtitle = $(".brand-subtitle");

    if (subtitle) {
      subtitle.textContent =
        t("Добро пожаловать в Gold Star") + ", " + firstName;
    }
  }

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

  function openCategoryInfo() {
    const info = CATEGORY_INFO[state.category] || CATEGORY_INFO.stars;

    const benefits = info.benefits.map(([icon, title, description]) => `
      <div class="benefit-row">
        <div class="benefit-icon">${icon}</div>
        <div class="benefit-copy">
          <div class="benefit-title">${escapeHTML(t(title))}</div>
          <div class="benefit-description">${escapeHTML(t(description))}</div>
        </div>
      </div>
    `).join("");

    openModal(
      t(info.title),
      `
        <div class="benefit-sheet">
          <div class="benefit-hero">
            <div class="benefit-hero-orbit"></div>
            <div class="benefit-hero-symbol">${info.hero}</div>
            <div class="benefit-hero-label">${info.heroLabel}</div>
          </div>

          <p class="benefit-subtitle">${escapeHTML(t(info.subtitle))}</p>

          <div class="benefit-list">
            ${benefits}
          </div>

          <button class="primary-button benefit-cta" id="benefitChoose">
            ${escapeHTML(t(info.button))}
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
      t("Товар");
  }

  function productPrice(product) {
    return product?.price_uzs ??
      product?.price ??
      product?.price_sum ??
      null;
  }

  function productQuantity(product) {
    const supplied = product?.quantity ??
      product?.amount ??
      product?.stars ??
      product?.count ??
      product?.value;

    if (supplied !== undefined && supplied !== null && supplied !== "") {
      return supplied;
    }

    // Каталог хранит количество в title (например, "50 Stars").
    if (state.category === "stars") {
      const match = String(productTitle(product)).match(/\b(\d{1,5})\b/);
      if (match) return match[1];
    }

    return "";
  }

  function renderProducts() {
    const container = $("#products");

    if (!container) return;

    if (!state.products.length) {
      container.innerHTML =
        `<div class="empty-state">${escapeHTML(t("В этой категории пока нет товаров."))}</div>`;
      return;
    }

    container.classList.toggle("products-category-gifts", state.category === "gifts");
    container.classList.toggle("products-category-premium", state.category === "premium");
    container.classList.toggle("products-category-stars", state.category === "stars");

    const starIconCounts = { 50: 1, 75: 2, 100: 2, 150: 3, 200: 3, 250: 3, 300: 4, 350: 4, 500: 5 };

    container.innerHTML = state.products.map((product, index) => {
      const title = productTitle(product);
      const quantity = productQuantity(product);
      const price = productPrice(product);
      const premium = /premium/i.test(title) || state.category === "premium";
      const premiumPeriod = [
        title, quantity, product.duration, product.period,
        product.type_label, product.unit, product.description
      ].filter(Boolean).join(" ");
      const premiumTwelveMonths = premium &&
        /(?:12\s*(?:мес(?:яц(?:ев|а)?)?|months?|mos?|oy)|12[-\s]?месячн|1\s*год|one\s*year)/i.test(premiumPeriod);
      const numericQuantity = Number(String(quantity || title).replace(/[^0-9]/g, ""));
      const stars = state.category === "stars";
      const gift = state.category === "gifts";

      const unit = product.unit || product.type_label ||
        (premium ? "Telegram Premium" : gift ? "Telegram Gift" : "Telegram Stars");
      const starCount = stars ? (starIconCounts[numericQuantity] || 1) : 0;
      const starMarks = starCount
        ? `<span class="product-star-marks" aria-label="${starCount} ${starCount === 1 ? "звезда" : "звезды"}">${"🌟".repeat(starCount)}</span>`
        : "";
      const leadingIcon = stars ? "" : `<span class="product-star">${gift ? "🎁" : "👑"}</span>`;
      const popular = stars && numericQuantity === 250;
      const starsBestValue = stars && numericQuantity === 300;
      const bestValue = premiumTwelveMonths || starsBestValue;

      return `
        <button class="product-card${premium ? " product-card-premium" : ""}${gift ? " product-card-gift" : ""}" type="button" data-product-index="${index}">
          ${bestValue ? '<span class="premium-best-label">ВЫГОДНЕЕ ВСЕГО</span>' : ""}
          ${popular ? '<span class="product-popular-label">ПОПУЛЯРНОЕ</span>' : ""}
          <div class="product-amount ${stars ? "product-amount-stars" : ""}">
            ${leadingIcon}
            <span class="product-quantity">${escapeHTML(quantity !== "" ? quantity : title)}</span>
            ${starMarks}
          </div>
          <div class="product-label">${escapeHTML(unit)}</div>
          <span class="product-price">
            ${price == null ? escapeHTML(t("Цена уточняется")) : money(price) + " " + escapeHTML(t("сум"))}
          </span>
        </button>
      `;
    }).join("");

    $$(".product-card", container).forEach(button => {
      button.addEventListener("click", () => {
        const product = state.products[Number(button.dataset.productIndex)];
        if (product) openProduct(product);
      });
    });
  }

  async function loadProducts() {
    const container = $("#products");
    const requestId = ++state.productsRequest;

    if (container) {
      container.innerHTML =
        `<div class="loading">${escapeHTML(t("Загрузка товаров..."))}</div>`;
    }

    try {
      const query =
        "?category=" + encodeURIComponent(state.category);

      const data = await api("/products" + query);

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
      title.textContent = t(CATEGORY_TITLES[category]);
    }

    const detailsButton = $("#detailsButton");
    const info = CATEGORY_INFO[category];

    if (detailsButton && info) {
      detailsButton.textContent = t(info.title);
    }

    loadProducts();
  }

  function openCategory(category) {
    if (!CATEGORY_TITLES[category]) return;

    showPage("catalogSection");
    selectCategory(category);
    scrollToCatalog();
  }

  function showSubscriptionNotice() {
    openModal(
      t("Требуется подписка"),
      `
        <p>
          ${escapeHTML(t("Для использования Gold Star подпишитесь на канал"))}
          <b>@GoldStarUz_News</b>,
          ${escapeHTML(t("затем откройте приложение снова."))}
        </p>

        <button class="primary-button" id="openChannelButton">
          ${escapeHTML(t("Открыть канал"))}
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

  function getTelegramRecipient() {
    const tgUser = tg?.initDataUnsafe?.user || {};
    const profileUser = getUser(state.profile || {});
    const username = tgUser.username || profileUser.username || profileUser.telegram_username || "";
    if (username) return "@" + String(username).replace(/^@/, "");
    const id = tgUser.id || profileUser.telegram_id || profileUser.id;
    return id ? String(id) : "";
  }

  function getProductVisual(product) {
    const title = productTitle(product).toLowerCase();
    if (state.category === "stars") return "🌟";
    if (state.category === "premium") return "💎";
    const giftVisuals = [
      [/heart|сердц/, "❤️"], [/teddy|мишка|медвед/, "🧸"],
      [/rose|роза/, "🌹"], [/cake|торт/, "🎂"],
      [/bouquet|букет/, "💐"], [/rocket|ракета/, "🚀"],
      [/champagne|шампан/, "🍾"], [/trophy|кубок/, "🏆"],
      [/ring|кольцо/, "💍"], [/diamond|алмаз|бриллиант/, "💎"],
      [/gift|подарок/, "🎁"]
    ];
    return giftVisuals.find(([pattern]) => pattern.test(title))?.[1] || "🎁";
  }

  function openProduct(product) {
    const id = productId(product);
    const title = productTitle(product);
    const price = Number(productPrice(product));
    const unitPrice = Number.isFinite(price) ? price : null;
    const isStars = state.category === "stars";
    const visual = getProductVisual(product);
    const initialBalance = getBalance(state.profile || {});

    const qtyControl = isStars ? `
      <label for="orderQty">Количество наборов</label>
      <input id="orderQty" type="number" min="1" max="50" value="1" inputmode="numeric">
    ` : `<input id="orderQty" type="hidden" value="1">`;

    openModal(
      t("Оформление заказа"),
      `
        <div class="purchase-sheet" data-product-category="${escapeHTML(state.category)}">
          <div class="purchase-visual" aria-hidden="true">${visual}</div>
          <div class="purchase-product-name">${escapeHTML(title)}</div>
          <div class="purchase-description">${escapeHTML(
            state.category === "stars" ? "Для чего нужны Stars?" :
            state.category === "gifts" ? "Что такое Telegram Gifts?" :
            "Что даёт Telegram Premium?"
          )}</div>

          <label for="orderRecipient">Кому отправить?</label>
          <input id="orderRecipient" type="text" placeholder="@username" autocomplete="off" maxlength="64">
          <button class="self-recipient-button" id="sendToSelf" type="button">Себе</button>

          ${qtyControl}

          <div class="purchase-summary-row">
            <span>Цена</span>
            <strong id="purchaseTotal">${unitPrice == null ? "Цена уточняется" : money(unitPrice) + " сум"}</strong>
          </div>
          <div class="purchase-summary-row purchase-balance-row">
            <span>Ваш баланс</span>
            <strong id="purchaseBalance">${money(initialBalance)} сум</strong>
          </div>
          <div class="purchase-shortage hidden" id="purchaseShortage"></div>
          <button class="primary-button purchase-buy-button" id="confirmOrder" type="button">Купить</button>
          <button class="purchase-topup-button hidden" id="purchaseTopup" type="button">Пополнить баланс</button>
          <p class="purchase-note">Оплата будет выполнена с основного баланса после проверки заказа сервером.</p>
        </div>
      `
    );

    const qtyInput = $("#orderQty");
    const recipientInput = $("#orderRecipient");
    const buyButton = $("#confirmOrder");
    const shortageEl = $("#purchaseShortage");
    const totalEl = $("#purchaseTotal");
    const balanceEl = $("#purchaseBalance");
    const topupButton = $("#purchaseTopup");

    function updatePurchaseSummary() {
      const quantity = Math.max(1, Math.min(50, Number(qtyInput?.value) || 1));
      if (qtyInput && qtyInput.type !== "hidden") qtyInput.value = String(quantity);
      const total = unitPrice == null ? null : unitPrice * quantity;
      const balance = getBalance(state.profile || {});
      const enough = total != null && balance >= total;
      if (totalEl) totalEl.textContent = total == null ? "Цена уточняется" : money(total) + " сум";
      if (balanceEl) {
        balanceEl.textContent = money(balance) + " сум";
        balanceEl.classList.toggle("is-enough", enough);
        balanceEl.classList.toggle("is-not-enough", !enough);
      }
      if (shortageEl) {
        shortageEl.classList.toggle("hidden", total == null || enough);
        shortageEl.textContent = total == null || enough ? "" : "Не хватает: " + money(total - balance) + " сум";
      }
      if (buyButton) buyButton.disabled = total == null || !enough;
      if (topupButton) {
        topupButton.classList.toggle("hidden", total == null || enough);
        if (total != null && !enough) topupButton.textContent = "Пополнить на " + money(total - balance) + " сум";
      }
    }

    qtyInput?.addEventListener("input", updatePurchaseSummary);
    $("#sendToSelf")?.addEventListener("click", () => {
      const recipient = getTelegramRecipient();
      if (!recipient) {
        toast("Не удалось определить ваш Telegram username. Введите его вручную.");
        recipientInput?.focus();
        return;
      }
      if (recipientInput) recipientInput.value = recipient;
    });
    topupButton?.addEventListener("click", () => {
      closeModal();
      openTopup();
    });
    updatePurchaseSummary();

    buyButton?.addEventListener("click", async event => {
      const button = event.currentTarget;
      const quantity = Number(qtyInput?.value || 1);
      const recipient = recipientInput?.value.trim() || "";

      if (!recipient) {
        toast("Укажите получателя или нажмите «Себе».");
        recipientInput?.focus();
        return;
      }
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 50) {
        toast("Укажите количество от 1 до 50.");
        return;
      }
      if (id == null) {
        toast("У товара отсутствует ID.");
        return;
      }

      button.disabled = true;
      button.textContent = "Обработка заказа...";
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
        await loadProfile();
        const remaining = getBalance(state.profile || {});
        const orderId = result?.order_id ?? result?.id ?? result?.order?.id ?? "—";
        const createdAt = result?.created_at || result?.created || new Date().toLocaleString("ru-RU");
        const finalRecipient = result?.recipient || recipient;
        closeModal();
        openModal("Заказ принят", `
          <div class="purchase-success">
            <div class="purchase-success-visual">${visual}</div>
            <h4>${escapeHTML(title)}</h4>
            <p>Получатель: <b>${escapeHTML(finalRecipient)}</b></p>
            <p>Стоимость: <b>${unitPrice == null ? "—" : money(unitPrice * quantity) + " сум"}</b></p>
            <p>Дата: <b>${escapeHTML(createdAt)}</b></p>
            <p>Номер заказа: <b>${escapeHTML(orderId)}</b></p>
            <p>Остаток баланса: <b>${money(remaining)} сум</b></p>
            <div class="purchase-status">${escapeHTML(result?.message || "Заказ принят и передан на обработку.")}</div>
            <button class="primary-button" id="purchaseDone" type="button">Готово</button>
          </div>
        `);
        $("#purchaseDone")?.addEventListener("click", closeModal);
      } catch (error) {
        toast(error.message);
        button.disabled = false;
        button.textContent = "Купить";
        if (error.subscription) showSubscriptionNotice();
        await loadProfile().catch(() => {});
        updatePurchaseSummary();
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
      t("Пополнение баланса"),
      `
        <label for="topupAmount">
          ${escapeHTML(t("Сумма пополнения, сум"))}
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
          ${escapeHTML(t("Минимум"))} ${money(min)} ${escapeHTML(t("сум"))} ·
          ${escapeHTML(t("Максимум"))} ${money(max)} ${escapeHTML(t("сум"))}.
        </p>

        <button class="primary-button" id="createTopup">
          ${escapeHTML(t("Создать заявку"))}
        </button>

        <p class="section-description">
          ${escapeHTML(t("Это заявка на ручное пополнение."))}
          ${escapeHTML(t("Баланс зачисляется после проверки оплаты."))}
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
      button.textContent = t("Создание...");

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
          t("Заявка создана"),
          `
            <p>
              ${escapeHTML(t("Заявка"))} №${escapeHTML(topup.id ?? topup.topup_id ?? "—")}
              ${escapeHTML(t("создана на сумму"))}
              <b>${money(amount)} ${escapeHTML(t("сум"))}</b>.
            </p>

            ${
              requisitesText
                ? `
                  <p style="white-space:pre-wrap;overflow-wrap:anywhere">
                    ${escapeHTML(requisitesText)}
                  </p>
                `
                : `
                  <p>${escapeHTML(t("Реквизиты не получены от сервера."))}
                  ${escapeHTML(t("Обратитесь в поддержку."))}</p>
                `
            }

            <button class="primary-button" id="topupClose">
              ${escapeHTML(t("Понятно"))}
            </button>
          `
        );

        $("#topupClose")?.addEventListener("click", closeModal);

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = t("Создать заявку");
      }
    });
  }

  async function loadHistory() {
    const list = $("#historyList");

    if (!list) return;

    list.innerHTML =
      `<div class="loading">${escapeHTML(t("Загрузка истории..."))}</div>`;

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
          `<div class="empty-state">${escapeHTML(t("История пока пуста."))}</div>`;
        return;
      }

      list.innerHTML = items.slice(0, 50).map(item => {
        const title =
          item.title ||
          item.product_name ||
          item.type ||
          item.status ||
          t("Операция");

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
              ${amount == null ? "—" : money(amount) + " " + escapeHTML(t("сум"))}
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
    if (tg?.openTelegramLink) {
      tg.openTelegramLink(SUPPORT_URL);
    } else {
      window.open(SUPPORT_URL, "_blank", "noopener");
    }
  }

  async function inviteFriend() {
    const username = window.GOLD_STAR_BOT_USERNAME || "";

    if (!username) {
      openModal(
        t("Приглашение друга"),
        `
          <p>${escapeHTML(t("Ссылка приглашения пока не настроена."))}</p>

          <button class="primary-button" id="inviteClose">
            ${escapeHTML(t("Закрыть"))}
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
        encodeURIComponent(t("Присоединяйся к Gold Star!"));

      if (tg?.openTelegramLink) {
        tg.openTelegramLink(shareUrl);
      } else if (navigator.share) {
        await navigator.share({
          title: "Gold Star",
          text: t("Присоединяйся к Gold Star!"),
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
    $$(".nav-item").forEach(button => {
      button.addEventListener("click", () => {
        const page = button.dataset.page || "shopSection";

        showPage(page);

        if (page === "catalogSection") {
          scrollToCatalog();
        }
      });
    });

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

    $("#languageButton")?.addEventListener("click", openLanguageModal);
  }

  function detectLanguage() {
    try {
      const saved = localStorage.getItem("gold_star_language");

      if (LANGUAGES[saved]) {
        return saved;
      }
    } catch (_) {}

    const telegramLanguage =
      tg?.initDataUnsafe?.user?.language_code?.toLowerCase() || "";

    if (telegramLanguage.startsWith("uz")) return "uz";
    if (telegramLanguage.startsWith("en")) return "en";

    return "ru";
  }

  async function boot() {
    state.language = detectLanguage();

    bindEvents();
    translateStaticDOM();

    syncCategoryButtons("stars");

    const title = $("#catalogTitle");

    if (title) {
      title.textContent = t(CATEGORY_TITLES.stars);
    }

    const detailsButton = $("#detailsButton");

    if (detailsButton) {
      detailsButton.textContent = t(CATEGORY_INFO.stars.title);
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
})();ile.orders_count ??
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
      $("#profileBalance").textContent =
        balance + " " + t("сум");
    }

    if ($("#ordersCount")) {
      $("#ordersCount").textContent = String(orders);
    }

    if ($("#profileBonuses")) {
      $("#profileBonuses").textContent =
        money(bonuses) + " " + t("сум");
    }

    const subtitle = $(".brand-subtitle");

    if (subtitle) {
      subtitle.textContent =
        t("Добро пожаловать в Gold Star") + ", " + firstName;
    }
  }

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

  function openCategoryInfo() {
    const info = CATEGORY_INFO[state.category] || CATEGORY_INFO.stars;

    const benefits = info.benefits.map(([icon, title, description]) => `
      <div class="benefit-row">
        <div class="benefit-icon">${icon}</div>
        <div class="benefit-copy">
          <div class="benefit-title">${escapeHTML(t(title))}</div>
          <div class="benefit-description">${escapeHTML(t(description))}</div>
        </div>
      </div>
    `).join("");

    openModal(
      t(info.title),
      `
        <div class="benefit-sheet">
          <div class="benefit-hero">
            <div class="benefit-hero-orbit"></div>
            <div class="benefit-hero-symbol">${info.hero}</div>
            <div class="benefit-hero-label">${info.heroLabel}</div>
          </div>

          <p class="benefit-subtitle">${escapeHTML(t(info.subtitle))}</p>

          <div class="benefit-list">
            ${benefits}
          </div>

          <button class="primary-button benefit-cta" id="benefitChoose">
            ${escapeHTML(t(info.button))}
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
      t("Товар");
  }

  function productPrice(product) {
    return product?.price_uzs ??
      product?.price ??
      product?.price_sum ??
      null;
  }

  function productQuantity(product) {
    const supplied = product?.quantity ??
      product?.amount ??
      product?.stars ??
      product?.count ??
      product?.value;

    if (supplied !== undefined && supplied !== null && supplied !== "") {
      return supplied;
    }

    // Каталог хранит количество в title (например, "50 Stars").
    if (state.category === "stars") {
      const match = String(productTitle(product)).match(/\b(\d{1,5})\b/);
      if (match) return match[1];
    }

    return "";
  }

  function renderProducts() {
    const container = $("#products");

    if (!container) return;

    if (!state.products.length) {
      container.innerHTML =
        `<div class="empty-state">${escapeHTML(t("В этой категории пока нет товаров."))}</div>`;
      return;
    }

    container.classList.toggle("products-category-gifts", state.category === "gifts");
    container.classList.toggle("products-category-premium", state.category === "premium");
    container.classList.toggle("products-category-stars", state.category === "stars");

    const starIconCounts = { 50: 1, 75: 2, 100: 2, 150: 3, 200: 3, 250: 3, 350: 4, 500: 5 };

    container.innerHTML = state.products.map((product, index) => {
      const title = productTitle(product);
      const quantity = productQuantity(product);
      const price = productPrice(product);
      const premium = /premium/i.test(title) || state.category === "premium";
      const premiumPeriod = [
        title, quantity, product.duration, product.period,
        product.type_label, product.unit, product.description
      ].filter(Boolean).join(" ");
      const premiumTwelveMonths = premium &&
        /(?:12\s*(?:мес(?:яц(?:ев|а)?)?|months?|mos?|oy)|12[-\s]?месячн|1\s*год|one\s*year)/i.test(premiumPeriod);
      const numericQuantity = Number(String(quantity || title).replace(/[^0-9]/g, ""));
      const stars = state.category === "stars";
      const gift = state.category === "gifts";

      const unit = product.unit || product.type_label ||
        (premium ? "Telegram Premium" : gift ? "Telegram Gift" : "Telegram Stars");
      const starCount = stars ? (starIconCounts[numericQuantity] || 1) : 0;
      const starMarks = starCount
        ? `<span class="product-star-marks" aria-label="${starCount} ${starCount === 1 ? "звезда" : "звезды"}">${"⭐".repeat(starCount)}</span>`
        : "";
      const leadingIcon = stars ? "" : `<span class="product-star">${gift ? "🎁" : "👑"}</span>`;
      const popular = stars && numericQuantity === 250;

      return `
        <button class="product-card${premium ? " product-card-premium" : ""}${gift ? " product-card-gift" : ""}" type="button" data-product-index="${index}">
          ${premiumTwelveMonths ? '<span class="premium-best-label">ВЫГОДНЕЕ ВСЕГО</span>' : ""}
          ${popular ? '<span class="product-popular-label">ПОПУЛЯРНОЕ</span>' : ""}
          <div class="product-amount ${stars ? "product-amount-stars" : ""}">
            ${leadingIcon}
            <span class="product-quantity">${escapeHTML(quantity !== "" ? quantity : title)}</span>
            ${starMarks}
          </div>
          <div class="product-label">${escapeHTML(unit)}</div>
          <span class="product-price">
            ${price == null ? escapeHTML(t("Цена уточняется")) : money(price) + " " + escapeHTML(t("сум"))}
          </span>
        </button>
      `;
    }).join("");

    $$(".product-card", container).forEach(button => {
      button.addEventListener("click", () => {
        const product = state.products[Number(button.dataset.productIndex)];
        if (product) openProduct(product);
      });
    });
  }

  async function loadProducts() {
    const container = $("#products");
    const requestId = ++state.productsRequest;

    if (container) {
      container.innerHTML =
        `<div class="loading">${escapeHTML(t("Загрузка товаров..."))}</div>`;
    }

    try {
      const query =
        "?category=" + encodeURIComponent(state.category);

      const data = await api("/products" + query);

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
      title.textContent = t(CATEGORY_TITLES[category]);
    }

    const detailsButton = $("#detailsButton");
    const info = CATEGORY_INFO[category];

    if (detailsButton && info) {
      detailsButton.textContent = t(info.title);
    }

    loadProducts();
  }

  function openCategory(category) {
    if (!CATEGORY_TITLES[category]) return;

    showPage("catalogSection");
    selectCategory(category);
    scrollToCatalog();
  }

  function showSubscriptionNotice() {
    openModal(
      t("Требуется подписка"),
      `
        <p>
          ${escapeHTML(t("Для использования Gold Star подпишитесь на канал"))}
          <b>@GoldStarUz_News</b>,
          ${escapeHTML(t("затем откройте приложение снова."))}
        </p>

        <button class="primary-button" id="openChannelButton">
          ${escapeHTML(t("Открыть канал"))}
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
      t("Оформление заказа"),
      `
        <p><b>${escapeHTML(title)}</b></p>

        <p class="section-description">
          ${
            price == null
              ? escapeHTML(t("Цена будет проверена сервером."))
              : escapeHTML(t("Цена за единицу:")) + " " + money(price) + " " + escapeHTML(t("сум")) + "."
          }
        </p>

        <label for="orderQty">${escapeHTML(t("Количество"))}</label>

        <input
          id="orderQty"
          type="number"
          min="1"
          max="50"
          value="1"
          inputmode="numeric"
        >

        <label for="orderRecipient">
          ${escapeHTML(t("Получатель (@username или Telegram ID)"))}
        </label>

        <input
          id="orderRecipient"
          type="text"
          placeholder="@username"
          autocomplete="off"
        >

        <button class="primary-button" id="confirmOrder">
          ${escapeHTML(t("Подтвердить заказ"))}
        </button>

        <p class="section-description">
          ${escapeHTML(t("Заказ будет оформлен с основного баланса."))}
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
      button.textContent = t("Отправка...");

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

        toast(result.message || t("Заявка на заказ принята."));

        await loadProfile();

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = t("Подтвердить заказ");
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
      t("Пополнение баланса"),
      `
        <label for="topupAmount">
          ${escapeHTML(t("Сумма пополнения, сум"))}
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
          ${escapeHTML(t("Минимум"))} ${money(min)} ${escapeHTML(t("сум"))} ·
          ${escapeHTML(t("Максимум"))} ${money(max)} ${escapeHTML(t("сум"))}.
        </p>

        <button class="primary-button" id="createTopup">
          ${escapeHTML(t("Создать заявку"))}
        </button>

        <p class="section-description">
          ${escapeHTML(t("Это заявка на ручное пополнение."))}
          ${escapeHTML(t("Баланс зачисляется после проверки оплаты."))}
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
      button.textContent = t("Создание...");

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
          t("Заявка создана"),
          `
            <p>
              ${escapeHTML(t("Заявка"))} №${escapeHTML(topup.id ?? topup.topup_id ?? "—")}
              ${escapeHTML(t("создана на сумму"))}
              <b>${money(amount)} ${escapeHTML(t("сум"))}</b>.
            </p>

            ${
              requisitesText
                ? `
                  <p style="white-space:pre-wrap;overflow-wrap:anywhere">
                    ${escapeHTML(requisitesText)}
                  </p>
                `
                : `
                  <p>${escapeHTML(t("Реквизиты не получены от сервера."))}
                  ${escapeHTML(t("Обратитесь в поддержку."))}</p>
                `
            }

            <button class="primary-button" id="topupClose">
              ${escapeHTML(t("Понятно"))}
            </button>
          `
        );

        $("#topupClose")?.addEventListener("click", closeModal);

      } catch (error) {
        toast(error.message);

        button.disabled = false;
        button.textContent = t("Создать заявку");
      }
    });
  }

  async function loadHistory() {
    const list = $("#historyList");

    if (!list) return;

    list.innerHTML =
      `<div class="loading">${escapeHTML(t("Загрузка истории..."))}</div>`;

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
          `<div class="empty-state">${escapeHTML(t("История пока пуста."))}</div>`;
        return;
      }

      list.innerHTML = items.slice(0, 50).map(item => {
        const title =
          item.title ||
          item.product_name ||
          item.type ||
          item.status ||
          t("Операция");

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
              ${amount == null ? "—" : money(amount) + " " + escapeHTML(t("сум"))}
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
    if (tg?.openTelegramLink) {
      tg.openTelegramLink(SUPPORT_URL);
    } else {
      window.open(SUPPORT_URL, "_blank", "noopener");
    }
  }

  async function inviteFriend() {
    const username = window.GOLD_STAR_BOT_USERNAME || "";

    if (!username) {
      openModal(
        t("Приглашение друга"),
        `
          <p>${escapeHTML(t("Ссылка приглашения пока не настроена."))}</p>

          <button class="primary-button" id="inviteClose">
            ${escapeHTML(t("Закрыть"))}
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
        encodeURIComponent(t("Присоединяйся к Gold Star!"));

      if (tg?.openTelegramLink) {
        tg.openTelegramLink(shareUrl);
      } else if (navigator.share) {
        await navigator.share({
          title: "Gold Star",
          text: t("Присоединяйся к Gold Star!"),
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
    $$(".nav-item").forEach(button => {
      button.addEventListener("click", () => {
        const page = button.dataset.page || "shopSection";

        showPage(page);

        if (page === "catalogSection") {
          scrollToCatalog();
        }
      });
    });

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

    $("#languageButton")?.addEventListener("click", openLanguageModal);
  }

  function detectLanguage() {
    try {
      const saved = localStorage.getItem("gold_star_language");

      if (LANGUAGES[saved]) {
        return saved;
      }
    } catch (_) {}

    const telegramLanguage =
      tg?.initDataUnsafe?.user?.language_code?.toLowerCase() || "";

    if (telegramLanguage.startsWith("uz")) return "uz";
    if (telegramLanguage.startsWith("en")) return "en";

    return "ru";
  }

  async function boot() {
    state.language = detectLanguage();

    bindEvents();
    translateStaticDOM();

    syncCategoryButtons("stars");

    const title = $("#catalogTitle");

    if (title) {
      title.textContent = t(CATEGORY_TITLES.stars);
    }

    const detailsButton = $("#detailsButton");

    if (detailsButton) {
      detailsButton.textContent = t(CATEGORY_INFO.stars.title);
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
