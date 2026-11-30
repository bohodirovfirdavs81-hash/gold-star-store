 function renderProfile() {
  if (!state.profile) return;

  const user = getUser(state.profile);

  const name = [
    user.first_name,
    user.last_name
  ].filter(Boolean).join(" ") ||
    user.name ||
    "Пользователь";

  const firstName = name.split(" ")[0];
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

  const subtitle = $(".brand-subtitle");

  if (subtitle) {
    subtitle.textContent = "Добро пожаловать, " + firstName;
  }
}