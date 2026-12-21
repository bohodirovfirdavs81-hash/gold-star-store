(() => {
  "use strict";
  const tg = window.Telegram?.WebApp;
  const panel = document.getElementById("panel");
  const notice = document.getElementById("notice");
  const welcome = document.getElementById("welcome");
  const state = { tab: "stats", initData: tg?.initData || "" };
  if (tg) { tg.ready(); tg.expand(); try { tg.setHeaderColor("#0b0713"); tg.setBackgroundColor("#0b0713"); } catch (_) {} }
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const money = value => new Intl.NumberFormat("ru-RU").format(Number(value || 0)) + " сум";
  function message(text) { notice.textContent = text; notice.hidden = !text; }
  async function api(path, options = {}) {
    if (!state.initData) throw new Error("Откройте панель через Telegram, чтобы подтвердить вход.");
    const response = await fetch("/api" + path, {
      method: options.method || "GET",
      headers: {"X-Telegram-Init-Data": state.initData, "Content-Type":"application/json"},
      body: options.body ? JSON.stringify(options.body) : undefined
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || !payload.ok) throw new Error(payload.error || "Ошибка запроса");
    return payload.data;
  }
  function loading() { panel.innerHTML = '<div class="loading">Загрузка…</div>'; }
  function setTab(tab) {
    state.tab = tab;
    document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
    render().catch(e => { message(e.message); panel.innerHTML = '<div class="empty">Не удалось загрузить данные.</div>'; });
  }
  document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => setTab(b.dataset.tab)));
  function metric(label, value) { return '<div class="metric"><small>'+esc(label)+'</small><strong>'+esc(value)+'</strong></div>'; }
  async function renderStats() {
    const s = await api("/admin/dashboard");
    welcome.textContent = "Вы вошли в административный режим.";
    panel.innerHTML = '<h2 class="section-title">Обзор магазина</h2><div class="grid">'+
      metric("Пользователи",s.users)+metric("Активные товары",s.products)+
      metric("Ожидают пополнения",s.pending_topups)+metric("Заказы в работе",s.pending_orders)+
      metric("Выполненные заказы",s.paid_orders)+metric("Всего пополнено",money(s.approved_topups_uzs))+
      metric("Баланс кошельков",money(s.wallet_balance_uzs))+metric("Бонусные балансы",money(s.wallet_bonus_uzs))+
      '</div>';
  }
  async function renderTopups() {
    panel.innerHTML = '<h2 class="section-title">Заявки на пополнение</h2><div class="toolbar"><button class="filter" data-status="pending">Ожидают</button><button class="filter" data-status="approved">Одобрены</button><button class="filter" data-status="rejected">Отклонены</button></div><div class="list" id="items"><div class="loading">Загрузка…</div></div>';
    panel.querySelectorAll("[data-status]").forEach(b => b.addEventListener("click", () => loadTopups(b.dataset.status)));
    await loadTopups("pending");
  }
  async function loadTopups(status) {
    const host = document.getElementById("items");
    host.innerHTML = '<div class="loading">Загрузка…</div>';
    const rows = (await api("/admin/topups?limit=100")).filter(x => String(x.status || "").toLowerCase() === status);
    if (!rows.length) { host.innerHTML='<div class="empty">Заявок нет.</div>'; return; }
    host.innerHTML = rows.map(x => '<article class="item"><div class="item-head"><strong>Пополнение #'+x.id+'</strong><span class="badge '+esc(x.status)+'">'+esc(x.status)+'</span></div><div class="meta">Пользователь: '+x.user_id+'<br>Сумма: '+money(x.amount_uzs)+'<br>Дата: '+esc(x.created_at||"—")+'<br>Чек: '+(Boolean(x.receipt_file_id)?'получен':'не приложен')+(x.receipt_note?'<br>Комментарий: '+esc(x.receipt_note):'')+'</div>'+(status==="pending"?'<div class="actions">'+(x.receipt_file_id?'<button class="btn" data-receipt="'+x.id+'">Посмотреть чек</button>':'<span class="badge">Чек не приложен</span>')+'<button class="btn good" data-action="approve" data-id="'+x.id+'" '+(!x.receipt_file_id?'disabled title="Нет чека"':'')+'>Подтвердить</button><button class="btn danger" data-action="reject" data-id="'+x.id+'">Отклонить</button></div><div id="receipt-'+x.id+'"></div>':'')+'</article>').join("");
    host.querySelectorAll("[data-receipt]").forEach(b => b.addEventListener("click", async () => {
      const id = b.dataset.receipt;
      const target = document.getElementById("receipt-" + id);
      b.disabled = true;
      try {
        const receipt = await api("/admin/topups/" + id + "/receipt");
        if (receipt.mime_type === "application/pdf") {
          target.innerHTML = '<iframe class="receipt-pdf" title="PDF-чек" src="' + esc(receipt.data_url) + '"></iframe><a class="receipt-link" href="' + esc(receipt.data_url) + '" target="_blank" rel="noopener">Открыть PDF отдельно</a>';
        } else if (String(receipt.mime_type || "").startsWith("image/")) {
          target.innerHTML = '<img class="receipt" alt="Чек пополнения" src="' + esc(receipt.data_url) + '">';
        } else {
          throw new Error("Формат чека не поддерживается для просмотра.");
        }
      } catch(e) { message(e.message); }
      finally { b.disabled = false; }
    }));
    host.querySelectorAll("[data-action]").forEach(b => b.addEventListener("click", async () => {
      const decision=b.dataset.action, id=b.dataset.id;
      if (!confirm((decision==="approve"?"Подтвердить":"Отклонить")+" пополнение #"+id+"?")) return;
      b.disabled=true;
      try { await api("/admin/topups/"+id+"/decision",{method:"POST",body:{decision}}); message("Заявка #"+id+" обработана."); await loadTopups(status); }
      catch(e){ message(e.message); b.disabled=false; }
    }));
  }
  async function renderOrders() {
    panel.innerHTML='<h2 class="section-title">Заказы</h2><div class="toolbar"><button class="filter" data-status="">Все</button><button class="filter" data-status="pending">Новые</button><button class="filter" data-status="paid">Оплачены</button><button class="filter" data-status="processing">В работе</button><button class="filter" data-status="delivered">Выполнены</button></div><div class="list" id="items"><div class="loading">Загрузка…</div></div>';
    panel.querySelectorAll("[data-status]").forEach(b=>b.addEventListener("click",()=>loadOrders(b.dataset.status)));
    await loadOrders("");
  }
  async function loadOrders(status) {
    const host=document.getElementById("items");host.innerHTML='<div class="loading">Загрузка…</div>';
    const rows=(await api("/admin/orders?limit=100")).filter(x=>!status || String(x.status||"")===status);
    if(!rows.length){host.innerHTML='<div class="empty">Заказов нет.</div>';return;}
    host.innerHTML=rows.map(x=>'<article class="item"><div class="item-head"><strong>Заказ #'+x.id+'</strong><span class="badge '+esc(x.status)+'">'+esc(x.status)+'</span></div><div class="meta">Пользователь: '+x.user_id+'<br>Товар: '+esc(x.product_title||"—")+'<br>Получатель: '+esc(x.recipient||"—")+'<br>Сумма: '+money(x.total_price_uzs)+'<br>Дата: '+esc(x.created_at||"—")+'</div>'+(["pending","paid","processing"].includes(x.status)?'<div class="actions">'+(x.status!=="processing"?'<button class="btn primary" data-status="processing" data-id="'+x.id+'">В работу</button>':'')+((["paid","processing"].includes(x.status))?'<button class="btn good" data-status="delivered" data-id="'+x.id+'">Выполнен</button><button class="btn danger" data-status="rejected" data-id="'+x.id+'">Отклонить / возврат</button>':'')+'</div>':'')+'</article>').join("");
    host.querySelectorAll("[data-status][data-id]").forEach(b=>b.addEventListener("click",async()=>{
      const id=b.dataset.id,status=b.dataset.status;
      if(!confirm("Изменить заказ #"+id+" на «"+status+"»?"))return;
      b.disabled=true;
      try{await api("/admin/orders/"+id+"/change-status",{method:"POST",body:{status}});message("Заказ #"+id+" обновлён.");await loadOrders(status==="processing"?"processing":"");}
      catch(e){message(e.message);b.disabled=false;}
    }));
  }
  function renderUsers() {
    panel.innerHTML='<h2 class="section-title">Поиск пользователя</h2><form class="searchrow" id="lookup"><input class="input" id="userId" inputmode="numeric" placeholder="Telegram ID" required><button class="btn primary">Найти</button></form><div id="userResult"></div>';
    document.getElementById("lookup").addEventListener("submit",async e=>{
      e.preventDefault();const id=document.getElementById("userId").value.trim(),host=document.getElementById("userResult");
      if(!/^\d+$/.test(id)){host.innerHTML='<div class="empty">Введите числовой Telegram ID.</div>';return;}
      host.innerHTML='<div class="loading">Поиск…</div>';
      try{const result=await api("/admin/users/"+id);const u=result.user;host.innerHTML='<article class="item"><strong>'+esc(u.first_name||"Пользователь")+'</strong><div class="meta">ID: '+u.telegram_id+'<br>Username: '+(u.username?'@'+esc(u.username):"—")+'<br>Баланс: '+money(u.balance_uzs)+'<br>Бонусы: '+money(u.bonus_uzs)+'</div></article>';}
      catch(err){host.innerHTML='<div class="empty">'+esc(err.message)+'</div>';}
    });
  }

  async function renderCatalog() {
    panel.innerHTML='<h2 class="section-title">Каталог товаров</h2><div class="list" id="products"><div class="loading">Загрузка…</div></div>';
    const products=await api("/admin/products");
    const host=document.getElementById("products");
    if(!products.length){host.innerHTML='<div class="empty">Товары не найдены.</div>';return;}
    host.innerHTML=products.map(p=>'<article class="item"><div class="item-head"><strong>'+esc(p.title)+'</strong><span class="badge">'+esc(p.category_title||p.category_slug||"Каталог")+'</span></div><div class="meta">SKU: '+esc(p.sku||"—")+' · ID: '+p.id+'<br>Цена XTR: '+esc(p.price_xtr??"—")+'</div><label class="field-label">Цена в сумах<input class="input price-input" inputmode="numeric" type="number" min="0" max="1000000000" value="'+Number(p.price_uzs||0)+'" data-price="'+p.id+'"></label><label class="toggle"><input type="checkbox" data-active="'+p.id+'" '+(Number(p.active)===1?'checked':'')+'> Товар активен</label><div class="actions"><button class="btn primary" data-save-product="'+p.id+'">Сохранить</button></div></article>').join("");
    host.querySelectorAll("[data-save-product]").forEach(b=>b.addEventListener("click",async()=>{
      const id=b.dataset.saveProduct, price=host.querySelector('[data-price="'+id+'"]'), active=host.querySelector('[data-active="'+id+'"]');
      const value=Number(price.value);
      if(!Number.isInteger(value)||value<0||value>1000000000){message("Укажите корректную цену.");return;}
      b.disabled=true;
      try{await api("/admin/products/"+id,{method:"PATCH",body:{price_uzs:value,active:active.checked}});message("Товар #"+id+" обновлён.");}
      catch(e){message(e.message);}
      finally{b.disabled=false;}
    }));
  }

  async function render() {
    loading();message("");
    if(state.tab==="stats") return renderStats();
    if(state.tab==="topups") return renderTopups();
    if(state.tab==="orders") return renderOrders();
    if(state.tab==="catalog") return renderCatalog();
    renderUsers();
  }
  if (!state.initData) {
    welcome.textContent="Панель доступна только при открытии из Telegram.";
    panel.innerHTML='<div class="empty">Откройте Gold Star в Telegram и нажмите «Администратор». Не вводите здесь пароли или токены.</div>';
  } else {
    if(tg)tg.MainButton?.hide();
    render().catch(e=>{welcome.textContent="Не удалось подтвердить права администратора.";message(e.message);panel.innerHTML='<div class="empty">Доступ не предоставлен. Проверьте Telegram ID в ADMIN_IDS.</div>';});
  }
})();
