(() => {
  "use strict";

  const tg = window.Telegram?.WebApp;
  const API = "/api";
  const SUPPORT_URL = "https://t.me/GoldStar_Community";
  const SUPPORT_BOT_URL = "https://t.me/GoldStar_uz_bot";
  const readCache = new Map();
  const READ_CACHE_TTL = 60000;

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
    language: "ru",
    customStarsQty: null
  };

  const autoState = { session: 0, poll: 0, id: null, config: null, pending: null };
  let profileAvatarObjectUrl = "";
  let profileAvatarRequestId = 0;


  const LANGUAGES = {
    ru: { name: "Русский", flag: "🇷🇺", short: "RU" },
    uz: { name: "O‘zbekcha", flag: "🇺🇿", short: "UZ" },
    en: { name: "English", flag: "🇬🇧", short: "EN" }
  };

  const TRANSLATIONS = {
    uz: {
      "Не указано": "Ko‘rsatilmagan",
      "Кешбэк": "Keshbek",
      "с каждого пополнения": "har bir to‘ldirishdan",
      "До": "Keyingi",
      "ещё": "uchun yana",
      "Всего пополнений": "Jami to‘ldirishlar",
      "Максимальный уровень кешбэка": "Maksimal keshbek darajasi",
      "Старт": "Boshlanish",
      "Ваш уровень кешбэка": "Keshbek darajangiz",
      "До уровня 2%": "2% darajagacha",
      "До уровня 3%": "3% darajagacha",
      "До уровня 5%": "5% darajagacha",
      "Максимальный уровень достигнут": "Maksimal darajaga erishildi",
      "Следующий уровень кешбэка": "Keyingi keshbek darajasi",
      "Уровень открыт": "Daraja ochildi",
      "Подтверждённые пополнения": "Tasdiqlangan to‘ldirishlar",
      "Активен": "Faol",
      "Следующий": "Keyingi",
      "Пройден": "Bajarildi",
      "Отправить другу": "Do‘stga yuborish",
      "1% кешбэк": "1% keshbek",
      "2% кешбэк": "2% keshbek",
      "Текущий базовый уровень": "Joriy asosiy daraja",
      "После 100 000 сум успешных пополнений": "100 000 so‘m muvaffaqiyatli to‘ldirishdan so‘ng",
      "Ваша реферальная ссылка": "Sizning taklif havolangiz",
      "Имя пользователя": "Foydalanuvchi nomi",
      "Учитываются подтверждённые пополнения.": "Faqat tasdiqlangan to‘ldirishlar hisoblanadi.",
      "Загрузка ссылки…": "Havola yuklanmoqda…",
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
      "Приглашайте друзей в Gold Star и получайте бонусы:": "Do‘stlaringizni Gold Star’ga taklif qiling va bonuslarga ega bo‘ling:",
      "Условия начисления": "Bonuslarni olish shartlari",
      "+250 сум — когда друг запустит бота и подтвердит подписку на @GoldStarUz_News.": "+250 so‘m — do‘st botni ishga tushirib, @GoldStarUz_News kanaliga obunani tasdiqlaganda.",
      "+500 сум — после первого успешного пополнения кошелька приглашённым другом.": "+500 so‘m — taklif qilingan do‘st hamyonini birinchi marta muvaffaqiyatli to‘ldirgandan so‘ng.",
      "Каждый бонус начисляется один раз за каждого приглашённого друга.": "Har bir bonus taklif qilingan har bir do‘st uchun faqat bir marta beriladi.",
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
      "Загрузка рейтинга...": "Reyting yuklanmoqda...",
      "Пока нет успешных пополнений. Стань первым в рейтинге!": "Hali muvaffaqiyatli balans to‘ldirishlari yo‘q. Reytingda birinchi bo‘ling!",
      "Вы": "Siz",
      "завершённых заказов": "yakunlangan buyurtma",
      "Ваше место": "Sizning o‘rningiz",
      "Вы пока не попали в рейтинг. Пополните баланс, чтобы попасть в рейтинг.": "Siz hali reytingga kirmadingiz. Reytingga kirish uchun balansingizni to‘ldiring.",
      "Не удалось загрузить рейтинг. Попробуйте позже.": "Reytingni yuklab bo‘lmadi. Keyinroq urinib ko‘ring.",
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
      "Не удалось скопировать ссылку.": "Taklif havolasini nusxalab bo‘lmadi.",
      "Не удалось открыть отправку приглашения.": "Taklif yuborishni ochib bo‘lmadi.",
      "Присоединяйся к Gold Star!": "Gold Star'ga qo‘shiling!",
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
      "сум": "so‘m"
    },

    en: {
      "Не указано": "Not specified",
      "Кешбэк": "Cashback",
      "с каждого пополнения": "on every top-up",
      "До": "Until",
      "ещё": "more",
      "Всего пополнений": "Total top-ups",
      "Максимальный уровень кешбэка": "Maximum cashback level",
      "Старт": "Start",
      "Ваш уровень кешбэка": "Your cashback level",
      "До уровня 2%": "Progress to 2% level",
      "До уровня 3%": "Progress to 3% level",
      "До уровня 5%": "Progress to 5% level",
      "Максимальный уровень достигнут": "Maximum level reached",
      "Следующий уровень кешбэка": "Next cashback level",
      "Уровень открыт": "Level unlocked",
      "Подтверждённые пополнения": "Confirmed top-ups",
      "Активен": "Active",
      "Следующий": "Next",
      "Пройден": "Completed",
      "Отправить другу": "Send to a friend",
      "1% кешбэк": "1% cashback",
      "2% кешбэк": "2% cashback",
      "Текущий базовый уровень": "Current base level",
      "После 100 000 сум успешных пополнений": "After 100,000 UZS in successful top-ups",
      "Ваша реферальная ссылка": "Your referral link",
      "Имя пользователя": "Username",
      "Учитываются подтверждённые пополнения.": "Only confirmed top-ups are counted.",
      "Загрузка ссылки…": "Loading link…",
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
      "Приглашайте друзей в Gold Star и получайте бонусы:": "Invite friends to Gold Star and earn bonuses:",
      "Условия начисления": "Bonus conditions",
      "+250 сум — когда друг запустит бота и подтвердит подписку на @GoldStarUz_News.": "+250 UZS — when your friend starts the bot and confirms subscription to @GoldStarUz_News.",
      "+500 сум — после первого успешного пополнения кошелька приглашённым другом.": "+500 UZS — after your invited friend completes their first successful wallet top-up.",
      "Каждый бонус начисляется один раз за каждого приглашённого друга.": "Each bonus is credited once per invited friend.",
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
      "Ссылка поддержки ещё не настроена.": "The support link is not configured yet.",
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

  Object.assign(TRANSLATIONS.uz, {
    "Цена в каталоге": "Katalogdagi narx",
    "Ваш username: ": "Sizning username: ",
    "Ваш username не указан. Добавьте username в настройках Telegram.": "Username ko‘rsatilmagan. Telegram sozlamalarida username qo‘shing.",
    "Ищем username…": "Username qidirilmoqda…",
    "В Gold Star пользователь пока не зарегистрирован. Проверьте username.": "Foydalanuvchi Gold Star'da hali ro‘yxatdan o‘tmagan. Username'ni tekshiring.",
    "Не удалось найти username. Проверьте написание.": "Username topilmadi. To‘g‘ri yozilganini tekshiring.",
    "Username не указан. Добавьте имя пользователя в настройках Telegram и попробуйте снова.": "Username ko‘rsatilmagan. Telegram sozlamalarida username qo‘shib, qayta urinib ko‘ring.",
    "Автопополнение": "Avto to‘ldirish",
    "Автопополнение временно недоступно.": "Avto to‘ldirish vaqtincha ishlamayapti.",
    "Баланс зачисляется автоматически сразу после перевода": "Pul o‘tkazilishi bilan balans avtomatik to‘ldiriladi",
    "Баланс пополнен": "Balans to‘ldirildi",
    "Временно недоступно": "Vaqtincha mavjud emas",
    "Время истекло": "Vaqt tugadi",
    "Время на оплату закончилось, сумма освобождена. Если вы уже перевели деньги — напишите в поддержку.": "To‘lov vaqti tugadi, summa bo‘shatildi. Agar pulni o‘tkazgan bo‘lsangiz — yordamga yozing.",
    "Заявка отменена": "Ariza bekor qilindi",
    "Заявка отменена, сумма освобождена.": "Ariza bekor qilindi, summa bo‘shatildi.",
    "Максимум": "Maksimal",
    "Минимум": "Minimal",
    "На перевод точной суммы даётся": "Aniq summani o‘tkazish uchun vaqt",
    "Например, 50 000": "Masalan, 50 000",
    "Новое автопополнение": "Yangi avto to‘ldirish",
    "Номер карты": "Karta raqami",
    "Ожидаем перевод": "To‘lov kutilmoqda",
    "Отлично": "Ajoyib",
    "Отмена...": "Bekor qilinmoqda...",
    "Отменить заявку": "Arizani bekor qilish",
    "Отправьте чек — администратор проверит вручную": "Chek yuboring — administrator qo‘lda tekshiradi",
    "Переведите точную сумму — баланс пополнится автоматически.": "Aniq summani o‘tkazing — balans avtomatik to‘ldiriladi.",
    "Пополнение с чеком": "Chek bilan to‘ldirish",
    "Скопировать": "Nusxalash",
    "Создать автопополнение": "Avto to‘ldirishni boshlash",
    "Сумма пополнения": "To‘ldirish summasi",
    "Текущий баланс": "Joriy balans",
    "Точная сумма": "O‘tkaziladigan summa",
    "К зачислению": "Hisobga tushadi",
    "После проверки чека баланс будет пополнен.": "Chek tekshirilgandan so‘ng balans to‘ldiriladi.",
    "Эту сумму уже оплачивает другой пользователь. Введите другую сумму или выберите вариант:": "Bu summani hozir boshqa foydalanuvchi to‘layapti. Boshqa summa kiriting yoki variantni tanlang:",
    "мин": "daqiqa",
    "сейчас занята": "hozir band",
    "успешно зачислено.": "muvaffaqiyatli tushdi.",
    "Сумма скопирована.": "Summa nusxalandi.",
    "Номер карты скопирован.": "Karta raqami nusxalandi.",
    "Не удалось создать заявку.": "Ariza yaratib bo‘lmadi.",
    "Не удалось отменить заявку.": "Arizani bekor qilib bo‘lmadi."
  });

  Object.assign(TRANSLATIONS.en, {
    "Цена в каталоге": "Catalog price",
    "Ваш username: ": "Your username: ",
    "Ваш username не указан. Добавьте username в настройках Telegram.": "Your username is not set. Add one in Telegram settings.",
    "Ищем username…": "Searching username…",
    "В Gold Star пользователь пока не зарегистрирован. Проверьте username.": "This user is not registered in Gold Star yet. Check the username.",
    "Не удалось найти username. Проверьте написание.": "Could not find username. Check the spelling.",
    "Username не указан. Добавьте имя пользователя в настройках Telegram и попробуйте снова.": "Username is not set. Add one in Telegram settings and try again.",
    "Автопополнение": "Auto top-up",
    "Автопополнение временно недоступно.": "Auto top-up is temporarily unavailable.",
    "Баланс зачисляется автоматически сразу после перевода": "Balance is credited automatically right after the transfer",
    "Баланс пополнен": "Balance topped up",
    "Временно недоступно": "Temporarily unavailable",
    "Время истекло": "Time is up",
    "Время на оплату закончилось, сумма освобождена. Если вы уже перевели деньги — напишите в поддержку.": "The payment time is over and the amount was released. If you already transferred money, contact support.",
    "Заявка отменена": "Request cancelled",
    "Заявка отменена, сумма освобождена.": "The request was cancelled and the amount released.",
    "Максимум": "Maximum",
    "Минимум": "Minimum",
    "На перевод точной суммы даётся": "Time to transfer the exact amount",
    "Например, 50 000": "For example, 50 000",
    "Новое автопополнение": "New auto top-up",
    "Номер карты": "Card number",
    "Ожидаем перевод": "Waiting for transfer",
    "Отлично": "Great",
    "Отмена...": "Cancelling...",
    "Отменить заявку": "Cancel request",
    "Отправьте чек — администратор проверит вручную": "Send a receipt — an administrator checks it manually",
    "Переведите точную сумму — баланс пополнится автоматически.": "Transfer the exact amount — the balance will be credited automatically.",
    "Пополнение с чеком": "Top up with receipt",
    "Скопировать": "Copy",
    "Создать автопополнение": "Start auto top-up",
    "Сумма пополнения": "Top-up amount",
    "Текущий баланс": "Current balance",
    "Точная сумма": "Transfer amount",
    "К зачислению": "Amount to be credited",
    "После проверки чека баланс будет пополнен.": "Your balance will be topped up after the receipt is verified.",
    "Эту сумму уже оплачивает другой пользователь. Введите другую сумму или выберите вариант:": "Another user is already paying this amount. Enter a different amount or pick an option:",
    "мин": "min",
    "сейчас занята": "is currently reserved",
    "успешно зачислено.": "was credited successfully.",
    "Сумма скопирована.": "Amount copied.",
    "Номер карты скопирован.": "Card number copied.",
    "Не удалось создать заявку.": "Could not create the request.",
    "Не удалось отменить заявку.": "Could not cancel the request."
  });

  Object.assign(TRANSLATIONS.uz, {
    "Пополнение баланса": "Balansni to‘ldirish",
    "Сумма пополнения, сум": "To‘ldirish summasi, so‘m",
    "Создать заявку": "Ariza yaratish",
    "Заявка создана": "Ariza yaratildi",
    "Быстрый выбор суммы": "Summani tez tanlash",
    "Это заявка на ручное пополнение.": "Bu qo‘lda to‘ldirish uchun ariza.",
    "Баланс зачисляется после проверки оплаты.": "To‘lov tekshirilgach balans to‘ldiriladi.",
    "Язык интерфейса": "Interfeys tili",
    "Выберите язык приложения:": "Ilova tilini tanlang:",
    "Понятно": "Tushunarli"
  });
  Object.assign(TRANSLATIONS.en, {
    "Пополнение баланса": "Balance top-up",
    "Сумма пополнения, сум": "Top-up amount, UZS",
    "Создать заявку": "Create request",
    "Заявка создана": "Request created",
    "Быстрый выбор суммы": "Quick amount selection",
    "Это заявка на ручное пополнение.": "This is a manual top-up request.",
    "Баланс зачисляется после проверки оплаты.": "The balance is credited after payment verification.",
    "Язык интерфейса": "Interface language",
    "Выберите язык приложения:": "Choose your app language:",
    "Понятно": "Got it"
  });

  Object.assign(TRANSLATIONS.uz, {
  "Проверяем получателя...": "Qabul qiluvchi tekshirilmoqda...",
  "Подтверждение заказа": "Buyurtmani tasdiqlash",
  "Отправляем заказ...": "Buyurtma yuborilmoqda...",
  "Подтвердить и купить": "Tasdiqlash va sotib olish",
  "Купить": "Sotib olish",
  "Карточка товара": "Mahsulot kartasi",
  "Заказ Gold Star": "Gold Star buyurtmasi",
  "Заказ принят": "Buyurtma qabul qilindi",
  "Обработка заказа...": "Buyurtma qayta ishlanmoqda...",
  "Для автоматической покупки нужен Telegram username. Введите его вручную.": "Avtomatik xarid uchun Telegram username kerak. Uni qo‘lda kiriting.",
  "Укажите от 50 до 10 000 Stars.": "50 dan 10 000 gacha Stars kiriting.",
  "Не удалось скопировать. Выделите значение вручную.": "Nusxalab bo‘lmadi. Qiymatni qo‘lda belgilang.",
  "Не удалось открыть чат с ботом. Откройте @gold_star_shop_uz_bot вручную.": "Bot bilan suhbatni ochib bo‘lmadi. @gold_star_shop_uz_bot manzilini qo‘lda oching.",
  "Не удалось определить номер заявки.": "Ariza raqamini aniqlab bo‘lmadi.",
  "Заявка отменена.": "Ariza bekor qilindi.",
  "Статус заказа обновлён.": "Buyurtma holati yangilandi.",
  "Обновить статус заказа": "Buyurtma holatini yangilash",
  "Нет доступа к админ-панели.": "Admin paneliga kirish huquqi yo‘q.",
  "Не удалось открыть пользователя.": "Foydalanuvchini ochib bo‘lmadi.",
  "Не удалось открыть заявку.": "Arizani ochib bo‘lmadi.",
  "Не удалось обработать заявку.": "Arizani qayta ishlab bo‘lmadi.",
  "Не удалось загрузить раздел.": "Bo‘limni yuklab bo‘lmadi.",
  "Укажи корректные цены.": "To‘g‘ri narxlarni kiriting.",
  "Цены обновлены. Изменение записано в журнал.": "Narxlar yangilandi. O‘zgarish jurnalga yozildi.",
  "Не удалось изменить цену.": "Narxni o‘zgartirib bo‘lmadi.",
  "Изменить цену": "Narxni o‘zgartirish",
  "Цена в сумах (UZS)": "Narx so‘mda (UZS)",
  "Цена в Telegram Stars (XTR)": "Telegram Stars narxi (XTR)",
  "Сохранить цены": "Narxlarni saqlash",
  "Обновить данные": "Ma’lumotlarni yangilash",
  "Профиль пользователя": "Foydalanuvchi profili",
  "Имя": "Ism",
  "Юзернейм": "Username",
  "Не указан": "Ko‘rsatilmagan",
  "Регистрация": "Ro‘yxatdan o‘tish",
  "Основной баланс": "Asosiy balans",
  "Бонусный баланс": "Bonus balansi",
  "Приглашено друзей": "Taklif qilingan do‘stlar",
  "Бонусы за подписку": "Obuna uchun bonuslar",
  "Бонусы за первое пополнение": "Birinchi to‘ldirish uchun bonuslar",
  "Пополнения": "Hisob to‘ldirishlar",
  "Пополнений нет": "Hisob to‘ldirishlar yo‘q",
  "Последние операции": "Oxirgi amaliyotlar",
  "Операций нет": "Amaliyotlar yo‘q",
  "Загрузка чека...": "Chek yuklanmoqda...",
  "Чек прикреплён, но загрузить предпросмотр не удалось.": "Chek biriktirildi, lekin oldindan ko‘rish yuklanmadi.",
  "Пользователь ещё не отправил скриншот чека.": "Foydalanuvchi hali chek rasmini yubormagan.",
  "Чек, отправленный пользователем": "Foydalanuvchi yuborgan chek",
  "Принять пополнение": "To‘lovni tasdiqlash",
  "Отклонить": "Rad etish",
  "Пополнение подтверждено.": "Hisob to‘ldirish tasdiqlandi.",
  "Заявка отклонена.": "Ariza rad etildi.",
  "Ожидает подтверждения": "Tasdiqlanish kutilmoqda",
  "Подтверждено": "Tasdiqlandi",
  "Оплачено": "To‘landi",
  "В обработке": "Jarayonda",
  "Выполнено": "Bajarildi",
  "Отклонено": "Rad etildi",
  "Отменено": "Bekor qilindi",
  "Возвращено": "Qaytarildi",
  "Ошибка": "Xatolik",
  "Статус не указан": "Holat ko‘rsatilmagan",
  "Дата не указана": "Sana ko‘rsatilmagan",
  "Покупка": "Xarid",
  "Открыть подробности": "Batafsil ma’lumot"
});

Object.assign(TRANSLATIONS.en, {
  "Проверяем получателя...": "Checking recipient...",
  "Подтверждение заказа": "Order confirmation",
  "Отправляем заказ...": "Sending order...",
  "Подтвердить и купить": "Confirm and buy",
  "Купить": "Buy",
  "Карточка товара": "Product card",
  "Заказ Gold Star": "Gold Star order",
  "Заказ принят": "Order accepted",
  "Обработка заказа...": "Processing order...",
  "Для автоматической покупки нужен Telegram username. Введите его вручную.": "A Telegram username is required for automatic purchase. Enter it manually.",
  "Укажите от 50 до 10 000 Stars.": "Enter between 50 and 10,000 Stars.",
  "Не удалось скопировать. Выделите значение вручную.": "Could not copy. Select the value manually.",
  "Не удалось открыть чат с ботом. Откройте @gold_star_shop_uz_bot вручную.": "Could not open the bot chat. Open @gold_star_shop_uz_bot manually.",
  "Не удалось определить номер заявки.": "Could not determine the request number.",
  "Заявка отменена.": "Request cancelled.",
  "Статус заказа обновлён.": "Order status updated.",
  "Обновить статус заказа": "Refresh order status",
  "Нет доступа к админ-панели.": "Admin panel access denied.",
  "Не удалось открыть пользователя.": "Could not open user.",
  "Не удалось открыть заявку.": "Could not open request.",
  "Не удалось обработать заявку.": "Could not process request.",
  "Не удалось загрузить раздел.": "Could not load section.",
  "Укажи корректные цены.": "Enter valid prices.",
  "Цены обновлены. Изменение записано в журнал.": "Prices updated. The change was recorded.",
  "Не удалось изменить цену.": "Could not change price.",
  "Изменить цену": "Change price",
  "Цена в сумах (UZS)": "Price in UZS",
  "Цена в Telegram Stars (XTR)": "Price in Telegram Stars (XTR)",
  "Сохранить цены": "Save prices",
  "Обновить данные": "Refresh data",
  "Профиль пользователя": "User profile",
  "Имя": "Name",
  "Юзернейм": "Username",
  "Не указан": "Not specified",
  "Регистрация": "Registration",
  "Основной баланс": "Main balance",
  "Бонусный баланс": "Bonus balance",
  "Приглашено друзей": "Friends invited",
  "Бонусы за подписку": "Subscription bonuses",
  "Бонусы за первое пополнение": "First top-up bonuses",
  "Пополнения": "Top-ups",
  "Пополнений нет": "No top-ups",
  "Последние операции": "Recent transactions",
  "Операций нет": "No transactions",
  "Загрузка чека...": "Loading receipt...",
  "Чек прикреплён, но загрузить предпросмотр не удалось.": "Receipt attached, but preview could not be loaded.",
  "Пользователь ещё не отправил скриншот чека.": "The user has not sent a receipt screenshot yet.",
  "Чек, отправленный пользователем": "Receipt sent by user",
  "Принять пополнение": "Approve top-up",
  "Отклонить": "Reject",
  "Пополнение подтверждено.": "Top-up approved.",
  "Заявка отклонена.": "Request rejected.",
  "Ожидает подтверждения": "Awaiting confirmation",
  "Подтверждено": "Confirmed",
  "Оплачено": "Paid",
  "В обработке": "Processing",
  "Выполнено": "Completed",
  "Отклонено": "Rejected",
  "Отменено": "Cancelled",
  "Возвращено": "Refunded",
  "Ошибка": "Error",
  "Статус не указан": "Status not specified",
  "Дата не указана": "Date not specified",
  "Открыть подробности": "View details"
});

Object.assign(TRANSLATIONS.uz, {
  "Рейтинг покупателей": "Xaridorlar reytingi",
  "ПОПУЛЯРНОЕ": "OMMABOP",
  "Другая сумма Stars": "Boshqa miqdorda Stars",
  "Сумма": "Miqdor",
  "Например, 75": "Masalan, 75",
  "От 50 до 10 000 Stars": "50 dan 10 000 Stars gacha",
  "Продолжить": "Davom etish",
  "Бонусы и приглашения": "Bonuslar va takliflar"
});

Object.assign(TRANSLATIONS.en, {
  "Рейтинг покупателей": "Customer Rankings",
  "ПОПУЛЯРНОЕ": "POPULAR",
  "Другая сумма Stars": "Custom Stars Amount",
  "Сумма": "Amount",
  "Например, 75": "For example, 75",
  "От 50 до 10 000 Stars": "From 50 to 10,000 Stars",
  "Продолжить": "Continue",
  "Бонусы и приглашения": "Bonuses and Referrals"
});
  
  Object.assign(TRANSLATIONS.uz, {
    "Gifts": "Sovg‘alar", "Telegram Gifts": "Telegram sovg‘alari",
    "Heart": "Yurak", "Hearts": "Yuraklar", "Teddy": "Ayiqcha",
    "Gift": "Sovg‘a", "Rose": "Atirgul", "Cake": "Tort",
    "Bouquet": "Guldasta", "Rocket": "Raketa", "Champagne": "Shampan",
    "Trophy": "Kubok", "Ring": "Uzuk", "Diamond": "Olmos",
    "Другая сумма Stars": "Boshqa miqdordagi Stars", "Другое количество Stars": "Boshqa miqdordagi Stars", "Количество": "Miqdor", "Сумма": "Miqdor",
    "Например, 75": "Masalan, 75", "Подарки": "Sovg‘alar",
    "Do'kon obunasi faol emas": "Do‘kon obunasi faol emas. TolovAPI provayderi do‘kon obunasini faollashtirishi kerak."
  });
  Object.assign(TRANSLATIONS.en, {
    "Gifts": "Gifts", "Telegram Gifts": "Telegram Gifts",
    "Heart": "Heart", "Hearts": "Hearts", "Teddy": "Teddy Bear",
    "Gift": "Gift", "Rose": "Rose", "Cake": "Cake",
    "Bouquet": "Bouquet", "Rocket": "Rocket", "Champagne": "Champagne",
    "Trophy": "Trophy", "Ring": "Ring", "Diamond": "Diamond",
    "Другая сумма Stars": "Other Stars quantity", "Другое количество Stars": "Other Stars quantity", "Количество": "Quantity", "Сумма": "Quantity",
    "Например, 75": "For example, 75", "Подарки": "Gifts",
    "Do'kon obunasi faol emas": "The shop subscription is inactive. The TolovAPI provider must activate the shop subscription."
  });

  const RU_TRANSLATIONS = {
    "Gifts": "Подарки", "Telegram Gifts": "Подарки Telegram",
    "Heart": "Сердце", "Hearts": "Сердца", "Teddy": "Мишка",
    "Gift": "Подарок", "Rose": "Роза", "Cake": "Торт",
    "Bouquet": "Букет", "Rocket": "Ракета", "Champagne": "Шампанское",
    "Trophy": "Кубок", "Ring": "Кольцо", "Diamond": "Алмаз",
    "Другое количество Stars": "Другое количество Stars",
    "Количество": "Количество", "Другая сумма Stars": "Другое количество Stars",
    "Do'kon obunasi faol emas": "Подписка магазина TolovAPI не активна. Обратитесь к провайдеру TolovAPI для её включения."
  };


  // Complete UI translations for static labels, loading states and common dynamic messages.
  Object.assign(TRANSLATIONS.uz, {
    "Подключаем магазин…": "Do‘kon ulanmoqda…",
    "Этап 1 из 3": "1-bosqich / 3",
    "Добро пожаловать в Gold Star": "Gold Star'ga xush kelibsiz",
    "Доступно для покупок": "Xaridlar uchun mavjud",
    "Ожидаем оплату": "To‘lov kutilmoqda",
    "Топ-3 покупателя недели": "Haftaning TOP-3 xaridori",
    "Бонус 10 000 сум": "10 000 so‘m bonus",
    "Ваш рейтинг: —": "Reytingingiz: —",
    "Звёзды": "Yulduzlar",
    "Звёзды Telegram": "Telegram yulduzlari",
    "Премиум": "Premium",
    "Подписка Telegram Premium": "Telegram Premium obunasi",
    "Бонусы и приглашение друзей": "Bonuslar va do‘stlarni taklif qilish",
    "Делись своим приглашением и получай бонусы за друзей.": "Taklif havolangizni ulashing va do‘stlaringiz uchun bonus oling.",
    "ВЫБИРАЙ И ПОКУПАЙ": "TANLANG VA SOTIB OLING",
    "1 место": "1-o‘rin",
    "2 место": "2-o‘rin",
    "3 место": "3-o‘rin",
    "5 000 сум": "5 000 so‘m",
    "3 000 сум": "3 000 so‘m",
    "2 000 сум": "2 000 so‘m",
    "Рейтинг пока недоступен.": "Reyting hozircha mavjud emas.",
    "Получай дополнительные бонусы,": "Qo‘shimcha bonuslarga ega bo‘ling,",
    "приглашая друзей в Gold Star.": "do‘stlaringizni Gold Star'ga taklif qilib.",
    "Пригласить друга": "Do‘stni taklif qilish",
    "Как получить бонусы?": "Bonuslarni qanday olish mumkin?",
    "Заказы": "Buyurtmalar",
    "Админ-панель": "Admin paneli",
    "Загрузка истории...": "Tarix yuklanmoqda...",
    "Закрыть": "Yopish",
    "Оформление заказа": "Buyurtmani rasmiylashtirish",
    "Получатель (@username или Telegram ID)": "Qabul qiluvchi (@username yoki Telegram ID)",
    "Подтвердить заказ": "Buyurtmani tasdiqlash",
    "Отправка...": "Yuborilmoqda...",
    "Создание...": "Yaratilmoqda...",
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
    "Реквизиты не получены от сервера.": "To‘lov rekvizitlari serverdan olinmadi.",
    "Обратитесь в поддержку.": "Yordam xizmatiga murojaat qiling.",
    "Ссылка поддержки ещё не настроена.": "Yordam havolasi hali sozlanmagan.",
    "Не удалось получить Telegram ID.": "Telegram ID olinmadi.",
    "Ссылка приглашения пока не настроена.": "Taklif havolasi hali sozlanmagan.",
    "Ссылка приглашения скопирована.": "Taklif havolasi nusxalandi.",
    "Не удалось скопировать ссылку.": "Havolani nusxalab bo‘lmadi.",
    "Не удалось открыть отправку приглашения.": "Taklif yuborishni ochib bo‘lmadi.",
    "Присоединяйся к Gold Star!": "Gold Star'ga qo‘shiling!",
    "Больше возможностей в Telegram": "Telegram'da ko‘proq imkoniyatlar",
    "Покупки в Telegram": "Telegram'dagi xaridlar",
    "Оплачивайте цифровые товары и услуги внутри Telegram.": "Telegram ichida raqamli mahsulot va xizmatlar uchun to‘lang.",
    "Поддержка авторов": "Mualliflarni qo‘llab-quvvatlash",
    "Отправляйте Stars авторам каналов и создателям контента.": "Kanal mualliflari va kontent yaratuvchilarga Stars yuboring.",
    "Платный контент": "Pullik kontent",
    "Получайте доступ к публикациям и материалам за Stars.": "Stars orqali postlar va materiallardan foydalaning.",
    "Подарки, которые можно отправлять в Telegram": "Telegram orqali yuborish mumkin bo‘lgan sovg‘alar",
    "Порадовать близких": "Yaqinlaringizni xursand qiling",
    "Отправляйте друзьям и знакомым подарки в Telegram.": "Do‘stlaringiz va tanishlaringizga Telegram orqali sovg‘alar yuboring.",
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
    "Спасибо за покупку в Gold Star!": "Gold Star'dagi xaridingiz uchun rahmat!",
    "Готово": "Tayyor",
    "Кому отправить?": "Kimga yuborilsin?",
    "Себе": "O‘zimga",
    "Цена": "Narx",
    "Ваш баланс": "Balansingiz",
    "Купить": "Sotib olish",
    "Пополнить баланс": "Balansni to‘ldirish",
    "Закрыть": "Yopish",
    "Дата и время": "Sana va vaqt",
    "Статус": "Holat",
    "ID операции": "Amaliyot ID raqami",
    "Получатель": "Qabul qiluvchi",
    "Способ оплаты": "To‘lov usuli",
    "Тип карты": "Karta turi",
    "Получатель платежа": "To‘lovni qabul qiluvchi",
    "Описание": "Tavsif",
    "ID заказа партнёра": "Hamkor buyurtmasi ID raqami",
    "Статус PayStars": "PayStars holati",
    "Обзор": "Umumiy ko‘rinish",
    "Цены": "Narxlar",
    "Пользователи": "Foydalanuvchilar",
    "Логи": "Jurnallar",
    "Без категории": "Kategoriyasiz",
    "Выключен": "O‘chirilgan",
    "Нажми на строку пользователя, чтобы открыть полную информацию.": "To‘liq ma’lumotni ochish uchun foydalanuvchi qatorini bosing.",
    "Нет": "Yo‘q",
    "Без имени": "Ismsiz",
    "Точно": "Haqiqatan ham",
    "Переведите точную сумму": "Aniq summani o‘tkazing",
    "Скопировать": "Nusxalash",
    "Сумма скопирована": "Summa nusxalandi",
    "Номер карты скопирован": "Karta raqami nusxalandi",
    "Проверяем поступление…": "To‘lov kelib tushgani tekshirilmoqda…",
    "Открываем Telegram…": "Telegram ochilmoqda…",
    "Платёж пока не найден. Отправьте чек в боте.": "To‘lov hali topilmadi. Botga chekni yuboring.",
    "Я оплатил — отправить чек": "To‘ladim — chekni yuborish",
    "Отменить операцию": "Amaliyotni bekor qilish",
    "Номер карты пока не настроен. Обратитесь в поддержку.": "Karta raqami hali sozlanmagan. Yordam xizmatiga murojaat qiling.",
    "Ожидает обработки": "Qayta ishlash kutilmoqda",
    "Доставлен": "Yetkazildi",
    "Завершён": "Yakunlandi",
    "Отклонён": "Rad etildi",
    "Отменён": "Bekor qilindi",
    "Принят": "Qabul qilindi",
    "В процессе": "Jarayonda",
    "Цена после проверки": "Tekshiruvdan keyingi narx",
    "Пополнить на": "Quyidagi summaga to‘ldirish:",
    "Подтвердите": "Tasdiqlang",
    "Пользователь ещё не отправил скриншот чека.": "Foydalanuvchi hali chek rasmini yubormagan."
  });
  Object.assign(TRANSLATIONS.en, {
    "Подключаем магазин…": "Connecting to the store…",
    "Этап 1 из 3": "Step 1 of 3",
    "Добро пожаловать в Gold Star": "Welcome to Gold Star",
    "Доступно для покупок": "Available for purchases",
    "Ожидаем оплату": "Awaiting payment",
    "Топ-3 покупателя недели": "Top 3 customers of the week",
    "Бонус 10 000 сум": "10,000 UZS bonus",
    "Ваш рейтинг: —": "Your ranking: —",
    "Звёзды": "Stars",
    "Звёзды Telegram": "Telegram Stars",
    "Премиум": "Premium",
    "Подписка Telegram Premium": "Telegram Premium subscription",
    "Бонусы и приглашение друзей": "Bonuses and referrals",
    "Делись своим приглашением и получай бонусы за друзей.": "Share your referral link and earn bonuses for friends.",
    "ВЫБИРАЙ И ПОКУПАЙ": "CHOOSE AND BUY",
    "1 место": "1st place",
    "2 место": "2nd place",
    "3 место": "3rd place",
    "5 000 сум": "5,000 UZS",
    "3 000 сум": "3,000 UZS",
    "2 000 сум": "2,000 UZS",
    "Рейтинг пока недоступен.": "Ranking is not available yet.",
    "Получай дополнительные бонусы,": "Earn additional bonuses",
    "приглашая друзей в Gold Star.": "by inviting friends to Gold Star.",
    "Пригласить друга": "Invite a friend",
    "Как получить бонусы?": "How to earn bonuses?",
    "Заказы": "Orders",
    "Админ-панель": "Admin panel",
    "Загрузка истории...": "Loading history...",
    "Закрыть": "Close",
    "Оформление заказа": "Place an order",
    "Получатель (@username или Telegram ID)": "Recipient (@username or Telegram ID)",
    "Подтвердить заказ": "Confirm order",
    "Отправка...": "Sending...",
    "Создание...": "Creating...",
    "История пока пуста.": "Your history is empty.",
    "Требуется подписка": "Subscription required",
    "Открыть канал": "Open channel",
    "Для использования Gold Star подпишитесь на канал": "Subscribe to the channel to use Gold Star",
    "Товар": "Product",
    "Операция": "Transaction",
    "Цена будет проверена сервером.": "The price will be verified by the server.",
    "Заказ будет оформлен с основного баланса.": "The order will be paid from your main balance.",
    "Укажите количество от 1 до 50.": "Enter a quantity from 1 to 50.",
    "Укажите получателя.": "Enter a recipient.",
    "У товара отсутствует ID.": "The product ID is missing.",
    "Заявка на заказ принята.": "Your order request has been accepted.",
    "Проверьте сумму пополнения.": "Check the top-up amount.",
    "Реквизиты не получены от сервера.": "Payment details were not received from the server.",
    "Обратитесь в поддержку.": "Contact support.",
    "Ссылка поддержки ещё не настроена.": "The support link has not been configured yet.",
    "Не удалось получить Telegram ID.": "Could not retrieve the Telegram ID.",
    "Ссылка приглашения пока не настроена.": "The referral link has not been configured yet.",
    "Ссылка приглашения скопирована.": "Referral link copied.",
    "Не удалось скопировать ссылку.": "Could not copy the link.",
    "Не удалось открыть отправку приглашения.": "Could not open the referral share dialog.",
    "Присоединяйся к Gold Star!": "Join Gold Star!",
    "Больше возможностей в Telegram": "More features in Telegram",
    "Покупки в Telegram": "Purchases in Telegram",
    "Оплачивайте цифровые товары и услуги внутри Telegram.": "Pay for digital goods and services inside Telegram.",
    "Поддержка авторов": "Support creators",
    "Отправляйте Stars авторам каналов и создателям контента.": "Send Stars to channel owners and content creators.",
    "Платный контент": "Paid content",
    "Получайте доступ к публикациям и материалам за Stars.": "Access posts and content using Stars.",
    "Подарки, которые можно отправлять в Telegram": "Gifts you can send in Telegram",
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
    "Спасибо за покупку в Gold Star!": "Thank you for shopping at Gold Star!",
    "Готово": "Done",
    "Кому отправить?": "Who should receive it?",
    "Себе": "Myself",
    "Цена": "Price",
    "Ваш баланс": "Your balance",
    "Купить": "Buy",
    "Пополнить баланс": "Top up balance",
    "Закрыть": "Close",
    "Дата и время": "Date and time",
    "Статус": "Status",
    "ID операции": "Transaction ID",
    "Получатель": "Recipient",
    "Способ оплаты": "Payment method",
    "Тип карты": "Card type",
    "Получатель платежа": "Payment recipient",
    "Описание": "Description",
    "ID заказа партнёра": "Partner order ID",
    "Статус PayStars": "PayStars status",
    "Обзор": "Overview",
    "Цены": "Prices",
    "Пользователи": "Users",
    "Логи": "Logs",
    "Без категории": "Uncategorized",
    "Выключен": "Disabled",
    "Нажми на строку пользователя, чтобы открыть полную информацию.": "Click a user row to view full details.",
    "Нет": "No",
    "Без имени": "Unnamed",
    "Точно": "Are you sure",
    "Переведите точную сумму": "Transfer the exact amount",
    "Скопировать": "Copy",
    "Сумма скопирована": "Amount copied",
    "Номер карты скопирован": "Card number copied",
    "Проверяем поступление…": "Checking for the payment…",
    "Открываем Telegram…": "Opening Telegram…",
    "Платёж пока не найден. Отправьте чек в боте.": "Payment not found yet. Send the receipt in the bot.",
    "Я оплатил — отправить чек": "I have paid — send receipt",
    "Отменить операцию": "Cancel transaction",
    "Номер карты пока не настроен. Обратитесь в поддержку.": "The card number has not been configured yet. Contact support.",
    "Ожидает обработки": "Awaiting processing",
    "Доставлен": "Delivered",
    "Завершён": "Completed",
    "Отклонён": "Rejected",
    "Отменён": "Cancelled",
    "Принят": "Accepted",
    "В процессе": "In progress",
    "Цена после проверки": "Price after verification",
    "Пополнить на": "Top up by",
    "Подтвердите": "Confirm",
    "Пользователь ещё не отправил скриншот чека.": "The user has not sent a receipt screenshot yet."
  });
  Object.assign(RU_TRANSLATIONS, {
    "Gifts": "Подарки",
    "Telegram Gifts": "Подарки Telegram",
    "Heart": "Сердце",
    "Hearts": "Сердца",
    "Teddy": "Мишка",
    "Gift": "Подарок",
    "Rose": "Роза",
    "Cake": "Торт",
    "Bouquet": "Букет",
    "Rocket": "Ракета",
    "Champagne": "Шампанское",
    "Trophy": "Кубок",
    "Ring": "Кольцо",
    "Diamond": "Алмаз"
  });

  function t(text) {
    const value = String(text ?? "");
    const normalized = value.replace(/\\s+/g, " ").trim();
    return (state.language === "ru" ? (RU_TRANSLATIONS[value] || RU_TRANSLATIONS[normalized]) : (TRANSLATIONS[state.language]?.[value] || TRANSLATIONS[state.language]?.[normalized])) || value;
  }

  const originalTextNodes = new WeakMap();

  function translateStaticDOM() {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;

    while ((node = walker.nextNode())) {
      const parent = node.parentElement;

      if (!parent ||
    ["SCRIPT", "STYLE"].includes(parent.tagName) ||
    parent.closest("#languageButton")) {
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
  const languageText = language.flag + " " + language.short;

  if (languageButton.textContent !== languageText) {
    languageButton.textContent = languageText;
  }

  languageButton.setAttribute("aria-label", t("Язык интерфейса"));
  languageButton.setAttribute("title", t("Язык интерфейса"));
}

    const supportButton = $("#supportButton");
    if (supportButton) {
      supportButton.setAttribute("aria-label", t("Поддержка"));
    }
  }

  let translationObserver = null;
  let translationTimer = null;

  function observeDynamicTranslations() {
    if (translationObserver || !document.body) return;

    translationObserver = new MutationObserver(() => {
      if (translationTimer) return;

      translationTimer = setTimeout(() => {
        translationTimer = null;
        translateStaticDOM();
      }, 300);
    });

    translationObserver.observe(document.body, {
      childList: true,
      subtree: true
    });
  }

  function setLanguage(language) {
    if (!LANGUAGES[language]) return;

    // Close first so DOM translation/rendering cannot leave the selector open.
    closeModal();
    state.language = language;

    try {
      localStorage.setItem("gold_star_language", language);
    } catch (_) {}

    api("/language", {
      method: "POST",
      body: JSON.stringify({ language_code: language })
    }).catch(error => console.warn("Не удалось сохранить язык аккаунта:", error));

    translateStaticDOM();

    const title = $("#catalogTitle");
    if (title) title.textContent = t(CATEGORY_TITLES[state.category]);

    const detailsButton = $("#detailsButton");
    if (detailsButton) {
      detailsButton.textContent = t(CATEGORY_INFO[state.category].title);
    }

    renderProducts();
    renderProfile();

    if ($("#historySection") &&
        !$("#historySection").classList.contains("hidden")) {
      loadHistory();
    }
  }

  function openLanguageModal() {
    const options = Object.entries(LANGUAGES).map(([code, language]) => `
      <button
        class="profile-action language-option${state.language === code ? " is-selected" : ""}"
        type="button"
        data-language="${code}"
        aria-pressed="${state.language === code ? "true" : "false"}"
        style="width:100%;margin:8px 0;${state.language === code ? "border:1px solid #e7bd58;background:rgba(244,198,94,.12);" : ""}"
      >
        <span>${language.flag} ${language.name}</span>
        <span aria-hidden="true">${state.language === code ? "✓" : "›"}</span>
      </button>
    `).join("");

    openModal(t("Язык интерфейса"), `
      <p>${t("Выберите язык приложения:")}</p>
      ${options}
    `);

    $$("[data-language]", $("#modalContent")).forEach(button => {
      button.addEventListener("click", () => setLanguage(button.dataset.language));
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
    toast.timer = setTimeout(() => element.classList.remove("show"), 2800);
  }

  function makeIdempotencyKey() {
    return "gss-" + Date.now().toString(36) + "-" +
      Math.random().toString(36).slice(2, 11);
  }

  async function api(path, options = {}) {
    const method = String(options.method || "GET").toUpperCase();
    const cacheable = method === "GET" &&
      (/^\/products(?:\?|$)/.test(path) || path === "/history");
    const cacheKey = method + ":" + path;
    const bypassCache = options.cache === "no-store";
    const cached = cacheable && !bypassCache ? readCache.get(cacheKey) : null;
    const cacheTtl = path === "/history" ? 4000 : READ_CACHE_TTL;
    if (cached && Date.now() - cached.time < cacheTtl) {
      return cached.value;
    }
    if (method !== "GET") {
      readCache.delete("GET:/history");
      for (const key of readCache.keys()) {
        if (key.startsWith("GET:/products")) readCache.delete(key);
      }
    }
    const headers = {
      Accept: "application/json",
      ...(options.headers || {})
    };

    const initData = tg?.initData || "";
    if (initData) headers["X-Telegram-Init-Data"] = initData;
    if (options.body) headers["Content-Type"] = "application/json";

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
        payload.error || "Подпишитесь на обязательный канал @GoldStarUz_News."
      );
      error.subscription = true;
      throw error;
    }

    if (!response.ok || payload.ok === false) {
      const rawMessage = payload.error || payload.message || "";
      const technicalMessage = /tolovapi|paystars|traceback|exception|stack\s*trace|sqlstate|postgres|sqlite|database error|invalid expires_at|request failed|internal server error|\bhttp\s*\d{3}\b|\b\w+error\b/i.test(String(rawMessage));
      const failure = new Error(
        technicalMessage || !rawMessage
          ? "Не удалось выполнить действие. Попробуйте позже или обратитесь в поддержку."
          : String(rawMessage)
      );
      failure.status = response.status;
      failure.payload = payload;
      throw failure;
    }

    const result = payload.data ?? payload;
    if (cacheable && !bypassCache) readCache.set(cacheKey, { time: Date.now(), value: result });
    return result;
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
    ].filter(Boolean).join(" ") || user.name || t("Пользователь");

    const firstName = name.split(" ")[0];
    if ($("#profileTopName")) $("#profileTopName").textContent = name;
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

    if ($("#balanceValue")) $("#balanceValue").textContent = balance;
    if ($("#profileName")) $("#profileName").textContent = name;

    const telegramUser = tg?.initDataUnsafe?.user || {};
    const telegramId = telegramUser.id || user.telegram_id || user.id || "—";
    const username = telegramUser.username ||
      user.username ||
      user.telegram_username ||
      "";

    const topTelegramId = telegramUser.id || user.telegram_id || user.id || "—";
    const topUsername = telegramUser.username || user.username || user.telegram_username || "";
    if ($("#profileTopId")) $("#profileTopId").textContent = String(topTelegramId);
    if ($("#profileTopUsername")) $("#profileTopUsername").textContent = topUsername
      ? "@" + String(topUsername).replace(/^@/, "")
      : t("Не указано");
    const fallbackInitial = (name[0] || "U").toUpperCase();
    const topAvatar = $("#profileTopAvatar");
    if (topAvatar) {
      topAvatar.replaceChildren();
      topAvatar.textContent = fallbackInitial;
      topAvatar.classList.remove("has-photo");
      topAvatar.dataset.fallbackInitial = fallbackInitial;
    }

    const headerName = $("#headerUserName");
    const headerAvatar = $("#headerAvatar");
    const headerNameValue = [
      telegramUser.first_name || user.first_name,
      telegramUser.last_name || user.last_name
    ].filter(Boolean).join(" ") || user.name || "";
    if (headerName && headerNameValue) {
      headerName.textContent = headerNameValue;
    }

    if (headerAvatar && headerNameValue) {
      headerAvatar.replaceChildren();
      headerAvatar.textContent = (headerNameValue[0] || "G").toUpperCase();
      headerAvatar.classList.remove("has-photo");
      headerAvatar.dataset.fallbackInitial = (headerNameValue[0] || "G").toUpperCase();
    }

    if ($("#profileTelegramId")) {
      $("#profileTelegramId").textContent = String(telegramId);
    }

    if ($("#profileAvatar")) {
      const avatar = $("#profileAvatar");
      avatar.replaceChildren();
      avatar.textContent = fallbackInitial;
      avatar.classList.remove("has-photo");
      avatar.dataset.fallbackInitial = fallbackInitial;
    }

    const profileHandle = $("#profileHandle");
    if (profileHandle) {
      profileHandle.textContent = username
        ? "@" + String(username).replace(/^@/, "")
        : t("Не указано");
    }
    if (profileAvatarObjectUrl) {
      applyProfileAvatar(profileAvatarObjectUrl);
    }
    renderCashback();

    if ($("#profileBalance")) {
      $("#profileBalance").textContent = balance + " " + t("сум");
    }

    if ($("#ordersCount")) $("#ordersCount").textContent = String(orders);

    if ($("#profileBonuses")) {
      $("#profileBonuses").textContent = money(bonuses) + " " + t("сум");
    }

    const adminButton = $("#openAdminButton");
    if (adminButton) {
      const isAdmin = Boolean(state.profile.is_admin);
      adminButton.style.display = isAdmin ? "flex" : "none";
      adminButton.classList.toggle("hidden", !isAdmin);
    }


    const subtitle = $(".brand-subtitle");
    if (subtitle) {
      subtitle.textContent = t("Добро пожаловать в Gold Star") + ", " + firstName;
    }
  }

  function renderCashback() {
    const total = Math.max(0, Number(state.profile?.stats?.total_topups_uzs || 0));
    const cashbackThresholds = [
      0, 200000, 600000, 1200000, 2000000,
      3000000, 4200000, 5600000, 7200000, 9000000,
      11000000, 13200000, 15600000, 18200000, 21000000
    ];
    let rate = 1;
    for (let index = 0; index < cashbackThresholds.length; index += 1) {
      if (total >= cashbackThresholds[index]) rate = index + 1;
      else break;
    }
    const currentFloor = cashbackThresholds[rate - 1];
    const next = rate < 15
      ? { min: cashbackThresholds[rate], rate: rate + 1 }
      : null;
    const progress = next
      ? Math.max(0, Math.min(100, ((total - currentFloor) / (next.min - currentFloor)) * 100))
      : 100;
    if ($("#homeCashbackLabel")) $("#homeCashbackLabel").textContent = t("Кешбэк");
    if ($("#homeCashbackRate")) $("#homeCashbackRate").textContent = rate + "%";
    if ($("#cashbackRate")) $("#cashbackRate").textContent = rate + "%";
    if ($("#cashbackCurrentRate")) $("#cashbackCurrentRate").textContent = rate + "%";
    if ($("#cashbackPerPurchase")) $("#cashbackPerPurchase").textContent = t("с каждого пополнения");
    if ($("#cashbackNextText")) {
      $("#cashbackNextText").textContent = next
        ? t("До") + " " + next.rate + "% " + t("ещё") + " " + money(Math.max(0, next.min - total)) + " " + t("сум")
        : t("Максимальный уровень кешбэка");
    }
    if ($("#cashbackTotalText")) {
      $("#cashbackTotalText").textContent = t("Всего пополнений") + ": " + money(total) + " " + t("сум");
    }
    const progressBar = $("#cashbackProgressFill")?.parentElement;
    if (progressBar) progressBar.setAttribute("aria-valuenow", String(Math.round(progress)));
    if ($("#cashbackProgressFill")) $("#cashbackProgressFill").style.width = progress + "%";
    const levelsContainer = $("#cashbackLevels");
    if (levelsContainer) {
      levelsContainer.innerHTML = cashbackThresholds.map((threshold, index) => {
        const level = index + 1;
        const status = level === rate ? t("Активен") : level < rate ? t("Пройден") : t("Следующий");
        const thresholdText = level === 1 ? t("Старт") : money(threshold) + " " + t("сум");
        return '<div class="cashback-level' + (level === rate ? " active" : "") + '"><b>' + level + '%</b><small>' + thresholdText + '</small><em>' + status + '</em></div>';
      }).join("");
    }
  }


  let weekCountdownInterval = null;
  window.addEventListener("resize", syncTopCardHeights, { passive: true });

  function updateWeekCountdown() {
    const target = $("#weekCountdown");
    if (!target) return;
    const now = new Date();
    const daysUntilMonday = (8 - now.getDay()) % 7 || 7;
    const end = new Date(now);
    end.setDate(now.getDate() + daysUntilMonday);
    end.setHours(0, 0, 0, 0);
    const remaining = Math.max(0, end.getTime() - now.getTime());
    const totalSeconds = Math.floor(remaining / 1000);
    const days = Math.floor(totalSeconds / 86400);
    const hours = Math.floor((totalSeconds % 86400) / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    target.textContent = days + " дн. " +
      String(hours).padStart(2, "0") + ":" +
      String(minutes).padStart(2, "0") + ":" +
      String(seconds).padStart(2, "0");
  }

  async function loadRating() {
    const board = $("#ratingBoard");
    if (!board) return;
    board.innerHTML = '<div class="empty-state">' + escapeHTML(t("Загрузка рейтинга...")) + '</div>';
    try {
      const result = await api("/rating", { cache: "no-store" });
      const items = Array.isArray(result?.items) ? result.items : [];
      if (!items.length) {
        board.innerHTML = '<div class="rating-empty">' +
          escapeHTML(t("Пока нет завершённых покупок на этой неделе. Стань первым в рейтинге!")) +
          '</div>';
      } else {
        board.innerHTML = items.map(item => {
          const rank = Number(item.rank) || 0;
          const medal = rank === 1 ? "🥇" : rank === 2 ? "🥈" : rank === 3 ? "🥉" : String(rank);
          const name = escapeHTML(item.is_me ? t("Вы") : (item.name || t("Пользователь")));
          const total = money(Number(item.total_uzs) || 0) + " " + t("сум");
          const count = Number(item.completed_topups) || 0;
          return '<div class="rating-row' + (item.is_me ? ' is-me' : '') + (rank <= 3 ? ' is-podium' : '') + '">' +
            '<span class="rating-rank">' + medal + '</span>' +
            '<span class="rating-person"><strong>' + name + '</strong><small>' + count + ' ' + escapeHTML(t("успешных пополнений")) + '</small></span>' +
            '<span class="rating-total">' + escapeHTML(total) + '</span></div>';
        }).join("");
      }
      const preview = $("#ratingPosition");
      if (preview) preview.textContent = result?.my_rank ? t("Ваш рейтинг: —").replace("—", "#" + Number(result.my_rank)) : t("Ваш рейтинг: —");
      const me = $("#ratingMe");
      if (me) me.remove();
      if (result?.my_rank) {
        board.insertAdjacentHTML("beforeend",
          '<div class="rating-me-card" id="ratingMe">' +
          escapeHTML(t("Ваше место")) + ': <strong>#' + Number(result.my_rank) + '</strong> · ' +
          escapeHTML(money(Number(result.my_total_uzs) || 0) + " " + t("сум")) +
          '</div>');
      } else {
        board.insertAdjacentHTML("beforeend",
          '<div class="rating-me-card" id="ratingMe">' +
          escapeHTML(t("Вы пока не попали в рейтинг. Совершите успешную покупку на этой неделе.")) +
          '</div>');
      }
    } catch (error) {
      board.innerHTML = '<div class="rating-empty">' +
        escapeHTML(error.message || t("Не удалось загрузить рейтинг. Попробуйте позже.")) +
        '</div>';
      if (error.subscription) showSubscriptionNotice();
    }
  }

  function syncTopCardHeights() {
    const balanceCard = $("#mainBalanceCard");
    if (!balanceCard || balanceCard.getClientRects().length === 0) return;
    const height = Math.round(balanceCard.getBoundingClientRect().height);
    if (height <= 0) return;
    document.documentElement.style.setProperty("--goldstar-top-card-height", height + "px");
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

    if (!pages.includes(pageId)) pageId = "shopSection";

    // Measure the home balance card before hiding its page. Once hidden,
    // getBoundingClientRect() returns zero and the bonus cards keep their fallback size.
    syncTopCardHeights();

    pages.forEach(id => {
      const element = $("#" + id);
      if (element) element.classList.toggle("hidden", id !== pageId);
    });

    // Refresh the Telegram avatar whenever the profile page is opened.
    if (pageId === "profileSection") {
      loadTelegramProfileAvatar();
    }

    $$(".nav-item").forEach(button => {
      const target = button.dataset.page;
      const active = pageId === "historySection"
        ? target === "profileSection"
        : target === pageId;
      button.classList.toggle("active", active);
    });

    const activeNavIndex = $$(".nav-item").findIndex(button => button.classList.contains("active"));
    const bottomNav = $(".bottom-nav");
    if (bottomNav && activeNavIndex >= 0) {
      bottomNav.style.setProperty("--nav-index", String(activeNavIndex));
    }

    if (pageId === "historySection") loadHistory();
    if (pageId === "bonusesSection") updateReferralLinkField();
    if (pageId === "ratingSection") {
      updateWeekCountdown();
      loadRating();
      if (!weekCountdownInterval) weekCountdownInterval = setInterval(updateWeekCountdown, 1000);
    }
  }

  function openModal(title, html) {
    stopAutoSession();
    const modal = $("#modal");
    const content = $("#modalContent");
    if (!modal || !content) return;

    content.innerHTML = `<h3>${escapeHTML(title)}</h3>${html}`;
    modal.classList.remove("hidden");
    document.body.style.overflow = "hidden";
  }

  function closeModal() {
    stopAutoSession();
    $("#modal")?.classList.add("hidden");
    document.body.style.overflow = "";
  }

  function scrollToCatalog() {
    requestAnimationFrame(() => {
      const target = $("#catalogTitle") || $("#products") || $("#catalogSection");
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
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

    openModal(t(info.title), `
      <div class="benefit-sheet">
        <div class="benefit-hero">
          <div class="benefit-hero-orbit"></div>
          <div class="benefit-hero-symbol">${info.hero}</div>
          <div class="benefit-hero-label">${info.heroLabel}</div>
        </div>
        <p class="benefit-subtitle">${escapeHTML(t(info.subtitle))}</p>
        <div class="benefit-list">${benefits}</div>
        <button class="primary-button benefit-cta" id="benefitChoose">
          ${escapeHTML(t(info.button))}
        </button>
      </div>
    `);

    $("#benefitChoose")?.addEventListener("click", () => {
      closeModal();
      openCategory(state.category);
    });
  }

  function applyProfileAvatar(imageUrl) {
    ["#profileTopAvatar", "#headerAvatar", "#profileAvatar"].forEach(selector => {
      const element = $(selector);
      if (!element) return;
      const image = document.createElement("img");
      image.src = imageUrl;
      image.alt = "Фото профиля Telegram";
      image.decoding = "async";
      image.addEventListener("error", () => {
        // Ignore errors from an image that has already been replaced.
        if (element.querySelector("img") !== image) return;
        element.replaceChildren();
        element.textContent = element.dataset.fallbackInitial || "U";
        element.classList.remove("has-photo");
        element.dataset.avatarLoadedUrl = "";
      }, { once: true });
      element.replaceChildren(image);
      element.classList.add("has-photo");
      element.dataset.avatarLoadedUrl = imageUrl;
    });
  }

  async function loadTelegramProfileAvatar() {
    const initData = tg?.initData || "";
    if (!initData) return;

    const requestId = ++profileAvatarRequestId;
    try {
      // Bypass browser and intermediary caches so profile visits get Telegram's latest photo.
      const response = await fetch(API + "/me/avatar?refresh=" + Date.now(), {
        method: "GET",
        cache: "no-store",
        headers: {
          Accept: "image/*",
          "Cache-Control": "no-cache",
          "X-Telegram-Init-Data": initData
        }
      });
      if (!response.ok) return;

      const blob = await response.blob();
      if (!blob.type.startsWith("image/")) return;
      const imageUrl = URL.createObjectURL(blob);

      if (requestId !== profileAvatarRequestId) {
        URL.revokeObjectURL(imageUrl);
        return;
      }

      if (profileAvatarObjectUrl) {
        URL.revokeObjectURL(profileAvatarObjectUrl);
      }
      profileAvatarObjectUrl = imageUrl;
      applyProfileAvatar(imageUrl);
    } catch (error) {
      console.warn("Не удалось загрузить фото профиля Telegram:", error);
    }
  }

  async function loadProfile() {
    state.profile = await api("/me");
    renderProfile();
    if (Array.isArray(state.products) && state.products.length) renderProducts();
    loadTelegramProfileAvatar();
    refreshPendingAutoTopup().catch(() => {});
  }

  async function refreshPendingAutoTopup() {
    const button = $("#atpHomePending");
    if (!button) return;
    try {
      const cfg = await api("/auto-topups/config");
      autoState.config = cfg;
      const active = cfg.active && ["pending", "creating"].includes(String(cfg.active.status || "").toLowerCase()) ? cfg.active : null;
      autoState.pending = active;
      button.classList.toggle("hidden", !active);
      if (active) {
        const label = $("#atpHomePendingAmount");
        if (label) label.textContent = `${money(Number(active.amount_uzs || 0))} сум · заявка #${active.id}`;
      }
    } catch (_) {}
  }

  function productId(product) {
    return product?.id ?? product?.product_id ?? product?.uuid;
  }

  function productTitle(product) {
    return product?.title ?? product?.name ?? t("Товар");
  }

  function productPrice(product) {
    return product?.price_uzs ?? product?.price ?? product?.price_sum ?? null;
  }

  function nextPurchaseDiscountPercent() {
    const count = Math.max(0, Number(state.profile?.stats?.successful_purchases ?? 0) || 0);
    return count < 3 ? [5, 3, 2][count] : 0;
  }

  function applyPurchaseDiscount(price, percent = nextPurchaseDiscountPercent()) {
    const amount = Number(price);
    if (!Number.isFinite(amount) || amount <= 0 || percent <= 0) return Math.round(amount);
    return Math.max(1, amount - Math.floor(amount * percent / 100));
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

    const title = String(productTitle(product) || "");
    const match = title.match(/\b([0-9][0-9\s]*)\s*(?:telegram\s*)?stars?\b/i);
    if (match) return Number(match[1].replace(/\s/g, ""));
    return "";
  }

  function getProductVisual(product) {
    const category = String(state.category || "").toLowerCase();
    if (category === "stars") return "⭐";
    if (category === "premium") return "💎";
    const sku = String(product?.sku || "").toLowerCase();
    const title = String(productTitle(product) || "").toLowerCase();
    const value = `${sku} ${title}`;
    if (/heart|серд|юрак/.test(value)) return "❤️";
    if (/teddy|мишка|айиқ/.test(value)) return "🧸";
    if (/rose|роза|гул/.test(value)) return "🌹";
    if (/cake|торт/.test(value)) return "🎂";
    if (/bouquet|букет/.test(value)) return "💐";
    if (/rocket|ракета/.test(value)) return "🚀";
    if (/champagne|шампан/.test(value)) return "🍾";
    if (/trophy|кубок/.test(value)) return "🏆";
    if (/ring|кольцо/.test(value)) return "💍";
    if (/diamond|алмаз/.test(value)) return "💎";
    return "🎁";
  }

  function giftAnimationPath(product) {
    const sku = String(product?.sku || "").toLowerCase();
    const title = String(productTitle(product) || "").toLowerCase();
    const value = `${sku} ${title}`;
    const giftStickers = [
      [/gift_heart|heart|серд/, "gift_5170145012310081615.json"],
      [/gift_teddy|teddy|мишка/, "gift_5170233102089322756.json"],
      [/gift_gift|(^|\s)gift($|\s)|подар/, "gift_5170250947678437525.json"],
      [/gift_rose|rose|роза/, "gift_5168103777563050263.json"],
      [/gift_cake|cake|торт/, "gift_5170144170496491616.json"],
      [/gift_bouquet|bouquet|букет/, "gift_5170314324215857265.json"],
      [/gift_rocket|rocket|ракета/, "gift_5170564780938756245.json"],
      [/gift_champagne|champagne|шампан/, "gift_6028601630662853006.tgs"],
      [/gift_trophy|trophy|кубок/, "gift_5168043875654172773.tgs"],
      [/gift_ring|ring|кольцо/, "gift_5170690322832818290.json"],
      [/gift_diamond|diamond|алмаз/, "gift_5170521118301225164.json"]
    ];
    for (const [pattern, file] of giftStickers) {
      if (pattern.test(value)) return `/static/gifts/${file}`;
    }
    const raw = String(product?.animation_path || product?.animation_url || "").trim();
    return /^\/static\/gifts\/[A-Za-z0-9_.-]+\.(?:tgs|json)$/i.test(raw) ? raw : "";
  }

  function productDetailAnimationPath(product) {
    const category = String(state.category || "").toLowerCase();
    if (category === "stars") return "/static/AnimatedSticker.tgs";
    if (category === "premium") {
      const title = String(productTitle(product) || "");
      const duration = title.match(/(?:^|\D)(3|6|12)\s*(?:месяц|month)/i)?.[1] || "3";
      return ({ "3": "/static/premium.tgs", "6": "/static/premium2.tgs", "12": "/static/premium3.tgs" })[duration];
    }
    return giftAnimationPath(product);
  }

  function renderCustomStarsCatalog(container) {
    if (!container || state.category !== "stars") return;

    const MIN_STARS = 50;
    const MAX_STARS = 10000;
    const CATALOG_ID = "customStarsCatalog";

    const parseQuantity = value => {
      if (value === null || value === undefined || typeof value === "boolean") return null;
      const raw = String(value).trim();
      if (!/^[0-9]+$/.test(raw)) return null;
      const num = Number(raw);
      return Number.isSafeInteger(num) && num >= MIN_STARS && num <= MAX_STARS ? num : null;
    };

    const readInputQuantity = inputEl => {
      const { valueAsNumber, value } = inputEl;
      if (Number.isInteger(valueAsNumber) && Number.isSafeInteger(valueAsNumber)) {
        return valueAsNumber >= MIN_STARS && valueAsNumber <= MAX_STARS ? valueAsNumber : null;
      }
      return parseQuantity(value);
    };

    const renderCheckoutModal = quantity => {
      const product = (Array.isArray(state.products) ? state.products : [])
        .find(item => productId(item) != null);
      if (!product) {
        toast(t("Каталог Stars временно недоступен. Обновите страницу."));
        return;
      }
      // Reuse the normal product checkout. The exact custom quantity is sent
      // to /paystars/verify and is validated again by the backend.
      openProduct(product, String(quantity));
    };

    container.querySelector(`#${CATALOG_ID}`)?.remove();
    container.insertAdjacentHTML("beforeend", `
      <div class="custom-stars-catalog" id="${CATALOG_ID}">
        <div class="custom-stars-title">${escapeHTML(t("Другое количество Stars"))}</div>
        <label for="customStarsCatalogQuantity">${escapeHTML(t("Количество"))}</label>
        <input id="customStarsCatalogQuantity" type="number" inputmode="numeric" min="${MIN_STARS}" max="${MAX_STARS}" step="1" autocomplete="off" placeholder="${escapeHTML(t("Например, 75"))}">
        <p class="custom-stars-hint">${escapeHTML(t("От 50 до 10 000 Stars"))}</p>
        <p class="custom-stars-selected" id="customStarsSelected" aria-live="polite"></p>
        <button class="primary-button custom-stars-continue" id="customStarsCatalogContinue" type="button" disabled>${escapeHTML(t("Продолжить"))}</button>
      </div>`);

    const root = container.querySelector(`#${CATALOG_ID}`);
    const input = root?.querySelector("#customStarsCatalogQuantity");
    const preview = root?.querySelector("#customStarsSelected");
    const continueButton = root?.querySelector("#customStarsCatalogContinue");
    if (!input || !preview || !continueButton) return;

    const syncState = () => {
      const raw = String(input.value ?? "").trim();
      const quantity = raw ? readInputQuantity(input) : null;
      state.customStarsQty = quantity;
      preview.textContent = !raw ? "" : quantity === null
        ? t("Введите целое количество от 50 до 10 000 Stars")
        : `${t("Выбрано")}: ${quantity.toLocaleString("ru-RU")} Stars`;
      continueButton.disabled = quantity === null;
    };

    const savedQuantity = parseQuantity(state.customStarsQty);
    input.value = savedQuantity !== null ? String(savedQuantity) : "";
    input.addEventListener("input", syncState);
    input.addEventListener("change", syncState);
    continueButton.addEventListener("click", event => {
      event.preventDefault();
      event.stopPropagation();
      const quantity = readInputQuantity(input);
      if (quantity === null) {
        toast(t("Укажите целое количество от 50 до 10 000 Stars."));
        input.focus();
        return;
      }
      state.customStarsQty = quantity;
      renderCheckoutModal(quantity);
    });
    syncState();
  }

  function renderCatalogPrice(rawPrice, originalPrice) {
    const price = Number(rawPrice);
    if (!Number.isFinite(price) || price <= 0) {
      return escapeHTML(t("Цена уточняется"));
    }
    const current = `<span class="stars-product-price-current">${escapeHTML(money(price))} сум</span>`;
    const original = Number(originalPrice);
    if (!Number.isFinite(original) || original <= 0) return current;
    return `<span class="stars-product-price-old">${escapeHTML(money(original))} сум</span><span class="stars-product-price-current">${escapeHTML(money(price))} сум</span>`;
  }

  function renderProducts() {
    const container = $("#products");
    if (!container) return;

    const visibleProducts = Array.isArray(state.products) ? state.products : [];
    container.classList.remove("products-category-stars", "products-category-gifts", "products-category-premium");
    container.classList.add(`products-category-${state.category}`);

    if (!visibleProducts.length) {
      container.innerHTML = `<div class="empty-state">${escapeHTML(t("В этой категории пока нет товаров."))}</div>`;
      return;
    }

    const cards = visibleProducts.map((product, index) => {
      const title = String(productTitle(product) || t("Товар"));
      const rawPrice = Number(productPrice(product));
      const discountPercent = nextPurchaseDiscountPercent();
      const discountedPrice = applyPurchaseDiscount(rawPrice, discountPercent);
      const originalPrice = state.category === "stars"
        ? Number(product?.original_price_uzs)
        : rawPrice;
      const price = renderCatalogPrice(discountedPrice, discountPercent > 0 ? originalPrice : (state.category === "stars" ? originalPrice : null));
      const quantity = productQuantity(product);
      const visual = getProductVisual(product);
      const image = String(product?.image_url || product?.image || product?.photo_url || product?.sticker_url || "").trim();
      const imageMarkup = /^https?:\/\//i.test(image)
        ? `<img src="${escapeHTML(image)}" alt="" loading="lazy" style="width:38px;height:38px;object-fit:contain">`
        : escapeHTML(visual);
      const animationPath = giftAnimationPath(product);
      const popular = Boolean(product?.popular || product?.is_popular || product?.featured);

      if (state.category === "stars") {
        return `<button type="button" class="product-card stars-product-row" data-product-index="${index}">
          <span class="stars-product-icon" aria-hidden="true">${imageMarkup}</span>
          <span class="stars-product-info"><span class="stars-product-quantity">${escapeHTML(String(quantity || title))}${popular ? `<span class="product-popular-label">${escapeHTML(t("Популярное"))}</span>` : ""}</span></span>
          <span class="stars-product-price">${price}</span>
        </button>`;
      }

      if (state.category === "premium") {
      const duration = title.match(/(?:^|\D)(3|6|12)\s*(?:месяц|month)/i)?.[1] || "3";
        return `<button type="button" class="product-card premium-product-row" data-product-index="${index}">
          <span class="premium-product-icon" aria-hidden="true">${escapeHTML(visual)}</span>
          <span class="premium-product-info"><span class="premium-product-name">${escapeHTML(title)}${popular ? `<span class="premium-best-label">${escapeHTML(t("Выгодно"))}</span>` : ""}</span><span class="premium-product-duration">${escapeHTML(duration)}</span></span>
          <span class="premium-product-price">${price}</span>
        </button>`;
      }

      return `<button type="button" class="product-card gift-product-card" data-product-index="${index}">
        ${animationPath
          ? `<span class="gift-product-art tgs-sticker" data-gift-animation="${escapeAttr(animationPath)}" aria-label="${escapeAttr(title)}"></span>`
          : `<span class="gift-product-art" aria-hidden="true">${imageMarkup}</span>`}
        <span class="gift-product-name">${escapeHTML(title)}</span>
        <span class="gift-product-price">${price}</span>
      </button>`;
    }).join("");

    container.innerHTML = cards;
    if (state.category === "stars") renderCustomStarsCatalog(container);
    $$(".product-card", container).forEach(button => {
      button.addEventListener("click", () => {
        const product = visibleProducts[Number(button.dataset.productIndex)];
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
      const query = "?category=" + encodeURIComponent(state.category);
      const data = await api("/products" + query, { cache: "no-store" });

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

      if (error.subscription) showSubscriptionNotice();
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
    if (title) title.textContent = t(CATEGORY_TITLES[category]);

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
    openModal(t("Требуется подписка"), `
      <p>
        ${escapeHTML(t("Для использования Gold Star подпишитесь на канал"))}
        <b>@GoldStarUz_News</b>,
        ${escapeHTML(t("затем откройте приложение снова."))}
      </p>
      <button class="primary-button" id="openChannelButton">
        ${escapeHTML(t("Открыть канал"))}
      </button>
    `);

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
    const username = tgUser.username ||
      profileUser.username ||
      profileUser.telegram_username ||
      "";
    return username ? "@" + String(username).replace(/^@/, "") : "";
  }

  async function beginPayStarsPurchase(product, recipient, button, customQuantity, preverified = null) {
    const productIdValue = productId(product);
    button.disabled = true;
    button.textContent = "Проверяем получателя...";
    try {
      const checked = preverified || await api("/paystars/verify", {
        method: "POST",
        body: JSON.stringify({ product_id: productIdValue, recipient, ...(customQuantity ? { custom_quantity: customQuantity } : {}) })
      });
      const price = Number(checked.price_uzs);
      if (!Number.isSafeInteger(price) || price <= 0) {
        throw new Error("Не удалось рассчитать цену заказа.");
      }
      const balance = getBalance(state.profile || {});
      const bonusBalance = Math.max(0, Number(state.profile?.wallet?.bonus_uzs ?? state.profile?.bonus_uzs ?? 0) || 0);
      const bonusEligible = product.bonus_eligible === undefined || Number(product.bonus_eligible) === 1;
      const bonusToUse = bonusEligible ? Math.min(bonusBalance, Math.floor(price / 2)) : 0;
      const mainBalanceRequired = price - bonusToUse;
      const photo = /^https:\/\//i.test(String(checked.photo_url || ""))
        ? `<img src="${escapeHTML(checked.photo_url)}" alt="" style="width:64px;height:64px;border-radius:50%;object-fit:cover">`
        : `<div style="width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:rgba(155,85,255,.18);font-size:26px">${escapeHTML((checked.nickname || "T").slice(0,1).toUpperCase())}</div>`;
      const description = checked.kind === "stars"
        ? `${Number(checked.quantity).toLocaleString("ru-RU")} Telegram Stars`
        : `Telegram Premium · ${checked.months} мес.`;
      openModal("Подтверждение заказа", `
        <div style="display:flex;align-items:center;gap:14px;margin:14px 0 18px">
          ${photo}
          <div style="min-width:0">
            <b style="display:block;overflow-wrap:anywhere">${escapeHTML(checked.nickname || "Telegram пользователь")}</b>
            <span style="opacity:.78">@${escapeHTML(checked.username)}</span>
          </div>
        </div>
        <div class="purchase-receipt">
          <p>Товар: <b>${escapeHTML(description)}</b></p>
          <p>Стоимость заказа: <b>${money(price)} сум</b></p>
          ${bonusToUse > 0 ? `<p>Оплата бонусами: <b>${money(bonusToUse)} сум</b></p>` : ""}
          <p>С основного баланса: <b>${money(mainBalanceRequired)} сум</b></p>
          <p>Статус Premium: <b>${checked.premium_active ? "активен" : "не активен"}</b></p>
<p>Ваш баланс: <b>${money(balance)} сум</b></p>
          ${balance < mainBalanceRequired ? `<p style="color:#ff8b8b">Не хватает: <b>${money(mainBalanceRequired-balance)} сум</b></p>` : ""}
        </div>
        ${balance < mainBalanceRequired ? `<button class="primary-button" id="paystarsTopup" type="button">Пополнить баланс</button>` : `<button class="primary-button" id="paystarsConfirm" type="button">Подтвердить и купить</button>`}
        <button class="paystars-cancel-button" id="paystarsCancel" type="button">Закрыть</button>
      `);
      $("#paystarsCancel")?.addEventListener("click", closeModal);
      $("#paystarsTopup")?.addEventListener("click", () => { closeModal(); openTopup(); });
      $("#paystarsConfirm")?.addEventListener("click", async event => { const confirmButton = event.currentTarget;
        confirmButton.disabled = true;
confirmButton.textContent = "Отправляем заказ...";
        try {
          let result = await api("/paystars/confirm", {
            method: "POST",
            body: JSON.stringify({ verification_id: checked.verification_id })
          });
          const paymentInfo = result;
          const localOrderId = result.order_id;
          if (localOrderId != null && result.status !== "delivered") {
            for (let attempt = 0; attempt < 3; attempt++) {
              const waitSeconds = Math.max(1, Math.min(10, Number(result.retry_after_seconds) || 2));
              await new Promise(resolve => setTimeout(resolve, waitSeconds * 1000));
              try {
                result = await api(`/paystars/orders/${encodeURIComponent(localOrderId)}/sync`);
              } catch (_) {
                break;
              }
              if (["delivered", "completed", "failed", "refunded"].includes(String(result.status || "").toLowerCase())) break;
            }
          }
          await loadProfile().catch(() => {});
          const status = String(result.status || "processing").toLowerCase();
          const label = status === "delivered" || status === "completed"
            ? "Доставлен"
            : status === "failed" || status === "refunded"
              ? "Не выполнен — средства возвращены"
              : "В процессе обработки";
          closeModal();
          openModal("Заказ Gold Star", `
            <div class="purchase-success">
              <h4>${escapeHTML(description)}</h4>
              <div class="purchase-receipt">
                <p>Получатель: <b>@${escapeHTML(checked.username)}</b></p>
                <p>Стоимость заказа: <b>${money(price)} сум</b></p>
                <p>С основного баланса: <b>${money(Number(paymentInfo.balance_used_uzs ?? result.balance_used_uzs ?? price))} сум</b></p>
                <p>Оплачено бонусами: <b>${money(Number(paymentInfo.bonus_used_uzs ?? result.bonus_used_uzs ?? 0))} сум</b></p>
                <p>Номер заказа: <b>${escapeHTML(localOrderId ?? "—")}</b></p>
                <p>Статус: <b id="paystarsStatusLabel">${escapeHTML(label)}</b></p>
                <p id="paystarsTxidRow" ${result.txid ? "" : "class=\"hidden\""}>TxID: <b id="paystarsTxid" style="overflow-wrap:anywhere">${escapeHTML(result.txid || "")}</b></p>
              </div>
              <p class="purchase-status">${status === "delivered" || status === "completed" ? "Stars доставлены получателю." : status === "failed" || status === "refunded" ? "Заказ не выполнен. Возврат средств обработан." : "Заказ принят. Проверяйте статус ниже."}</p>
              ${status === "processing" || status === "pending" ? `<button class="secondary-button" id="paystarsRefresh" type="button">Проверить статус</button>` : ""}
              <button class="primary-button" id="paystarsDone" type="button">Готово</button>
            </div>
          `);
          $("#paystarsRefresh")?.addEventListener("click", async event => {
            const refreshButton = event.currentTarget;
            refreshButton.disabled = true;
            refreshButton.textContent = "Проверяем...";
            try {
              const latest = await api(`/paystars/orders/${encodeURIComponent(localOrderId)}/sync`);
              const latestStatus = String(latest.status || "processing").toLowerCase();
              const latestLabel = latestStatus === "delivered" || latestStatus === "completed"
                ? "Доставлен"
                : latestStatus === "failed" || latestStatus === "refunded"
                  ? "Не выполнен — средства возвращены"
                  : "В процессе обработки";
              const statusNode = $("#paystarsStatusLabel");
              if (statusNode) statusNode.textContent = latestLabel;
              if (latest.txid) {
                const txidRow = $("#paystarsTxidRow");
                const txidNode = $("#paystarsTxid");
                if (txidNode) txidNode.textContent = latest.txid;
                txidRow?.classList.remove("hidden");
              }
              if (["delivered", "completed", "failed", "refunded"].includes(latestStatus)) {
                refreshButton.remove();
                await loadProfile().catch(() => {});
              } else {
                refreshButton.disabled = false;
                refreshButton.textContent = "Проверить ещё раз";
              }
            } catch (refreshError) {
              refreshButton.disabled = false;
              refreshButton.textContent = "Повторить проверку";
              toast("Не удалось обновить статус заказа. Попробуйте позже.");
            }
          });
          $("#paystarsDone")?.addEventListener("click", closeModal);
        } catch (error) {
          const message = String(error?.message || "");
          toast(/недостаточно средств/i.test(message)
            ? "Недостаточно средств на балансе Gold Star."
            : "Не удалось оформить заказ. Попробуйте позже.");
          confirmButton.disabled = false;
          confirmButton.textContent = "Подтвердить и купить";
          if (error.subscription) showSubscriptionNotice();
        }
      });
    } catch (error) {
      toast(error.subscription ? "Требуется подписка на канал Gold Star." : "Не удалось проверить получателя или оформить заказ. Попробуйте позже.");
      if (error.subscription) showSubscriptionNotice();
    } finally {
      if (button && button.isConnected) {
        button.disabled = false;
        button.textContent = "Купить";
      }
    }
  }
  // Таблица цен для Stars с учётом наценки 20% и скидки 5%.
const STARS_PRICE_PER_UNIT = 217.4090295;
const STARS_MIN_QUANTITY = 50;
const STARS_MAX_QUANTITY = 10000;
const STARS_CUSTOM_PRICES = {};

const STARS_PRICE_TABLE = Object.freeze(
  Object.fromEntries(
    Array.from({ length: STARS_MAX_QUANTITY - STARS_MIN_QUANTITY + 1 }, (_, i) => {
      const qty = STARS_MIN_QUANTITY + i;
      return [qty, STARS_CUSTOM_PRICES[qty] ?? Math.round(qty * STARS_PRICE_PER_UNIT)];
    })
  )
);

function resolveStarsPrice(quantity, fallbackPrice) {
  const qty = Number(quantity);
  const catalogPrice = Number(fallbackPrice);
  if (Number.isFinite(catalogPrice) && catalogPrice > 0) {
    return catalogPrice;
  }
  if (Number.isInteger(qty) && qty >= STARS_MIN_QUANTITY && qty <= STARS_MAX_QUANTITY) {
    return STARS_PRICE_TABLE[qty];
  }
  return 0;
}

function escapeAttr(value) {
  return escapeHTML(String(value ?? ""));
}

function renderConfirmedRecipientCard({ name, username, photoUrl }) {
  const cleanUser = String(username || "").replace(/^@/, "").toLowerCase();
  const initial = (name || cleanUser || "U").trim().charAt(0).toUpperCase();
  const avatar = /^https:\/\//i.test(String(photoUrl || ""))
    ? `<img src="${escapeAttr(photoUrl)}" alt="" class="recipient-avatar" style="object-fit:cover">`
    : `<div class="recipient-avatar" aria-hidden="true">${escapeHTML(initial)}</div>`;
  return `
    <div class="recipient-confirmed-card" role="status" aria-live="polite">
      ${avatar}
      <div class="recipient-meta">
        <div class="recipient-name">${escapeHTML(name || "Пользователь")}</div>
        <div class="recipient-handle">@${escapeHTML(cleanUser)}</div>
        <span class="recipient-badge">Пользователь подтверждён</span>
      </div>
    </div>
  `;
}


function openGiftRecipientNotFoundModal(onUseId) {
  openModal("Упс, не нашли пользователя", `
    <div class="gift-recipient-help">
      <div class="gift-recipient-help__icon" aria-hidden="true">🔎</div>
      <p class="gift-recipient-help__intro">Попросите друга открыть бота Gold Star и нажать «Запустить» или отправить <code>/start</code>. После этого его профиль появится в Gold Star.</p>

      <section class="gift-recipient-help__panel gift-recipient-help__guide">
        <div class="gift-recipient-help__heading">
          <span class="gift-recipient-help__step-icon" aria-hidden="true">?</span>
          <div>
            <div class="gift-recipient-help__panel-title">Не знаете Telegram ID?</div>
            <p class="gift-recipient-help__panel-copy">Получить ID можно через специального бота:</p>
          </div>
        </div>
        <ol class="gift-recipient-help__steps">
          <li>Откройте <b>@userinfobot</b> и нажмите Start.</li>
          <li>Выберите нужного пользователя в разделе User Info.</li>
          <li>Скопируйте его ID и вернитесь сюда.</li>
        </ol>
        <a class="gift-recipient-help__userinfobot" href="https://t.me/userinfobot" target="_blank" rel="noopener noreferrer">Открыть @userinfobot <span aria-hidden="true">↗</span></a>
      </section>

      <section class="gift-recipient-help__panel gift-recipient-help__id-panel">
        <div class="gift-recipient-help__panel-title">Уже знаете Telegram ID?</div>
        <p class="gift-recipient-help__panel-copy">Вставьте числовой ID друга, чтобы продолжить.</p>
        <label class="gift-recipient-help__label" for="giftRecipientTelegramId">Telegram ID</label>
        <div class="gift-recipient-help__input-row">
          <input id="giftRecipientTelegramId" inputmode="numeric" pattern="[0-9]*" autocomplete="off" placeholder="Например, 123456789">
          <button type="button" id="pasteGiftRecipientId" class="gift-recipient-help__paste">Вставить</button>
        </div>
        <div id="giftRecipientIdError" class="gift-recipient-help__error" aria-live="polite"></div>
        <button type="button" class="primary-button gift-recipient-help__submit" id="useGiftRecipientId">Использовать ID</button>
      </section>
      <button type="button" class="secondary-button gift-recipient-help__close" id="recipientHelpClose">Закрыть</button>
    </div>
    <style>
      .gift-recipient-help{width:100%;max-width:100%;box-sizing:border-box;text-align:left}
      .gift-recipient-help__icon{display:grid;place-items:center;width:48px;height:48px;margin:0 auto 12px;border-radius:15px;background:rgba(155,85,255,.13);font-size:26px}
      .gift-recipient-help__intro{margin:0 0 14px;color:var(--muted,#b9b0c7);font-size:14px;line-height:1.5}
      .gift-recipient-help__panel{box-sizing:border-box;padding:14px;border:1px solid rgba(193,138,255,.17);border-radius:16px;background:linear-gradient(145deg,rgba(38,25,54,.78),rgba(22,15,34,.84))}
      .gift-recipient-help__panel-title{color:#f8f3ff;font-size:14px;font-weight:800;line-height:1.35}
      .gift-recipient-help__panel-copy{margin:4px 0 9px;color:var(--muted,#b9b0c7);font-size:12px;line-height:1.45}
      .gift-recipient-help__guide{margin-bottom:10px;border-color:rgba(244,198,94,.2)}
      .gift-recipient-help__heading{display:flex;align-items:center;gap:10px}
      .gift-recipient-help__step-icon{display:grid;place-items:center;flex:0 0 32px;width:32px;height:32px;border-radius:10px;background:rgba(244,198,94,.12);color:#ffe5a0;font-size:17px;font-weight:800}
      .gift-recipient-help__heading .gift-recipient-help__panel-copy{margin-bottom:0}
      .gift-recipient-help__steps{display:grid;gap:5px;margin:10px 0 12px;padding:0;list-style:none;counter-reset:gift-step}
      .gift-recipient-help__steps li{position:relative;padding-left:25px;color:#bdb1ca;font-size:12px;line-height:1.45;counter-increment:gift-step}
      .gift-recipient-help__steps li:before{content:counter(gift-step);position:absolute;left:0;top:0;display:grid;place-items:center;width:17px;height:17px;border-radius:6px;background:rgba(155,85,255,.2);color:#e3caff;font-size:10px;font-weight:800}
      .gift-recipient-help__steps b{color:#f5eaff}
      .gift-recipient-help__userinfobot{display:flex;align-items:center;justify-content:center;gap:7px;min-height:40px;padding:0 12px;border:1px solid rgba(244,198,94,.28);border-radius:11px;background:rgba(244,198,94,.09);color:#ffe5a0;text-decoration:none;font-size:12px;font-weight:800}
      .gift-recipient-help__label{display:block;margin:0 0 6px;color:#e8def2;font-size:11px;font-weight:700}
      .gift-recipient-help__input-row{display:flex;gap:7px;align-items:center}
      .gift-recipient-help__input-row input{flex:1 1 auto;min-width:0;width:0;height:46px;box-sizing:border-box;padding:0 11px;border:1px solid rgba(193,138,255,.24);border-radius:11px;background:rgba(10,7,19,.72);color:#fff;font:inherit;font-size:13px}
      .gift-recipient-help__input-row input::placeholder{color:rgba(225,211,239,.43);font-size:12px}
      .gift-recipient-help__input-row input:focus{outline:2px solid rgba(244,198,94,.42);outline-offset:1px}
      .gift-recipient-help__paste{flex:0 0 auto;min-width:78px;height:46px;padding:0 10px;border:1px solid rgba(244,198,94,.25);border-radius:11px;background:rgba(244,198,94,.1);color:#ffe5a0;font:inherit;font-size:12px;font-weight:700}
      .gift-recipient-help__error{min-height:15px;margin-top:5px;color:#ff9a9a;font-size:11px;line-height:1.35}
      .gift-recipient-help__submit{width:100%;min-height:44px;margin-top:5px;border-radius:12px;font-size:13px;font-weight:800}
      .gift-recipient-help__close{width:100%;min-height:38px;margin-top:9px;border-radius:11px;font-size:12px}
      @media(max-width:380px){.gift-recipient-help__panel{padding:12px}.gift-recipient-help__intro{font-size:13px}.gift-recipient-help__input-row{gap:6px}.gift-recipient-help__paste{min-width:70px;padding:0 7px}}
    </style>
  `);
  $("#recipientHelpClose")?.addEventListener("click", closeModal);
  const idInput = $("#giftRecipientTelegramId");
  const idError = $("#giftRecipientIdError");
  $("#pasteGiftRecipientId")?.addEventListener("click", async () => {
    const applyClipboardText = (value) => {
      const pastedId = String(value || "").trim();
      if (!pastedId) return false;
      idInput.value = pastedId;
      if (idError) idError.textContent = "";
      idInput.focus();
      return true;
    };
    const readBrowserClipboard = async () => {
      if (!navigator.clipboard?.readText) return false;
      try {
        return applyClipboardText(await navigator.clipboard.readText());
      } catch {
        return false;
      }
    };

    const webApp = window.Telegram?.WebApp;
    if (typeof webApp?.readTextFromClipboard === "function") {
      try {
        webApp.readTextFromClipboard(async (value) => {
          if (applyClipboardText(value)) return;
          if (await readBrowserClipboard()) return;
          idInput?.focus();
          if (idError) idError.textContent = "Не удалось прочитать буфер. Скопируйте ID, затем нажмите и удерживайте поле и выберите «Вставить».";
        });
        return;
      } catch {
        // Continue with the browser clipboard fallback.
      }
    }

    if (await readBrowserClipboard()) return;
    idInput?.focus();
    if (idError) idError.textContent = "Не удалось прочитать буфер. Скопируйте ID, затем нажмите и удерживайте поле и выберите «Вставить».";
  });
  $("#useGiftRecipientId")?.addEventListener("click", () => {
    const telegramId = String(idInput?.value || "").trim();
    if (!/^\d{5,20}$/.test(telegramId) || /^0+$/.test(telegramId)) {
      if (idError) idError.textContent = "Введите корректный числовой Telegram ID.";
      idInput?.focus();
      return;
    }
    closeModal();
    onUseId(telegramId);
  });
  idInput?.addEventListener("input", () => {
    if (idError) idError.textContent = "";
  });
}

function openProduct(product, initialCustomQuantity = "", initialRecipientId = "") {
  const isStars = state.category === "stars";
  const isCustom = isStars && Number(initialCustomQuantity) > 0;
  const quantity = isCustom
    ? Number(initialCustomQuantity)
    : Number(productQuantity(product) || 0);

  const title = isCustom ? `${quantity} Telegram Stars` : productTitle(product);
  const catalogPrice = Number(productPrice(product));
  const originalPrice = isStars
    ? (isCustom
      ? (Number.isInteger(quantity) && quantity >= STARS_MIN_QUANTITY && quantity <= STARS_MAX_QUANTITY
          ? STARS_PRICE_TABLE[quantity]
          : Math.round(quantity * STARS_PRICE_PER_UNIT))
      : resolveStarsPrice(quantity, catalogPrice))
    : catalogPrice;
  const discountPercent = nextPurchaseDiscountPercent();
  const price = applyPurchaseDiscount(originalPrice, discountPercent);

  let animationPath = productDetailAnimationPath(product);
  if (!animationPath && isStars) animationPath = "/static/AnimatedSticker.tgs";
  if (!animationPath && state.category === "premium") {
    const duration = String(title).match(/(?:^|\\D)(3|6|12)\\s*(?:месяц|month)/i)?.[1];
    animationPath = ({ "3": "/static/premium.tgs", "6": "/static/premium2.tgs", "12": "/static/premium3.tgs" })[duration] || "/static/premium.tgs";
  }
  const visual = getProductVisual(product);
  const balance = getBalance(state.profile || {});
  const modalTitle = isStars
    ? "Gold Star Stars"
    : state.category === "gifts"
      ? "Gold Star Gifts"
      : "Gold Star Premium";

  const animationMarkup = animationPath
    ? `<span class="gift-modal-animation product-detail-animation" data-gift-animation="${escapeAttr(animationPath)}" aria-label="${escapeAttr(title)}"></span>`
    : `<span>${escapeHTML(visual)}</span>`;

  openModal(modalTitle, `
    <div class="purchase-sheet purchase-sheet--compact" data-product-category="${escapeAttr(state.category)}">
      <div class="purchase-visual" aria-hidden="true">${animationMarkup}</div>
      <div class="purchase-product-name">${escapeHTML(title)}</div>

      <label for="orderRecipient">Кому отправить?</label>
      <div class="recipient-input-row">
        <div class="recipient-input-shell">
          <input id="orderRecipient" type="text" placeholder="@username" autocomplete="off" maxlength="64" aria-label="Username получателя">
          <button class="recipient-search-button" id="searchRecipient" type="button" aria-label="Найти пользователя">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="10.8" cy="10.8" r="6.3"></circle>
              <path d="m15.5 15.5 4.2 4.2"></path>
            </svg>
          </button>
        </div>
        <button class="self-recipient-button" id="sendToSelf" type="button">Себе</button>
      </div>

      <div class="recipient-username-hint" id="recipientUsernameHint"></div>

      <div class="purchase-summary-row">
        <span>Цена</span>
        <strong id="purchaseTotal">${price > 0 ? `${money(price)} сум` : "Цена уточняется"}</strong>
      </div>
      <div class="purchase-summary-row" id="purchaseDiscountRow" ${discountPercent ? "" : "hidden"}>
        <span>Ваша скидка</span>
        <strong id="purchaseDiscountValue">${discountPercent}%</strong>
      </div>
      <div class="purchase-summary-row purchase-balance-row">
        <span>Ваш баланс</span>
        <strong id="purchaseBalance">${money(balance)} сум</strong>
      </div>

      <button class="primary-button purchase-buy-button" id="confirmOrder" type="button" disabled>Купить</button>
      <p class="purchase-note" id="purchaseStatusNote">
        Проверьте получателя и стоимость, затем подтвердите покупку.
      </p>
    </div>
  `);

  const recipientInput = $("#orderRecipient");
  const recipientHint = $("#recipientUsernameHint");
  const buyButton = $("#confirmOrder");
  const statusNote = $("#purchaseStatusNote");
  if (!recipientInput || !recipientHint || !buyButton) return;

  let verifiedRecipient = initialRecipientId
    ? { username: String(initialRecipientId), name: `ID ${initialRecipientId}`, isTelegramId: true }
    : null;
  let activeLookup = "";
  let isSubmitting = false;

  const setHint = (html, mode = "") => {
    recipientHint.innerHTML = html;
    recipientHint.classList.toggle("is-found", mode === "found");
    recipientHint.classList.toggle("is-missing", mode === "error");
  };

  const syncBuyState = () => {
    buyButton.disabled = !verifiedRecipient || isSubmitting;
  };

  const resetVerification = (clearMessage = true) => {
    verifiedRecipient = null;
    activeLookup = "";
    if (clearMessage) setHint("");
    syncBuyState();
  };

  if (initialRecipientId) {
    recipientInput.value = String(initialRecipientId);
    setHint('<span class="recipient-id-confirmed">Получатель указан по Telegram ID.</span>', "found");
    syncBuyState();
  }

  async function lookupRecipient() {
    const raw = String(recipientInput.value || "").trim().replace(/^@/, "");
    resetVerification(false);

    if (!/^[A-Za-z0-9_]{5,32}$/.test(raw)) {
      setHint("Введите корректный username (от 5 до 32 символов).", "error");
      return;
    }

    activeLookup = raw.toLowerCase();
    setHint("Проверяем username…");

    try {
      const current = String(recipientInput.value || "").trim().replace(/^@/, "").toLowerCase();
      if (current !== activeLookup) return;

      if (state.category === "stars" || state.category === "premium") {
        const checked = await api("/paystars/verify", {
          method: "POST",
          body: JSON.stringify({
            product_id: productId(product),
            recipient: current,
            ...(isCustom ? { custom_quantity: String(quantity) } : {})
          })
        });
        if (String(recipientInput.value || "").trim().replace(/^@/, "").toLowerCase() !== activeLookup) return;
        const handle = String(checked.username || current).replace(/^@/, "");
        const name = String(checked.nickname || handle);
        verifiedRecipient = { username: handle, name, checked };
        recipientInput.value = `@${handle}`;
        setHint(renderConfirmedRecipientCard({ name, username: handle, photoUrl: checked.photo_url }), "found");
        const quotedPrice = Number(checked.price_uzs);
        if (Number.isSafeInteger(quotedPrice) && quotedPrice > 0) {
          const priceNode = $("#purchaseTotal");
          if (priceNode) priceNode.textContent = `${money(quotedPrice)} сум`;
          const discountRow = $("#purchaseDiscountRow");
          const discountValue = $("#purchaseDiscountValue");
          const quoteDiscount = Math.max(0, Number(checked.discount_percent) || 0);
          if (discountRow) discountRow.hidden = !quoteDiscount;
          if (discountValue) discountValue.textContent = `${quoteDiscount}%`;
        }
        return;
      }

      // Gifts use the local manual-fulfilment order flow.
      const result = await api(`/recipients/${encodeURIComponent(raw)}`);
      if (String(recipientInput.value || "").trim().replace(/^@/, "").toLowerCase() !== activeLookup) return;
      if (!result?.registered || !result?.profile) {
        setHint("Пользователь не найден в Gold Star.", "error");
        openGiftRecipientNotFoundModal((telegramId) => {
          // Rebuild the purchase form after closing the ID-help modal.
          // openModal replaces the previous modal content, so the old input
          // reference is detached and must not be reused.
          openProduct(product, initialCustomQuantity, telegramId);
        });
        return;
      }
      const handle = String(result.username || raw).replace(/^@/, "");
      const name = [result.profile.first_name, result.profile.last_name].filter(Boolean).join(" ") || "Пользователь";
      recipientInput.value = `@${handle}`;
      verifiedRecipient = { username: handle, name };
      setHint(renderConfirmedRecipientCard(verifiedRecipient), "found");
    } catch {
      setHint("Не удалось проверить получателя. Проверьте username и попробуйте ещё раз.", "error");
    } finally {
      syncBuyState();
    }
  }

  $("#searchRecipient")?.addEventListener("click", lookupRecipient);
  recipientInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      lookupRecipient();
    }
  });
  recipientInput.addEventListener("input", () => resetVerification(true));

  $("#sendToSelf")?.addEventListener("click", async () => {
    const username = getTelegramRecipient();
    if (!username) {
      setHint("Username не указан в настройках Telegram.", "error");
      return;
    }
    recipientInput.value = username;
    await lookupRecipient();
  });

  buyButton.addEventListener("click", async () => {
    if (!verifiedRecipient || isSubmitting) return;

    // Stars and Premium use PayStars' verify -> confirm flow.
    // /paystars/confirm requires verification_id, not username/quantity.
    if (state.category === "stars" || state.category === "premium") {
      await beginPayStarsPurchase(
        product,
        verifiedRecipient.username,
        buyButton,
        isCustom ? String(quantity) : undefined,
        verifiedRecipient.checked || null
      );
      return;
    }

    // Gifts are configured for manual fulfilment and use the generic /orders route.
    isSubmitting = true;
    syncBuyState();
    buyButton.textContent = "Отправляем…";
    if (statusNote) statusNote.textContent = "Заявка отправляется…";
    try {
      const idempotencyKey = globalThis.crypto?.randomUUID
        ? globalThis.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
      const orderRes = await api("/orders", {
        method: "POST",
        body: JSON.stringify({
          product_id: productId(product),
          recipient: verifiedRecipient.username,
          idempotency_key: idempotencyKey,
        }),
      });
      await loadProfile().catch(() => {});
      const orderId = orderRes?.id ? ` №${escapeHTML(orderRes.id)}` : "";
      if (statusNote) statusNote.textContent = `Заявка на подарок принята${orderId}. Ожидает обработки.`;
      buyButton.textContent = "Заявка отправлена";
    } catch (err) {
      isSubmitting = false;
      buyButton.textContent = "Купить";
      if (statusNote) statusNote.textContent = err?.message || "Не удалось отправить заявку.";
      syncBuyState();
    }
  });

  syncBuyState();
}
  function stopAutoSession() {
    autoState.session += 1;
    clearTimeout(autoState.poll);
    autoState.poll = 0;
    autoState.id = null;
  }

  function hapticTap() {
    try { tg?.HapticFeedback?.impactOccurred("light"); } catch (_) {}
  }

  function hapticNotice(kind) {
    try { tg?.HapticFeedback?.notificationOccurred(kind); } catch (_) {}
  }

  async function copyText(value, message) {
    const text = String(value ?? "");
    if (!text) {
      toast("Нечего копировать.");
      return false;
    }

    // Modern clipboard API (available in secure contexts).
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        hapticTap();
        if (message) toast(message);
        return true;
      }
    } catch (_) {}

    // Telegram Android WebView fallback: select a real textarea and invoke copy
    // synchronously while still inside the user's click gesture.
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.setAttribute("aria-hidden", "true");
    area.setAttribute("tabindex", "-1");
    area.style.cssText = [
      "position:fixed",
      "left:0",
      "top:0",
      "width:2px",
      "height:2px",
      "padding:0",
      "margin:0",
      "border:0",
      "outline:0",
      "boxShadow:none",
      "background:transparent",
      "color:transparent",
      "fontSize:16px",
      "opacity:0.01",
      "zIndex:2147483647"
    ].join(";");
    document.body.appendChild(area);
    area.focus({ preventScroll: true });
    area.select();
    area.setSelectionRange(0, area.value.length);
    let copied = false;
    try { copied = document.execCommand("copy"); } catch (_) {}
    area.remove();

    if (!copied) {
      toast("Не удалось скопировать. Нажмите и удерживайте номер или сумму.");
      return false;
    }

    hapticTap();
    if (message) toast(message);
    return true;
  }

  function autoLimits() {
    const cfg = autoState.config || {};
    const profileCfg = state.profile?.topup_config || {};
    return {
      min: Number(cfg.minimum ?? profileCfg.minimum ?? 1000),
      max: Number(cfg.maximum ?? profileCfg.maximum ?? 10000000),
      minutes: Math.max(1, Math.round(Number(cfg.window_sec || 300) / 60)),
      type: String(cfg.card_type || "UZCARD").toUpperCase()
    };
  }

  function digitsOf(value) {
    return String(value ?? "").replace(/\D/g, "");
  }

  function bindCardTilt(stage) {
    const card = stage?.querySelector(".atp-card3d");
    if (!stage || !card || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    let point = null;
    const apply = () => {
      frame = 0;
      if (!point) return;
      const box = stage.getBoundingClientRect();
      const x = (point.x - box.left) / box.width - 0.5;
      const y = (point.y - box.top) / box.height - 0.5;
      card.style.setProperty("--ry", (x * 22).toFixed(2) + "deg");
      card.style.setProperty("--rx", (-y * 18).toFixed(2) + "deg");
      card.style.setProperty("--gx", ((x + 0.5) * 100).toFixed(1) + "%");
    };
    const move = event => {
      point = { x: event.clientX, y: event.clientY };
      if (!frame) frame = requestAnimationFrame(apply);
    };
    const reset = () => {
      point = null;
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
    };
    stage.addEventListener("pointermove", move, { passive: true });
    stage.addEventListener("pointerdown", move, { passive: true });
    stage.addEventListener("pointerleave", reset, { passive: true });
    stage.addEventListener("pointerup", reset, { passive: true });
    stage.addEventListener("pointercancel", reset, { passive: true });
  }

  function cardFace(type, body) {
    const network = String(type || "").toUpperCase();
    const kind = network === "HUMO" ? "humo" : "uzcard";
    const label = network === "HUMO" || network === "UZCARD" ? network : "BANK";
    return `
      <div class="atp-stage" id="atpStage">
        <div class="atp-float">
          <div class="atp-card3d atp-card-${kind}">
            <div class="atp-card-top">
              <span class="atp-card-network">${label}</span>
              <span class="atp-card-brand">GOLD STAR</span>
            </div>
            ${body}
            <span class="atp-shine"></span>
          </div>
        </div>
        <span class="atp-floor"></span>
      </div>`;
  }

  function openTopup() {
    openModal(t("Пополнение баланса"), `
      <div class="atp-choice">
        <button class="atp-tile atp-tile-auto" id="atpChooseAuto" type="button">
          <span class="atp-tile-glow"></span>
          <span class="atp-tile-icon"><span class="atp-bolt">⚡</span></span>
          <span class="atp-tile-body">
            <b>${escapeHTML(t("Автопополнение"))}</b>
            <small id="atpAutoNote">${escapeHTML(t("Баланс зачисляется автоматически сразу после перевода"))}</small>
          </span>
          <span class="atp-badge">${escapeHTML(autoLimits().minutes + " " + t("мин"))}</span>
        </button>
        <button class="atp-tile atp-tile-manual" id="atpChooseManual" type="button">
          <span class="atp-tile-icon">🧾</span>
          <span class="atp-tile-body">
            <b>${escapeHTML(t("Пополнение с чеком"))}</b>
            <small>${escapeHTML(t("Перевод по реквизитам и проверка администратором"))}</small>
          </span>
          <span class="atp-badge">${escapeHTML(t("Вручную"))}</span>
        </button>
      </div>
    `);

    const session = autoState.session;
    const autoTile = $("#atpChooseAuto");
    autoTile?.addEventListener("click", () => {
      if (autoTile.classList.contains("is-off")) {
        toast("Автопополнение временно недоступно.");
        return;
      }
      hapticTap();
      openAutoTopup();
    });
    $("#atpChooseManual")?.addEventListener("click", () => {
      hapticTap();
      openManualTopup();
    });
    api("/auto-topups/config").then(cfg => {
      if (session !== autoState.session) return;
      autoState.config = cfg;
      if (cfg.active) {
        renderAutoInvoice(cfg.active);
        return;
      }
      if (!cfg.enabled && autoTile) {
        autoTile.classList.add("is-off");
        const note = $("#atpAutoNote");
        if (note) note.textContent = t("Временно недоступно");
      }
    }).catch(() => {});
  }

  function openAutoTopup(prefill = "") {
    const { min, max, minutes, type } = autoLimits();
    const chips = [10000, 20000, 50000, 100000]
      .filter(value => value >= min && value <= max)
      .map(value => `<button class="topup-quick-button" type="button" data-atp-amount="${value}">${money(value)}</button>`)
      .join("");

    openModal(t("Автопополнение"), `
      <div class="atp-sheet">
        ${cardFace(type, `
          <div class="atp-card-label">${escapeHTML(t("Сумма пополнения"))}</div>
          <div class="atp-card-amount"><span id="atpPreview">0</span> <small>${escapeHTML(t("сум"))}</small></div>
          <div class="atp-card-bottom"><span>GOLD STAR</span><span>AUTO ⚡</span></div>
        `)}
        <input class="atp-input" id="atpAmount" type="text" inputmode="numeric" autocomplete="off" placeholder="${escapeHTML(t("Например, 50 000"))}">
        <div class="topup-quick-amounts atp-chips">${chips}</div>
        <div class="atp-busy hidden" id="atpBusy"></div>
        <p class="section-description atp-limits">${escapeHTML(t("Минимум"))} ${money(min)} · ${escapeHTML(t("Максимум"))} ${money(max)} ${escapeHTML(t("сум"))}</p>
        <button class="primary-button atp-go" id="atpCreate" type="button"><span>⚡</span>${escapeHTML(t("Создать автопополнение"))}</button>
        <div class="atp-hint">⏳ ${escapeHTML(t("На перевод точной суммы даётся"))} <b>${minutes} ${escapeHTML(t("мин"))}</b></div>
      </div>
    `);

    bindCardTilt($("#atpStage"));
    const input = $("#atpAmount");
    const preview = $("#atpPreview");
    const createButton = $("#atpCreate");

    const sync = () => {
      const amount = Number(digitsOf(input.value));
      const formatted = amount ? money(amount) : "";
      if (input.value !== formatted) input.value = formatted;
      if (preview) preview.textContent = amount ? money(amount) : "0";
      $$("[data-atp-amount]").forEach(chip => chip.classList.toggle("active", Number(chip.dataset.atpAmount) === amount));
      return amount;
    };

    input?.addEventListener("input", () => {
      sync();
      $("#atpBusy")?.classList.add("hidden");
    });

    $$("[data-atp-amount]").forEach(chip => chip.addEventListener("click", () => {
      hapticTap();
      input.value = chip.dataset.atpAmount;
      sync();
      $("#atpBusy")?.classList.add("hidden");
    }));

    const submit = async () => {
      const amount = sync();
      if (!amount || amount < min || amount > max) {
        input.classList.remove("atp-shake");
        void input.offsetWidth;
        input.classList.add("atp-shake");
        hapticNotice("error");
        toast("Проверьте сумму пополнения.");
        return;
      }
      createButton.disabled = true;
      createButton.classList.add("is-loading");
      try {
        const data = await api("/auto-topups", {
          method: "POST",
          body: JSON.stringify({ amount_uzs: amount })
        });
        hapticNotice("success");
        renderAutoInvoice(data);
      } catch (error) {
        createButton.disabled = false;
        createButton.classList.remove("is-loading");
        const payload = error.payload || {};
        if (payload.code === "active_exists" && payload.data) {
          renderAutoInvoice(payload.data);
          return;
        }
        if (payload.code === "amount_busy") {
          showAmountBusy(amount, payload.suggestions || [], submit);
          return;
        }
        hapticNotice("error");
        const rawMessage = String(error.message || "Не удалось создать заявку.");
        const providerInactive = /do.?kon obunasi faol emas/i.test(rawMessage);
        toast(providerInactive
          ? t("Do'kon obunasi faol emas")
          : rawMessage);
      }
    };

    createButton?.addEventListener("click", submit);
    input?.addEventListener("keydown", event => {
      if (event.key === "Enter") submit();
    });

    if (prefill) {
      input.value = String(prefill);
      sync();
    }
  }

  function showAmountBusy(amount, suggestions, submit) {
    const box = $("#atpBusy");
    const input = $("#atpAmount");
    if (!box || !input) return;
    hapticNotice("warning");
    box.innerHTML = `
      <div class="atp-busy-head"><span>⛔</span><b>${money(amount)} ${escapeHTML(t("сум"))}</b> ${escapeHTML(t("сейчас занята"))}</div>
      <small>${escapeHTML(t("Эту сумму уже оплачивает другой пользователь. Введите другую сумму или выберите вариант:"))}</small>
      ${suggestions.length ? `<div class="atp-suggest">${suggestions.map(value => `<button type="button" data-atp-suggest="${value}">${money(value)}</button>`).join("")}</div>` : ""}
    `;
    box.classList.remove("hidden", "atp-pop");
    void box.offsetWidth;
    box.classList.add("atp-pop");
    input.classList.remove("atp-shake");
    void input.offsetWidth;
    input.classList.add("atp-shake");
    input.focus({ preventScroll: true });
    box.querySelectorAll("[data-atp-suggest]").forEach(button => button.addEventListener("click", () => {
      hapticTap();
      input.value = button.dataset.atpSuggest;
      input.dispatchEvent(new Event("input"));
      submit();
    }));
  }

  function renderAutoInvoice(data) {
    const type = String(data.card_type || "UZCARD").toUpperCase();
    const number = String(data.card_number || "");
    const holder = String(data.card_holder || "");
    const amount = Number(data.amount_uzs || 0);
    const transferAmount = Number(data.transfer_amount_uzs || 0);
    const uniqueAmountValid = data.unique_amount_valid !== false && transferAmount > 0 && transferAmount < amount;

    openModal(t("Оплата"), `
      <div class="atp-sheet atp-invoice atp-compact-invoice">
        <div class="atp-goldstar-card">
          <div class="atp-goldstar-card-top">
            <span class="atp-goldstar-chip">${escapeHTML(type)}</span>
            <span class="atp-goldstar-brand"><span class="atp-goldstar-mark">✦</span> GOLD STAR</span>
          </div>
          <div class="atp-goldstar-card-number-row">
            <b class="atp-compact-card-number">${escapeHTML(digitsOf(number).replace(/(\d{4})(?=\d)/g, "$1 ").trim() || "Номер карты недоступен")}</b>
            <button class="atp-compact-copy" id="atpCopyCard" type="button" aria-label="Скопировать номер карты">
              <svg viewBox="0 0 24 24" fill="none"><rect x="8" y="8" width="12" height="12" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" stroke="currentColor" stroke-width="1.8"/></svg>
            </button>
          </div>
          <div class="atp-goldstar-card-footer">
            <div class="atp-goldstar-card-holder"><small>ВЛАДЕЛЕЦ КАРТЫ</small><strong>${escapeHTML(holder || "GOLD STAR")}</strong></div>
          </div>
        </div>

        <div class="atp-compact-payment-row atp-compact-amount-row">
          <div class="atp-compact-payment-main"><small>1. Ровно эту сумму</small><b>${money(transferAmount)} <span>${escapeHTML(t("сум"))}</span></b></div>
          <button class="atp-compact-copy" id="atpCopyAmount" type="button" aria-label="Скопировать сумму">
            <svg viewBox="0 0 24 24" fill="none"><rect x="8" y="8" width="12" height="12" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3" stroke="currentColor" stroke-width="1.8"/></svg>
          </button>
        </div>

        ${uniqueAmountValid ? `<p class="atp-compact-warning">Не округляйте до ${money(amount)} сум!</p>` : `<p class="atp-compact-warning is-error">Не удалось получить точную сумму перевода. Обратитесь в поддержку.</p>`}

        <div class="atp-countdown atp-countdown-ring" role="status" aria-live="polite">
          <span class="atp-countdown-ring-wrap" aria-hidden="true">
            <svg class="atp-countdown-svg" viewBox="0 0 40 40">
              <circle class="atp-countdown-track" cx="20" cy="20" r="16"></circle>
              <circle class="atp-countdown-progress" id="atpCountdownRing" cx="20" cy="20" r="16"></circle>
            </svg>
            <span class="atp-countdown-hourglass">⌛</span>
          </span>
          <span class="atp-countdown-copy">Осталось времени на оплату: <strong id="atpCountdown">05:00</strong></span>
        </div>

        <div class="atp-compact-credit">
          <strong>На баланс поступит: ${money(amount)} сум</strong>
          <p>Зачисление происходит автоматически после перевода. Если возникнет задержка — нажмите «Я оплатил» и пришлите чек.</p>
        </div>

        <button class="atp-paid-action" id="atpPaid" type="button" ${uniqueAmountValid ? "" : "disabled"}>Я оплатил</button>
        <div class="atp-invoice-links atp-compact-links">
          <button id="atpSupport" type="button">Поддержка</button>
          <button id="atpCancel" type="button">Отменить</button>
        </div>
      </div>
    `);

    const session = autoState.session;
    autoState.id = data.id;
    autoState.pending = data;
    $("#atpHomePending")?.classList.remove("hidden");
    const homeAmount = $("#atpHomePendingAmount");
    if (homeAmount) homeAmount.textContent = `${money(amount)} сум · заявка #${data.id}`;

    bindCardTilt($("#atpStage"));
    const bindCopyButton = (selector, value) => {
      const button = $(selector);
      if (!button) return;
      button.disabled = false;
      button.removeAttribute("disabled");
      button.style.pointerEvents = "auto";
      button.addEventListener("click", event => {
        event.preventDefault();
        event.stopPropagation();
        void copyText(value, "");
      }, { passive: false });
    };
    bindCopyButton("#atpCopyAmount", String(transferAmount));
    bindCopyButton("#atpCopyCard", digitsOf(number));

    $("#atpSupport")?.addEventListener("click", openTopupSupport);

    $("#atpCancel")?.addEventListener("click", async event => {
      const button = event.currentTarget;
      if (button.disabled) return;
      button.disabled = true;
      button.textContent = "Отменяем…";
      try {
        const result = await api("/auto-topups/" + encodeURIComponent(data.id) + "/cancel", { method: "POST" });
        renderAutoClosed(result, result.status || "cancelled");
      } catch (error) {
        button.disabled = false;
        button.textContent = "Отменить";
        toast(error.message || "Не удалось отменить заявку");
      }
    });

    const expiryMs = data.expires_at ? Date.parse(data.expires_at) : NaN;
    const derivedLeft = Number.isFinite(expiryMs) ? Math.ceil((expiryMs - Date.now()) / 1000) : Number(data.window_sec ?? 300);
    let secondsLeft = Math.max(0, Number(data.seconds_left ?? derivedLeft));
    const countdown = $("#atpCountdown");
    const countdownRing = $("#atpCountdownRing");
    const countdownTotal = Math.max(1, Number(data.window_sec ?? 300));
    const paintCountdown = () => {
      if (!countdown) return;
      const minutes = Math.floor(secondsLeft / 60);
      const seconds = secondsLeft % 60;
      countdown.textContent = String(minutes).padStart(2, "0") + ":" + String(seconds).padStart(2, "0");
      if (countdownRing) {
        const progress = Math.max(0, Math.min(1, secondsLeft / countdownTotal));
        countdownRing.style.strokeDashoffset = String(100.53 * (1 - progress));
        countdownRing.style.stroke = secondsLeft <= 30 ? "#ff8b78" : "#f4c65e";
      }
    };
    paintCountdown();
    const countdownTimer = setInterval(() => {
      if (!countdown?.isConnected) { clearInterval(countdownTimer); return; }
      secondsLeft = Math.max(0, secondsLeft - 1);
      paintCountdown();
      if (secondsLeft <= 0) clearInterval(countdownTimer);
    }, 1000);

    autoState.poll = setTimeout(() => pollAuto(session), 2500);

    const paidButton = $("#atpPaid");
    paidButton?.addEventListener("click", async () => {
      if (paidButton.disabled) return;
      paidButton.disabled = true;
      paidButton.textContent = "Проверяем поступление…";
      const startedAt = Date.now();
      const check = async () => {
        try {
          const latest = await api("/auto-topups/" + encodeURIComponent(data.id));
          if (latest.status === "paid") { renderAutoPaid(latest); return true; }
          if (["expired", "cancelled"].includes(String(latest.status || "").toLowerCase())) {
            renderAutoClosed(latest, latest.status);
            return true;
          }
        } catch (_) {}
        return false;
      };
      if (await check()) return;
      const waitForCredit = async () => {
        if (session !== autoState.session) return;
        if (await check()) return;
        if (Date.now() - startedAt >= 12000) {
          paidButton.textContent = "Переходим к отправке чека…";
          const url = "https://t.me/GoldStar_uz_bot?start=autotopup_" + encodeURIComponent(data.id);
          toast("Автоматическая оплата пока не найдена. Отправьте чек для ручной проверки.");
          if (tg?.openTelegramLink) tg.openTelegramLink(url);
          else window.location.href = url;
          return;
        }
        autoState.poll = setTimeout(waitForCredit, 2000);
      };
      autoState.poll = setTimeout(waitForCredit, 2000);
    });
  }

  async function pollAuto(session) {
    if (session !== autoState.session) return;
    const orderId = autoState.id;
    if (!orderId) return;
    try {
      const latest = await api("/auto-topups/" + encodeURIComponent(orderId));
      if (session !== autoState.session || String(autoState.id) !== String(orderId)) return;
      const status = String(latest.status || "").toLowerCase();
      if (status === "paid") {
        renderAutoPaid(latest);
        return;
      }
      if (["expired", "cancelled", "rejected"].includes(status)) {
        renderAutoClosed(latest, status);
        return;
      }
      autoState.pending = { ...(autoState.pending || {}), ...latest };
    } catch (error) {
      console.warn("Не удалось обновить статус автопополнения:", error);
    }
    if (session === autoState.session && String(autoState.id) === String(orderId)) {
      autoState.poll = setTimeout(() => pollAuto(session), 2500);
    }
  }

  function renderAutoPaid(data) {
    autoState.pending = null;
    $("#atpHomePending")?.classList.add("hidden");
    const amount = Number(data.amount_uzs || 0);
    const pieces = Array.from({ length: 18 }, (_, index) => {
      const angle = (index / 18) * Math.PI * 2;
      const distance = 90 + (index % 4) * 18;
      return `<i style="--x:${(Math.cos(angle) * distance).toFixed(0)}px;--y:${(Math.sin(angle) * distance - 30).toFixed(0)}px;--r:${index * 47}deg;--d:${(index % 5) * 0.04}s"></i>`;
    }).join("");

    openModal(t("Баланс пополнен"), `
      <div class="atp-result atp-success">
        <div class="atp-coin-stage">
          <span class="atp-burst"></span>
          <span class="atp-burst atp-burst-late"></span>
          <div class="atp-confetti">${pieces}</div>
          <div class="atp-coin"><span>✓</span></div>
        </div>
        <div class="atp-result-amount">+${money(amount)} <span>${escapeHTML(t("сум"))}</span></div>
        <p>${escapeHTML(t("Автопополнение"))} #${escapeHTML(data.id)} ${escapeHTML(t("успешно зачислено."))}</p>
        ${data.balance_uzs != null ? `<div class="atp-balance-pill">${escapeHTML(t("Текущий баланс"))}: <b>${money(data.balance_uzs)} ${escapeHTML(t("сум"))}</b></div>` : ""}
        <button class="primary-button" id="atpDone" type="button">${escapeHTML(t("Отлично"))}</button>
      </div>
    `);
    hapticNotice("success");
    readCache.delete("GET:/history");
    loadProfile().catch(() => {});
    $("#atpDone")?.addEventListener("click", closeModal);
  }

  function renderAutoClosed(data, kind) {
    autoState.pending = null;
    $("#atpHomePending")?.classList.add("hidden");
    const expired = kind === "expired";
    const rejected = kind === "rejected";
    openModal(expired ? t("Время истекло") : (rejected ? t("Заявка отклонена") : t("Заявка отменена")), `
      <div class="atp-result atp-closed">
        <div class="atp-closed-icon ${expired ? "is-expired" : ""}"><span>${expired ? "⌛" : "✕"}</span></div>
        <p>${escapeHTML(expired
          ? t("Время на оплату закончилось, сумма освобождена. Если вы уже перевели деньги — напишите в поддержку.")
          : (rejected ? t("Чек отклонён администратором. Баланс не изменён. Обратитесь в поддержку, если перевод был выполнен.") : t("Заявка отменена, сумма освобождена.")))}</p>
        <button class="primary-button" id="atpAgain" type="button"><span>⚡</span>${escapeHTML(t("Новое автопополнение"))}</button>
        <button class="topup-cancel-button" id="atpManual" type="button">${escapeHTML(t("Пополнение с чеком"))}</button>
      </div>
    `);
    if (expired) hapticNotice("warning");
    $("#atpAgain")?.addEventListener("click", () => openAutoTopup(data.amount_uzs || ""));
    $("#atpManual")?.addEventListener("click", openManualTopup);
  }

  function openManualTopup() {
    const topupConfig = state.profile?.topup_config || {};

    const min = Number(
      topupConfig.minimum ??
      state.profile?.topup_min_uzs ??
      state.profile?.topup_min ??
      1000
    );

    const max = Number(
      topupConfig.maximum ??
      state.profile?.topup_max_uzs ??
      state.profile?.topup_max ??
      100000000
    );

    openModal(t("Пополнение баланса"), `
      <label for="topupAmount">${escapeHTML(t("Сумма пополнения, сум"))}</label>

      <input
        id="topupAmount"
        type="number"
        min="${min}"
        max="${max}"
        placeholder="${escapeHTML(t("Например, 50 000"))}"
        inputmode="numeric"
      >

      <div class="topup-quick-amounts" aria-label="Быстрый выбор суммы">
        ${[10000, 20000, 50000, 100000]
          .filter(value => value >= min && value <= max)
          .map(value => `
            <button
              class="topup-quick-button"
              type="button"
              data-topup-amount="${value}"
            >${money(value)} ${escapeHTML(t("сум"))}</button>
          `).join("")}
      </div>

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
    `);

    document.querySelectorAll("[data-topup-amount]").forEach(button => {
      button.addEventListener("click", () => {
        const amountInput = $("#topupAmount");
        if (!amountInput) return;

        amountInput.value = button.dataset.topupAmount;

        document.querySelectorAll(".topup-quick-button").forEach(item => {
          item.classList.toggle("active", item === button);
        });
      });
    });

    $("#topupAmount")?.addEventListener("input", () => {
      const currentAmount = Number($("#topupAmount")?.value);

      document.querySelectorAll(".topup-quick-button").forEach(button => {
        button.classList.toggle(
          "active",
          Number(button.dataset.topupAmount) === currentAmount
        );
      });
    });

    $("#createTopup")?.addEventListener("click", async event => {
      const button = event.currentTarget;
      const amount = Number($("#topupAmount")?.value);

      if (!Number.isInteger(amount) || amount < min || amount > max) {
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
        const topupId = topup.id ?? topup.topup_id ?? "—";
        const transferAmount = Number(topup.transfer_amount_uzs || amount);
        const requisites = result.requisites ?? result.payment_details ?? "";
        const requisitesText = typeof requisites === "string"
          ? requisites
          : JSON.stringify(requisites, null, 2);
        const rawCardNumber = String(result.card_number || "").trim();
        // Read the card number from the dedicated field first, then from requisites.
        // Keep only digits for validation and explicitly group them for display.
        const cardSources = [rawCardNumber, requisitesText].filter(Boolean);
        const cardCandidates = cardSources.flatMap(source =>
          (source.match(/\d(?:[\s-]*\d){15,18}/g) || [])
            .map(candidate => candidate.replace(/\D/g, ""))
            .filter(candidate => candidate.length >= 16 && candidate.length <= 19)
        );
        const extractedCardDigits = cardCandidates[0] || "";
        const cardNumber = extractedCardDigits
          ? extractedCardDigits.match(/.{1,4}/g).join(" ")
          : "";
        const cardType = String(result.card_type || "БАНКОВСКАЯ КАРТА").trim().toUpperCase();
        const recipientName = String(result.recipient_name || "").trim();
        const botUrl = String(result.bot_url || "").trim();
        const receiptInstruction = String(
          result.receipt_instruction ||
          "После перевода откройте бота и отправьте фотографию или документ с подтверждением оплаты."
        );

        const safeBotUrl = /^https:\/\/t\.me\//i.test(botUrl) ? botUrl : "";
        openModal(t("Заявка создана"), `
          <div class="topup-payment-sheet">
            <div class="topup-payment-intro">
              <span class="topup-step-label">ЗАЯВКА #${escapeHTML(topupId)}</span>
              <h4>Переведите точную сумму</h4>
              <div class="topup-value-row">
                <div class="topup-total">${money(transferAmount)} <span>сум</span></div>
                <button class="topup-copy-amount" id="copyTopupAmount" type="button"><span aria-hidden="true">▢</span> Скопировать</button>
              </div>
            </div>

            <div class="topup-requisites-card">
              <div class="topup-card-heading">
                <span class="topup-card-symbol">▣</span>
                <span>${escapeHTML(cardType || "UZCARD")}</span><span class="topup-card-meta">M.Z</span>
              </div>
              ${
                cardNumber
                  ? `<div class="topup-card-value-row">
                       <div class="topup-card-number" id="topupCardNumber">${escapeHTML(cardNumber)}</div>
                       <button class="topup-copy-button" id="copyTopupCard" type="button"><span aria-hidden="true">▢</span> Скопировать</button>
                     </div>`
                  : `<div class="topup-card-number topup-card-no-number">Номер карты пока не настроен. Обратитесь в поддержку.</div>`
              }
              ${
                recipientName
                  ? `<div class="topup-recipient"><span>Получатель</span><b>${escapeHTML(recipientName)}</b></div>`
                  : ""
              }
            </div>

            <div class="topup-credit-confirmation">
              <span class="topup-credit-check">✓</span>
              <div><span>На баланс будет зачислено</span><b>${money(amount)} сум</b></div>
            </div>

            <div class="topup-payment-note">Переведите точную сумму на указанную банковскую карту через приложение вашего банка.</div>

            <p class="topup-receipt-instruction">${escapeHTML(receiptInstruction)}</p>
            ${
              safeBotUrl
                ? `<button class="primary-button topup-receipt-button" id="sendTopupReceipt" type="button">Я оплатил — отправить чек</button>`
                : `<p class="topup-receipt-instruction">Откройте @gold_star_shop_uz_bot и отправьте чек по заявке #${escapeHTML(topupId)}.</p>`
            }
            <button class="topup-cancel-button" id="cancelTopup" type="button">Отменить операцию</button>
          </div>
        `);

        async function copyTopupValue(value, successMessage) {
          try {
            if (navigator.clipboard && window.isSecureContext) {
              await navigator.clipboard.writeText(String(value));
            } else {
              const field = document.createElement("textarea");
              field.value = String(value);
              field.style.position = "fixed";
              field.style.opacity = "0";
              document.body.appendChild(field);
              field.select();
              const copied = document.execCommand("copy");
              field.remove();
              if (!copied) throw new Error("copy_failed");
            }
            toast(successMessage);
          } catch (_) {
            toast("Не удалось скопировать. Выделите значение вручную.");
          }
        }

        $("#copyTopupAmount")?.addEventListener("click", () => {
          copyTopupValue(transferAmount, "Сумма перевода скопирована.");
        });

        $("#copyTopupCard")?.addEventListener("click", () => {
          copyTopupValue(cardNumber, "Номер карты скопирован.");
        });

        $("#sendTopupReceipt")?.addEventListener("click", () => {
          if (!safeBotUrl) {
            toast("Не удалось открыть чат с ботом. Откройте @gold_star_shop_uz_bot вручную.");
            return;
          }

          if (tg?.openTelegramLink) {
            tg.openTelegramLink(safeBotUrl);
            window.setTimeout(() => {
              try { tg.close(); } catch (_) {}
            }, 250);
          } else {
            window.location.href = safeBotUrl;
          }
        });

        $("#cancelTopup")?.addEventListener("click", async event => {
          const cancelButton = event.currentTarget;
          if (!topupId || topupId === "—") {
            toast("Не удалось определить номер заявки.");
            return;
          }

          cancelButton.disabled = true;
          cancelButton.textContent = "Отмена...";
          try {
            await api("/topups/" + encodeURIComponent(topupId) + "/cancel", {
              method: "POST"
            });
            closeModal();
            toast("Заявка отменена.");
            await loadProfile();
          } catch (error) {
            cancelButton.disabled = false;
            cancelButton.textContent = "Отменить операцию";
            toast(error.message || "Не удалось отменить заявку.");
          }
        });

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

    const statusText = value => {
      const status = String(value || "").toLowerCase();

      const labels = {
        pending: "Ожидает подтверждения",
        approved: "Подтверждено",
        confirmed: "Подтверждено",
        paid: "Оплачено",
        paid_unfulfilled: "Оплачено — нужна проверка",
        processing: "В обработке",
        delivered: "Выполнено",
        completed: "Выполнено",
        rejected: "Отклонено",
        cancelled: "Отменено",
        refunded: "Возвращено",
        failed: "Ошибка"
      };

      return t(labels[status] || value || "Статус не указан");
    };

    const formatDate = value => {
      if (!value) return t("Дата не указана");

      const raw = String(value);
      const normalized = raw.includes("T") ? raw : raw.replace(" ", "T");
      const date = new Date(normalized);

      if (Number.isNaN(date.getTime())) return raw;

      return date.toLocaleString(
  ({ ru: "ru-RU", uz: "uz-UZ", en: "en-US" })[state.language] || "ru-RU",
        {
          day: "2-digit",
          month: "2-digit",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit"
        }
      );
    };

    try {
      const response = await api("/history");

      const data = response?.data && typeof response.data === "object"
        ? response.data
        : response || {};

      const entries = [];
      const seen = new Set();

      const add = (item, kind) => {
        if (!item || typeof item !== "object") return;

        const id = item.id ?? item.reference_id ?? "";
        const ref = item.reference_type || "";
        const key = `${kind}:${id}:${ref}:${item.created_at || ""}`;

        if (seen.has(key)) return;
        seen.add(key);

        let title = "";
        let amount = null;
        let status = item.status || "";

        const date =
          item.created_at ||
          item.updated_at ||
          item.confirmed_at ||
          item.created ||
          item.date ||
          "";

        if (kind === "topup") {
          title = `Пополнение баланса${id ? ` #${id}` : ""}`;
          amount = item.amount_uzs ?? item.amount;

        } else if (kind === "order") {
          title = item.product_title || item.title ||
            `Покупка${id ? ` #${id}` : ""}`;

          amount = item.total_price_uzs ??
            item.amount_uzs ??
            item.total_price ??
            item.price;

        } else if (kind === "tolovapi") {
          title = `Заявка TolovAPI #${id}`;
          amount = item.amount_uzs;

        } else {
          const type = String(
            item.transaction_type || item.type || ""
          ).toLowerCase();

          const names = {
            topup: "Пополнение баланса",
            purchase: "Покупка",
            refund: "Возврат средств",
            bonus: "Начисление бонуса",
            cashback: "Кешбэк",
            referral: "Реферальный бонус",
            bonus_spend: "Оплата бонусами"
          };

          title = item.description || names[type] || "Операция кошелька";
          amount = item.amount_uzs ?? item.amount;

          if (!status) status = "approved";
        }

        entries.push({
          title,
          amount,
          status: statusText(status),
          statusCode: String(status || "unknown").toLowerCase(),
          date,
          sortDate: date
            ? new Date(String(date).replace(" ", "T")).getTime()
            : 0,
          kind,
          raw: item
        });
      };

      (Array.isArray(data.topups) ? data.topups : [])
        .forEach(item => add(item, "topup"));

      (Array.isArray(data.orders) ? data.orders : [])
        .forEach(item => add(item, "order"));

      (Array.isArray(data.tolovapi_orders) ? data.tolovapi_orders : [])
        .forEach(item => add(item, "tolovapi"));

      const topupIds = new Set(
        (data.topups || []).map(x => String(x.id))
      );

      const orderIds = new Set(
        (data.orders || []).map(x => String(x.id))
      );

      (Array.isArray(data.transactions) ? data.transactions : [])
        .forEach(item => {
          const refId = String(item.reference_id ?? "");
          const refType = String(item.reference_type || "").toLowerCase();

          if (
            (refType === "topup" && topupIds.has(refId)) ||
            (
              ["order", "wallet_order", "purchase"].includes(refType) &&
              orderIds.has(refId)
            )
          ) {
            return;
          }

          add(item, "transaction");
        });

      const items = entries
        .sort((a, b) => b.sortDate - a.sortDate)
        .slice(0, 100);

      if (!items.length) {
        list.innerHTML =
          `<div class="empty-state">${escapeHTML(t("История пока пуста."))}</div>`;
        return;
      }

      list.innerHTML = items.map(item => {
        const amount = item.amount == null
          ? "—"
          : `${money(Math.abs(Number(item.amount) || 0))} ${escapeHTML(item.raw?.currency === "XTR" ? "⭐" : t("сум"))}`;

        const statusClass = [
          "pending", "approved", "confirmed", "paid",
          "processing", "delivered", "completed", "rejected",
          "cancelled", "refunded", "failed"
        ].includes(item.statusCode)
          ? item.statusCode
          : "unknown";

        return `
          <article
            class="history-item"
            role="button"
            tabindex="0"
            data-history-index="${items.indexOf(item)}"
            aria-label="${escapeHTML(item.title)} — ${escapeHTML(t("Открыть подробности"))}"
            style="cursor:pointer"
          >
            <div class="history-item-main">
              <strong>${escapeHTML(item.title)}</strong>
              <b class="history-amount">${amount}</b>
            </div>

            <div class="history-item-meta">
              <span>${escapeHTML(formatDate(item.date))}</span>
              <span class="history-status ${statusClass}">
                ${escapeHTML(t(item.status))}
              </span>
            </div>
          </article>
        `;
      }).join("");

      const openHistoryDetails = index => {
        const item = items[index];
        if (!item) return;

        const raw = item.raw || {};
        const amountValue = item.amount == null
          ? "Не указана"
          : `${money(Math.abs(Number(item.amount) || 0))} ${item.raw?.currency === "XTR" ? "⭐" : t("сум")}`;

        const fields = [
          ["Операция", item.title],
          ["Сумма", amountValue],
          ["Дата и время", formatDate(item.date)],
          ["Статус", item.status],
          [item.kind === "transaction" ? "ID транзакции" : "ID операции", raw.id],
          ...(String(raw.reference_type || "").toLowerCase() === "tolovapi"
            ? [["ID заявки TolovAPI", raw.reference_id]]
            : []),
          ...(item.kind === "tolovapi"
            ? [["Сумма перевода", raw.transfer_amount_uzs], ["ID платежа TolovAPI", raw.payment_id]]
            : []),
          ["Получатель", raw.recipient ?? raw.username ?? raw.telegram_username],
          ["Товар", raw.product_title ?? raw.title],
          ["Количество", raw.quantity ?? raw.count],
          ["Способ оплаты", raw.payment_method ?? raw.payment_type],
          ["Тип карты", raw.card_type],
          ["Номер карты", raw.card_number],
          ["Получатель платежа", raw.recipient_name],
          ["Описание", raw.description ?? raw.comment],
          ["ID заказа партнёра", raw.partner_order_id ?? raw.provider_order_id ?? raw.paystars_order_id],
          ["Статус PayStars", raw.paystars_status],
          ["PayStars TxID", raw.paystars_txid]
        ].filter(([label, value]) => value !== undefined && value !== null && value !== "");

        const statusCode = String(item.statusCode || "").toLowerCase();
        const statusTone = ({
          pending: "pending",
          processing: "processing",
          approved: "success",
          confirmed: "success",
          paid: "success",
          delivered: "success",
          completed: "success",
          rejected: "danger",
          cancelled: "danger",
          refunded: "danger",
          failed: "danger"
        })[statusCode] || "neutral";

        const detailsHTML = fields.map(([label, value]) => {
          if (label === "Статус") {
            return `
              <div class="history-detail-row history-detail-status-row">
                <span>Статус</span>
                <b class="history-detail-status ${statusTone}">
                  ${escapeHTML(String(value))}
                </b>
              </div>
            `;
          }
          return `
            <div class="history-detail-row" style="display:flex;justify-content:space-between;gap:14px;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.08)">
              <span style="opacity:.72">${escapeHTML(label)}</span>
              <b style="text-align:right;overflow-wrap:anywhere">${escapeHTML(String(value))}</b>
            </div>
          `;
        }).join("");

        const canSyncPayStars = Boolean(raw.paystars_kind) && ["processing", "pending"].includes(String(raw.status || "").toLowerCase());
        openModal("Подробности операции", `
          <div class="history-details">
            ${detailsHTML}
            ${canSyncPayStars ? `<button class="primary-button" id="historyPaystarsSync" type="button" style="margin-top:16px;width:100%">Обновить статус заказа</button>` : ""}
            <button class="primary-button" id="historyDetailsClose" type="button" style="margin-top:12px">
              Закрыть
            </button>
          </div>
        `);
        $("#historyDetailsClose")?.addEventListener("click", closeModal);
        $("#historyPaystarsSync")?.addEventListener("click", async event => {
          const syncButton = event.currentTarget;
          syncButton.disabled = true;
          syncButton.textContent = "Проверяем...";
          try {
            await api(`/paystars/orders/${encodeURIComponent(raw.id)}/sync`);
            await loadHistory();
            closeModal();
            toast("Статус заказа обновлён.");
          } catch (error) {
            toast(error.message);
            syncButton.disabled = false;
            syncButton.textContent = "Обновить статус заказа";
          }
        });
      };

      list.querySelectorAll("[data-history-index]").forEach(element => {
        const open = () => openHistoryDetails(Number(element.dataset.historyIndex));
        element.addEventListener("click", open);
        element.addEventListener("keydown", event => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            open();
          }
        });
      });

    } catch (error) {
      list.innerHTML =
        `<div class="empty-state">${escapeHTML(error.message || t("Не удалось загрузить историю."))}</div>`;
    }
  }

  function openSupportChat() {
    if (tg?.openTelegramLink) tg.openTelegramLink(SUPPORT_URL);
    else window.open(SUPPORT_URL, "_blank", "noopener");
  }

  const SUPPORT_FAQ = [
    {
      question: "🛍 Как купить товар?",
      answer: "1. Нажмите «Открыть магазин».<br>2. Выберите нужную категорию.<br>3. Откройте карточку товара и проверьте описание и цену.<br>4. Если товар требует данные для выполнения заказа, введите их внимательно.<br>5. Проверьте состав заказа и подтвердите покупку.<br><br>После оформления дождитесь обработки заказа. Если возникла проблема, обратитесь в поддержку."
    },
    {
      question: "💳 Как пополнить баланс?",
      answer: `
        <div class="topup-faq-steps">
          <div class="topup-faq-step"><span>01</span><p>Нажмите <b>«Пополнить кошелёк»</b>.</p></div>
          <div class="topup-faq-step"><span>02</span><p>Введите сумму в пределах указанных ограничений.</p></div>
          <div class="topup-faq-step"><span>03</span><p>Получите реквизиты для перевода.</p></div>
          <div class="topup-faq-step"><span>04</span><p>Выполните перевод и отправьте фотографию или файл чека.</p></div>
          <div class="topup-faq-step"><span>05</span><p>Дождитесь проверки администратором.</p></div>
        </div>
        <div class="topup-faq-warning">
          <b><span>!</span> Важно</b>
          <p>Отправка чека сама по себе не пополняет баланс. Средства начисляются только после проверки фактического поступления платежа.</p>
          <p>Не отправляйте повторный платёж, пока предыдущая заявка проверяется.</p>
        </div>
      `
    },
    {
      question: "📦 Где посмотреть свой заказ?",
      answer: "Откройте магазин через кнопку «Открыть магазин». Если в Mini App доступен раздел заказов или история покупок, откройте его, чтобы посмотреть заказы и их статусы.<br><br>Если заказ не отображается или статус долго не меняется, обратитесь в поддержку и укажите номер заказа."
    },
    {
      question: "🎁 Как получить бонусы?",
      answer: "Приглашайте друзей в Gold Star:<br><br>• <b>+250 сум</b> — когда приглашённый друг запустит бота и подтвердит подписку на @GoldStarUz_News.<br>• <b>+500 сум</b> — после первого успешного пополнения кошелька приглашённым другом.<br><br>Каждый бонус начисляется один раз за каждого приглашённого друга. Бонусный баланс можно посмотреть в профиле."
    },
    {
      question: "⭐ Как работает Telegram Stars?",
      answer: "Оплата Telegram Stars доступна только для товаров, которые администратор специально настроил для оплаты в категории «Другие товары».<br><br>1. Отправьте команду /stars боту.<br>2. Выберите доступный товар.<br>3. Проверьте счёт Telegram.<br>4. Подтвердите оплату средствами Telegram Stars.<br><br>Не оплачивайте счёт, если товар или сумма указаны неверно. Telegram Premium и Gifts оформляются отдельно."
    },
    {
      question: "🌐 Как изменить язык?",
      answer: "Нажмите кнопку выбора языка в верхней части Mini App рядом со значком поддержки и выберите нужный язык. Настройка сохраняется для вашего аккаунта."
    }
  ];

  function openSupportFAQ() {
    const items = SUPPORT_FAQ.map((item, index) => `
      <button class="support-option support-faq-question" type="button" data-support-faq-index="${index}">
        <span class="support-option-copy"><b>${item.question}</b></span>
        <span class="support-option-arrow">›</span>
      </button>
    `).join("");

    openModal("❓ Часто задаваемые вопросы", `
      <div class="support-sheet support-faq-sheet">
        <p class="support-faq-hint">Выберите вопрос, чтобы посмотреть ответ.</p>
        ${items}
        <button class="support-secondary-button" id="supportFaqBack" type="button">← Назад к поддержке</button>
      </div>
    `);
    document.querySelectorAll("[data-support-faq-index]").forEach(button => {
      button.addEventListener("click", () => openSupportFAQAnswer(Number(button.dataset.supportFaqIndex)));
    });
    $("#supportFaqBack")?.addEventListener("click", openMainSupport);
  }

  function openSupportFAQAnswer(index) {
    const item = SUPPORT_FAQ[index];
    if (!item) return;

    openModal(item.question, `
      <div class="support-sheet support-faq-answer-sheet">
        <div class="support-faq-answer">${item.answer}</div>
        <button class="support-secondary-button" id="supportFaqAnswerBack" type="button">← Назад к вопросам</button>
      </div>
    `);
    $("#supportFaqAnswerBack")?.addEventListener("click", openSupportFAQ);
  }

  function openMainSupport() {
    openModal("Связь с поддержкой", `
      <div class="support-sheet support-main-sheet">
        <div class="support-hero">
          <span class="support-hero-icon">🎧</span>
          <div class="support-hero-copy">
            <b>Мы готовы помочь</b>
            <span>Выберите готовый ответ или напишите нашей команде.</span>
          </div>
        </div>
        <button class="support-option" id="mainSupportFAQ" type="button">
          <span class="support-option-icon">❓</span>
          <span class="support-option-copy"><b>Часто задаваемые вопросы</b><small>Ответы о покупках, балансе, заказах и бонусах</small></span>
          <span class="support-option-arrow">›</span>
        </button>
        <div class="support-contact-card">
          <span class="support-contact-avatar">G</span>
          <span class="support-contact-copy">
            <b>@GoldStar_Community</b>
            <small>Официальная поддержка Gold Star</small>
          </span>
          <span class="support-online-dot" aria-label="Контакт"></span>
        </div>
        <button class="support-primary-button" id="mainSupportWrite" type="button">Написать в Telegram <span>↗</span></button>
        <button class="support-secondary-button" id="mainSupportStay" type="button">Остаться в приложении</button>
      </div>
    `);
    $("#mainSupportFAQ")?.addEventListener("click", openSupportFAQ);
    $("#mainSupportWrite")?.addEventListener("click", openSupportChat);
    $("#mainSupportStay")?.addEventListener("click", closeModal);
  }

  function openTopupSupport() {
    openModal("Поддержка по пополнению", `
      <div class="support-sheet">
        <div class="support-hero">
          <span class="support-hero-icon">💬</span>
          <div class="support-hero-copy">
            <b>Чем можем помочь?</b>
            <span>Выберите ситуацию, связанную с этим переводом.</span>
          </div>
        </div>
        <button class="support-option" id="supportWrongAmount" type="button">
          <span class="support-option-icon">UZS</span>
          <span class="support-option-copy"><b>Перевёл другую сумму</b><small>Указать фактически отправленную сумму</small></span>
          <span class="support-option-arrow">›</span>
        </button>
        <button class="support-option" id="supportContact" type="button">
          <span class="support-option-icon">✉</span>
          <span class="support-option-copy"><b>Другой вопрос</b><small>Связаться с @GoldStar_Community</small></span>
          <span class="support-option-arrow">›</span>
        </button>
        <button class="support-secondary-button" id="supportBack" type="button">← Вернуться к пополнению</button>
      </div>
    `);
    $("#supportWrongAmount")?.addEventListener("click", openWrongAmountSupport);
    $("#supportContact")?.addEventListener("click", openSupportChat);
    $("#supportBack")?.addEventListener("click", () => {
      const pending = autoState.pending;
      if (pending?.id) renderAutoInvoice(pending);
      else closeModal();
    });
  }

  function openWrongAmountSupport() {
    const pending = autoState.pending || {};
    const expected = Number(pending.transfer_amount_uzs || pending.amount_uzs || 0);
    openModal("Сумма перевода", `
      <div class="support-sheet">
        <div class="support-amount-note">
          <span>Сумма по заявке</span>
          <b>${money(expected)} сум</b>
        </div>
        <p class="support-description">Введите сумму, которую вы действительно перевели. Мы передадим информацию администратору для проверки.</p>
        <label class="support-field-label" for="supportActualAmount">Фактически перевели, сум</label>
        <input class="support-amount-input" id="supportActualAmount" type="number" min="1" step="1" inputmode="numeric" placeholder="Например, 10 000">
        <button class="support-primary-button" id="supportAmountContinue" type="button">Продолжить</button>
        <button class="support-secondary-button" id="supportAmountBack" type="button">← Назад</button>
      </div>
    `);
    $("#supportAmountContinue")?.addEventListener("click", () => {
      const amount = Number($("#supportActualAmount")?.value);
      if (!Number.isSafeInteger(amount) || amount <= 0 || amount > 100000000) {
        toast("Укажите корректную сумму перевода.");
        return;
      }
      const reference = pending.id ? "t_" + String(pending.id) + "_" : "";
      const url = SUPPORT_BOT_URL + "?start=supportamt_" + encodeURIComponent(reference + String(amount));
      if (tg?.openTelegramLink) tg.openTelegramLink(url);
      else window.open(url, "_blank", "noopener");
    });
    $("#supportAmountBack")?.addEventListener("click", openTopupSupport);
  }

  function support() {
    openMainSupport();
  }

  function getReferralLink() {
    const username = String(window.GOLD_STAR_BOT_USERNAME || "").replace(/^@/, "");
    const user = getUser(state.profile || {});
    const userId = user.telegram_id || user.id || tg?.initDataUnsafe?.user?.id;
    if (!username || !userId) return "";
    return `https://t.me/${username}?start=ref_${userId}`;
  }

  async function copyReferralLink() {
    const link = getReferralLink();
    if (!link) { toast(t("Ссылка приглашения пока не настроена.")); return; }
    await copyText(link, t("Ссылка приглашения скопирована."));
  }

  async function inviteFriend() {
    const link = getReferralLink();
    if (!link) { toast(t("Ссылка приглашения пока не настроена.")); return; }
    const shareUrl = "https://t.me/share/url?url=" + encodeURIComponent(link) +
      "&text=" + encodeURIComponent(t("Присоединяйся к Gold Star!"));
    try {
      if (tg?.openTelegramLink) tg.openTelegramLink(shareUrl);
      else if (navigator.share) await navigator.share({title:"Gold Star",text:t("Присоединяйся к Gold Star!"),url:link});
      else await copyText(link, t("Ссылка приглашения скопирована."));
    } catch (_) { /* Sharing may be cancelled by the user. */ }
  }

  function updateReferralLinkField() {
    const field = $("#referralLinkValue");
    if (field) field.value = getReferralLink() || t("Ссылка приглашения пока не настроена.");
  }

  async function openAdminPanel() {
    try {
      await api("/admin/opened", { method: "POST", body: JSON.stringify({}) });
      const [dashboard, products, logs] = await Promise.all([
        api("/admin/dashboard"), api("/admin/products"), api("/admin/logs?limit=12")
      ]);
      renderAdminPanel("home", { dashboard, products, logs });
    } catch (error) {
      toast(error.message || "Нет доступа к админ-панели.");
    }
  }

  function adminMoney(value) {
    return Number(value || 0).toLocaleString("ru-RU") + " сум";
  }

  function renderAdminPanel(view, data = {}) {
    const nav = `
      <div class="admin-tabs">
        <button type="button" data-admin-view="home">Обзор</button>
        <button type="button" data-admin-view="products">Цены</button>
        <button type="button" data-admin-view="users">Пользователи</button>
        <button type="button" data-admin-view="orders">Заказы</button>
        <button type="button" data-admin-view="topups">Пополнения</button>
        <button type="button" data-admin-view="logs">Логи</button>
      </div>`;
    let body = "";
    if (view === "home") {
      const d = data.dashboard || {};
      body = `<div class="admin-stat-grid">
        <div><small>Пользователи</small><b>${d.users || 0}</b></div>
        <div><small>Активные товары</small><b>${d.products || 0}</b></div>
        <div><small>Ожидают пополнения</small><b>${d.pending_topups || 0}</b></div>
        <div><small>Ожидают заказы</small><b>${d.pending_orders || 0}</b></div>
        <div><small>Завершённые заказы</small><b>${d.paid_orders || 0}</b></div>
        <div><small>Оборот доставленных</small><b>${adminMoney(d.delivered_volume_uzs)}</b></div>
        <div><small>Баланс пользователей</small><b>${adminMoney(d.wallet_balance_uzs)}</b></div>
        <div><small>События в журнале</small><b>${d.audit_events || 0}</b></div>
      </div>
      <p class="admin-note">Изменения каталога сохраняются в Neon. Стоимость уже оформленных заказов не меняется.</p>`;
    } else if (view === "products") {
      const products = data.products || [];
      body = `<div class="admin-product-list">${products.map(p => `
        <div class="admin-product-row">
          <div class="admin-product-copy"><b>${escapeHTML(p.title)}</b><small>${escapeHTML(p.category_title || "Без категории")} · #${p.id} · ${p.active ? "Активен" : "Выключен"}</small></div>
          <div class="admin-product-edit"><strong>${adminMoney(p.price_uzs)}</strong><small>${Number(p.price_xtr || 0)} XTR</small>
            <button type="button" data-admin-edit-price="${p.id}" data-admin-title="${escapeHTML(p.title)}" data-admin-price="${p.price_uzs}" data-admin-xtr="${p.price_xtr || 0}">Изменить</button>
          </div>
        </div>`).join("") || `<p class="admin-note">Товары не найдены.</p>`}</div>`;
    } else if (view === "users") {
      body = `<div class="admin-table-wrap"><table class="admin-table"><thead><tr><th>Пользователь</th><th>ID</th><th>Баланс</th><th>Заказы</th></tr></thead><tbody>${(data.users||[]).map(u=>`<tr class="admin-user-row" data-admin-user="${Number(u.telegram_id)}" role="button" tabindex="0"><td>${escapeHTML([u.first_name,u.last_name].filter(Boolean).join(" ")||u.username||"—")}${u.username?`<small>@${escapeHTML(u.username)}</small>`:""}</td><td>${u.telegram_id}</td><td>${adminMoney(u.balance_uzs)}</td><td>${u.orders_count||0}</td></tr>`).join("")}</tbody></table></div><p class="admin-note">Нажми на строку пользователя, чтобы открыть полную информацию.</p>`;
    } else if (view === "orders") {
      body = `<div class="admin-record-list">${(data.orders||[]).map(o=>`<div><b>${o.currency === "XTR" ? "⭐ Stars-заказ #" : "Заказ #"}${o.id}</b><span>${escapeHTML(o.product_title||"Товар")} · ${o.currency === "XTR" ? Number(o.total_price_uzs||0) + " ⭐" : adminMoney(o.total_price_uzs)}</span><small>ID ${o.user_id} · ${escapeHTML(o.status)} · ${escapeHTML(o.created_at||"")}</small>${o.currency === "XTR" && o.status === "paid_unfulfilled" ? `<div class="admin-action-row"><button type="button" data-admin-xtr-fulfill="${o.id}">Подтвердить выдачу</button></div>` : ""}</div>`).join("")||"<p class='admin-note'>Заказов пока нет.</p>"}</div>`;
    } else if (view === "topups") {
      body = `<div class="admin-record-list">${(data.topups||[]).map(t=>`<div class="admin-topup-card"><b>Пополнение #${t.id}</b><span>${adminMoney(t.amount_uzs)} · ${escapeHTML(t.status)}</span><small>${t.username?"@"+escapeHTML(t.username)+" · ":""}ID ${t.user_id} · ${escapeHTML(t.created_at||"")}</small><div class="admin-action-row"><button type="button" data-admin-topup-view="${t.id}">Открыть заявку / чек</button>${t.status==="pending"?`<button type="button" data-admin-topup-decision="approve" data-admin-topup-id="${t.id}">Принять</button><button type="button" data-admin-topup-decision="reject" data-admin-topup-id="${t.id}">Отклонить</button>`:""}</div></div>`).join("")||"<p class='admin-note'>Заявок пока нет.</p>"}</div>`;
    } else if (view === "logs") {
      body = `<div class="admin-record-list">${(data.logs||[]).map(l=>{const tid=Number(l.target_id);const isTopup=String(l.target_type||"")==="topup"&&tid>0;return `<div><b>${escapeHTML(l.action)}</b><span>${escapeHTML(typeof l.details==="string"?l.details:JSON.stringify(l.details||{}))}</span><small>#${l.id} · админ ${l.admin_id} · ${escapeHTML(l.target_type||"")} ${escapeHTML(l.target_id||"")} · ${escapeHTML(l.created_at||"")}</small>${isTopup?`<div class="admin-action-row"><button type="button" data-admin-topup-view="${tid}">Открыть заявку / чек</button><button type="button" data-admin-topup-decision="approve" data-admin-topup-id="${tid}">Принять</button><button type="button" data-admin-topup-decision="reject" data-admin-topup-id="${tid}">Отклонить</button></div>`:""}</div>`}).join("")||"<p class='admin-note'>Записей пока нет.</p>"}</div>`;
    }
    openModal("⚙️ Админ-панель Gold Star", `${nav}<div class="admin-view">${body}</div><button type="button" class="admin-refresh" id="adminRefresh">Обновить данные</button>`);
    const content = $("#modalContent");
    content?.querySelectorAll("[data-admin-view]").forEach(button => {
      button.addEventListener("click", () => loadAdminView(button.dataset.adminView));
    });
    $("#adminRefresh")?.addEventListener("click", () => loadAdminView(view));
    content?.querySelectorAll("[data-admin-edit-price]").forEach(button => {
      button.addEventListener("click", () => openAdminPriceEditor(button.dataset.adminEditPrice, button.dataset.adminTitle, button.dataset.adminPrice, button.dataset.adminXtr));
    });
    content?.querySelectorAll("[data-admin-user]").forEach(row => {
      const open = () => openAdminUserDetails(row.dataset.adminUser);
      row.addEventListener("click", open);
      row.addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } });
    });
    content?.querySelectorAll("[data-admin-topup-view]").forEach(button => button.addEventListener("click", () => openAdminTopupDetails(button.dataset.adminTopupView)));
    content?.querySelectorAll("[data-admin-topup-decision]").forEach(button => button.addEventListener("click", () => decideAdminTopup(button.dataset.adminTopupId, button.dataset.adminTopupDecision)));
    content?.querySelectorAll("[data-admin-xtr-fulfill]").forEach(button => button.addEventListener("click", () => fulfillAdminXtrOrder(button.dataset.adminXtrFulfill)));
  }

  async function openAdminUserDetails(userId) {
    try {
      const d = await api(`/admin/users/${Number(userId)}`);
      const u = d.user || {};
      openModal("Профиль пользователя", `<div class="admin-detail-grid"><b>Имя</b><span>${escapeHTML([u.first_name,u.last_name].filter(Boolean).join(" ")||"—")}</span><b>Юзернейм</b><span>${u.username?"@"+escapeHTML(u.username):"Не указан"}</span><b>Telegram ID</b><span>${u.telegram_id}</span><b>Регистрация</b><span>${escapeHTML(u.created_at||"—")}</span><b>Основной баланс</b><span>${adminMoney(u.balance_uzs)}</span><b>Бонусный баланс</b><span>${adminMoney(u.bonus_uzs)}</span><b>Приглашено друзей</b><span>${Number(d.referrals?.invited_count||0)}</span><b>Бонусы за подписку</b><span>${Number(d.referrals?.subscription_rewards||0)}</span><b>Бонусы за первое пополнение</b><span>${Number(d.referrals?.topup_rewards||0)}</span><b>Приглашён пользователем</b><span>${d.invited_by?.inviter_id||"Нет"}</span></div><h4>Пополнения</h4><div class="admin-record-list">${(d.topups||[]).map(t=>`<div><b>Заявка #${t.id} · ${adminMoney(t.amount_uzs)}</b><small>${escapeHTML(t.status)} · ${escapeHTML(t.created_at||"")}</small></div>`).join("")||"<small>Пополнений нет</small>"}</div><h4>Заказы</h4><div class="admin-record-list">${(d.orders||[]).map(o=>`<div><b>${escapeHTML(o.product_title||"Заказ #"+o.id)}</b><small>${o.currency === "XTR" ? Number(o.total_price_uzs||0) + " ⭐" : adminMoney(o.total_price_uzs)} · ${escapeHTML(o.status)} · ${escapeHTML(o.created_at||"")}</small></div>`).join("")||"<small>Заказов нет</small>"}</div><h4>Последние операции</h4><div class="admin-record-list">${(d.transactions||[]).map(t=>`<div><b>${escapeHTML(t.transaction_type||"Операция")} · ${adminMoney(t.amount_uzs)}</b><small>${escapeHTML(t.description||"")} · ${escapeHTML(t.created_at||"")}</small></div>`).join("")||"<small>Операций нет</small>"}</div>`);
    } catch (error) { toast(error.message || "Не удалось открыть пользователя."); }
  }

  async function openAdminTopupDetails(topupId) {
    try {
      const t = await api(`/admin/topups/${Number(topupId)}`);
      const userName = [t.first_name,t.last_name].filter(Boolean).join(" ");
      openModal(`Пополнение #${t.id}`, `<div class="admin-detail-grid"><b>Пользователь</b><span>${t.username?"@"+escapeHTML(t.username):escapeHTML(userName||"Без имени")}</span><b>Telegram ID</b><span>${t.user_id}</span><b>Сумма</b><span>${adminMoney(t.amount_uzs)}</span><b>Статус</b><span>${escapeHTML(t.status)}</span><b>Создана</b><span>${escapeHTML(t.created_at||"—")}</span><b>Комментарий к чеку</b><span>${escapeHTML(t.receipt_note||"—")}</span></div><div id="adminReceiptPreview" class="admin-receipt-preview">Загрузка чека...</div>${t.status==="pending"?`<div class="admin-action-row"><button type="button" data-detail-decision="approve" data-detail-id="${t.id}">Принять пополнение</button><button type="button" data-detail-decision="reject" data-detail-id="${t.id}">Отклонить</button></div>`:""}`);
      const preview = $("#adminReceiptPreview");
      if (t.receipt_file_id) {
        try { const receipt = await api(`/admin/topups/${Number(topupId)}/receipt`); preview.innerHTML = `<img src="${receipt.data_url}" alt="Чек пополнения" style="width:100%;height:auto;border-radius:12px;display:block"><small>Чек, отправленный пользователем</small>`; }
        catch (_) { preview.textContent = "Чек прикреплён, но загрузить предпросмотр не удалось."; }
      } else { preview.textContent = "Пользователь ещё не отправил скриншот чека."; }
      $("#modalContent")?.querySelectorAll("[data-detail-decision]").forEach(btn => btn.addEventListener("click", () => decideAdminTopup(btn.dataset.detailId, btn.dataset.detailDecision)));
    } catch (error) { toast(error.message || "Не удалось открыть заявку."); }
  }

  async function fulfillAdminXtrOrder(orderId) {
    if (!window.confirm(`Подтвердить, что Stars-заказ #${orderId} фактически выдан пользователю?`)) return;
    try {
      await api(`/admin/xtr-orders/${Number(orderId)}/fulfill`, {
        method: "POST",
        body: JSON.stringify({ comment: "Выдача подтверждена администратором" })
      });
      toast("Выдача Stars-заказа подтверждена.");
      readCache.clear();
      loadAdminView("orders");
    } catch (error) {
      toast(error.message || "Не удалось подтвердить выдачу.");
    }
  }

  async function decideAdminTopup(topupId, decision) {
    const action = decision === "approve" ? "подтвердить" : "отклонить";
    if (!window.confirm(`Точно ${action} пополнение #${topupId}?`)) return;
    try {
      await api(`/admin/topups/${Number(topupId)}/decision`, { method:"POST", body:JSON.stringify({decision}) });
      toast(decision === "approve" ? "Пополнение подтверждено." : "Заявка отклонена.");
      readCache.clear();
      loadAdminView("topups");
    } catch (error) { toast(error.message || "Не удалось обработать заявку."); }
  }

  async function loadAdminView(view) {
    try {
      if (view === "home") {
        const [dashboard, products, logs] = await Promise.all([api("/admin/dashboard"), api("/admin/products"), api("/admin/logs?limit=12")]);
        renderAdminPanel(view, { dashboard, products, logs });
      } else {
        const endpoint = { products: "/admin/products", users: "/admin/users?limit=100", orders: "/admin/orders?limit=100", topups: "/admin/topups?limit=100", logs: "/admin/logs?limit=100" }[view];
        if (!endpoint) return;
        const result = await api(endpoint);
        renderAdminPanel(view, { [view]: result });
      }
    } catch (error) { toast(error.message || "Не удалось загрузить раздел."); }
  }

  function openAdminPriceEditor(id, title, price, xtr = 0) {
    openModal("Изменить цену", `<form id="adminPriceForm" class="admin-price-form"><p>${escapeHTML(title)}</p><label for="adminPriceInput">Цена в сумах (UZS)</label><input id="adminPriceInput" type="number" min="0" max="1000000000" step="1" required value="${Number(price)||0}"><label for="adminPriceXtrInput">Цена в Telegram Stars (XTR)</label><input id="adminPriceXtrInput" type="number" min="0" max="10000000" step="1" required value="${Number(xtr)||0}"><input type="hidden" id="adminPriceProductId" value="${Number(id)}"><button class="admin-refresh" type="submit">Сохранить цены</button></form>`);
    $("#adminPriceForm")?.addEventListener("submit", async event => {
      event.preventDefault();
      const productId = Number($("#adminPriceProductId")?.value);
      const newPrice = Number($("#adminPriceInput")?.value);
      const newXtr = Number($("#adminPriceXtrInput")?.value);
      if (!Number.isSafeInteger(newPrice) || newPrice < 0 || newPrice > 1000000000 || !Number.isSafeInteger(newXtr) || newXtr < 0 || newXtr > 10000000) {
        toast("Укажи корректные цены."); return;
      }
      try {
        await api(`/admin/products/${productId}`, { method: "PATCH", body: JSON.stringify({ price_uzs: newPrice, price_xtr: newXtr }) });
        toast("Цены обновлены. Изменение записано в журнал.");
        readCache.clear();
        loadAdminView("products");
      } catch (error) { toast(error.message || "Не удалось изменить цену."); }
    });
  }
function bindEvents() {
    const bottomNav = $(".bottom-nav");

    const scrollToTopButton = $("#scrollToTopButton");
    const updateScrollToTopButton = () => {
      if (!scrollToTopButton) return;
      scrollToTopButton.classList.toggle("is-visible", window.scrollY > 320);
    };

    scrollToTopButton?.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    window.addEventListener("scroll", updateScrollToTopButton, { passive: true });
    updateScrollToTopButton();
    const activateNavButton = button => {
      if (!button) return;
      const page = button.dataset.page || "shopSection";
      showPage(page);
      if (page === "catalogSection") scrollToCatalog();
    };

    $$(".nav-item").forEach(button => {
      button.addEventListener("click", () => activateNavButton(button));
    });

    if (bottomNav) {
      let pointerDown = false;
      let dragChangedTab = false;
      let lastButton = null;

      bottomNav.addEventListener("pointerdown", event => {
        const button = event.target.closest(".nav-item");
        if (!button) return;
        pointerDown = true;
        dragChangedTab = false;
        lastButton = button;
      });

      bottomNav.addEventListener("pointermove", event => {
        if (!pointerDown) return;
        const button = document.elementFromPoint(event.clientX, event.clientY)?.closest?.(".nav-item");
        if (!button || button === lastButton) return;
        lastButton = button;
        dragChangedTab = true;
        activateNavButton(button);
      });

      const finishNavPointer = () => {
        pointerDown = false;
        lastButton = null;
      };
      bottomNav.addEventListener("pointerup", finishNavPointer);
      bottomNav.addEventListener("pointercancel", finishNavPointer);
      bottomNav.addEventListener("click", event => {
        if (!dragChangedTab) return;
        event.preventDefault();
        event.stopPropagation();
        dragChangedTab = false;
      }, true);
    }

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
    $("#atpHomePending")?.addEventListener("click", () => {
      const pending = autoState.pending;
      if (!pending?.id) return;

      // Open the already-known invoice immediately; refresh its status in the background.
      const pendingId = String(pending.id);
      renderAutoInvoice(pending);

      api("/auto-topups/" + encodeURIComponent(pendingId))
        .then(latest => {
          if (String(autoState.id || "") !== pendingId) return;
          const status = String(latest.status || "").toLowerCase();
          if (status === "paid") renderAutoPaid(latest);
          else if (["cancelled", "expired"].includes(status)) renderAutoClosed(latest, status);
          else autoState.pending = { ...pending, ...latest };
        })
        .catch(error => console.warn("Не удалось обновить статус заявки:", error));
    });
    $("#supportButton")?.addEventListener("click", support);
    $("#profileSupportButton")?.addEventListener("click", support);
    $("#openAdminButton")?.addEventListener("click", openAdminPanel);
    $("#inviteButton")?.addEventListener("click", inviteFriend);
    $("#copyInviteLinkButton")?.addEventListener("click", copyReferralLink);
    $("#homeInviteButton")?.addEventListener("click", () => showPage("bonusesSection"));
    const openCashbackSection = () => {
      showPage("bonusesSection");
      requestAnimationFrame(() => {
        const panel = $("#cashbackPanel");
        if (panel) panel.scrollIntoView({ behavior: "smooth", block: "center" });
        else window.scrollTo({ top: 0, behavior: "smooth" });
      });
    };
    $("#cashbackButton")?.addEventListener("click", openCashbackSection);
    document.addEventListener("click", event => {
      const cashbackTrigger = event.target?.closest?.("#homeCashbackButton");
      if (!cashbackTrigger) return;
      event.preventDefault();
      event.stopPropagation();
      openCashbackSection();
    }, true);

    $("#homeBonusesButton")?.addEventListener("click", () => {
      showPage("bonusesSection");
    });

    $("#historyButton")?.addEventListener("click", () => {
      showPage("historySection");
    });

    $("#backProfile")?.addEventListener("click", () => {
      showPage("profileSection");
    });

    document.addEventListener("click", event => {
      if (event.target.closest("#modalClose")) {
        event.preventDefault();
        event.stopPropagation();
        closeModal();
      }
    }, true);
    const modal = $("#modal");
    modal?.addEventListener("pointerdown", event => {
      if (event.target === modal) closeModal();
    });
    modal?.addEventListener("click", event => {
      if (event.target === modal) closeModal();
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
      if (LANGUAGES[saved]) return saved;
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
    observeDynamicTranslations();
    syncCategoryButtons("stars");

    const title = $("#catalogTitle");
    if (title) title.textContent = t(CATEGORY_TITLES.stars);

    const detailsButton = $("#detailsButton");
    if (detailsButton) {
      detailsButton.textContent = t(CATEGORY_INFO.stars.title);
    }

    try {
      const publicConfigPromise = api("/public-config").catch(error => {
        console.warn("Не удалось загрузить публичные настройки Gold Star:", error);
        return null;
      });
      const profilePromise = loadProfile();
      const productsPromise = api("/products?category=" + encodeURIComponent(state.category));
      const [publicConfig, profileResult, productsResult] = await Promise.all([
        publicConfigPromise, profilePromise, productsPromise
      ]);
      const botUsername = String(publicConfig?.bot_username || "").trim().replace(/^@/, "");
      if (botUsername) window.GOLD_STAR_BOT_USERNAME = botUsername;
      state.products = Array.isArray(productsResult) ? productsResult : (productsResult.items || productsResult.products || []);
      renderProducts();
      showPage("shopSection");
      updateWeekCountdown();
      if (!weekCountdownInterval) weekCountdownInterval = setInterval(updateWeekCountdown, 1000);
      document.documentElement.classList.add("app-ready");
    } catch (error) {
      console.warn("Не удалось загрузить публичные настройки Gold Star:", error);
    }

    try {
      const serverLanguage = state.profile?.language_code;
      if (LANGUAGES[serverLanguage] && serverLanguage !== state.language) {
        state.language = serverLanguage;
        try { localStorage.setItem("gold_star_language", serverLanguage); } catch (_) {}
        translateStaticDOM();
        renderProducts();
      }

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
