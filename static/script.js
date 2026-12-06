@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap');

:root {
  --bg: #0b0713;
  --panel: #171020;
  --panel2: #21152f;
  --gold: #f4c65e;
  --gold2: #ffe5a0;
  --purple: #9b55ff;
  --purple2: #c18aff;
  --white: #fff;
  --muted: #aa9dbd;
  --border: rgba(190,139,255,.16);
}

* {
  box-sizing: border-box;
  -webkit-tap-highlight-color: transparent;
}

html {
  min-height: 100%;
  background: var(--bg);
}

body {
  margin: 0;
  min-height: 100vh;
  color: var(--white);
  font-family: 'Manrope', sans-serif;
  font-size: 14px;
  background:
    radial-gradient(ellipse at 50% -12%, rgba(135,55,210,.34), transparent 52%),
    radial-gradient(ellipse at 100% 34%, rgba(102,42,170,.12), transparent 42%),
    radial-gradient(ellipse at 0% 76%, rgba(87,39,145,.12), transparent 42%),
    #0b0713;
}

button {
  font: inherit;
  color: inherit;
  border: 0;
  cursor: pointer;
}

.app {
  width: 100%;
  max-width: 520px;
  min-height: 100vh;
  margin: auto;
  padding: 17px 15px 105px;
  position: relative;
  isolation: isolate;
  overflow: hidden;
}

.app::before,
.app::after {
  content: "";
  position: fixed;
  z-index: -1;
  pointer-events: none;
  border-radius: 50%;
  filter: blur(65px);
}

.app::before {
  width: 260px;
  height: 260px;
  top: 130px;
  left: -140px;
  background: rgba(125,49,204,.13);
}

.app::after {
  width: 300px;
  height: 300px;
  top: 440px;
  right: -180px;
  background: rgba(90,38,155,.12);
}

/* HEADER */

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 19px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
}

.brand-icon {
  width: 43px;
  height: 43px;
  display: grid;
  place-items: center;
  border-radius: 14px;
  color: #25172c;
  font-size: 23px;
  font-weight: 800;
  background: linear-gradient(145deg,#fff0b7,#e5ad45 60%,#96601e);
  box-shadow: 0 0 24px rgba(244,198,94,.23),inset 0 1px 2px #fff9;
}

.brand-name {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -.6px;
}

.brand-subtitle {
  color: #a99bbd;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 1.2px;
  margin-top: 4px;
}

.header-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.icon-button,
.language-button {
  height: 37px;
  border: 1px solid var(--border);
  background: rgba(29,20,43,.82);
  border-radius: 12px;
  backdrop-filter: blur(12px);
}

.icon-button {
  width: 38px;
  display: grid;
  place-items: center;
}

.icon-button svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: var(--gold);
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.language-button {
  padding: 0 11px;
  font-size: 12px;
  font-weight: 800;
}

/* HERO BANNER */

.hero-banner {
  position: relative;
  min-height: 190px;
  overflow: hidden;
  isolation: isolate;
  border-radius: 22px;
  border: 1px solid rgba(196,151,255,.28);
  background:
    radial-gradient(ellipse at 78% 45%,rgba(167,91,255,.35),transparent 43%),
    radial-gradient(ellipse at 15% 100%,rgba(89,42,143,.34),transparent 55%),
    linear-gradient(115deg,#29163d,#171020 68%,#241337);
  box-shadow: 0 13px 35px rgba(0,0,0,.3),inset 0 1px 0 rgba(255,255,255,.09);
}

.hero-banner::before {
  content: "";
  position: absolute;
  inset: 0;
  opacity: .25;
  background-image:
    radial-gradient(circle at 20% 30%,#fff 0 1px,transparent 1.5px),
    radial-gradient(circle at 75% 20%,#fff 0 1px,transparent 1.5px),
    radial-gradient(circle at 45% 80%,#fff 0 1px,transparent 1.5px),
    radial-gradient(circle at 90% 70%,#fff 0 1px,transparent 1.5px);
  background-size: 75px 75px;
}

.hero-content {
  position: relative;
  z-index: 2;
  width: 67%;
  padding: 19px 0 17px 18px;
}

.hero-label {
  display: flex;
  align-items: center;
  gap: 7px;
  color: #e4c9ff;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 1.3px;
}

.hero-label-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--gold);
  box-shadow: 0 0 10px var(--gold);
}

.hero-content h1 {
  font-size: 25px;
  line-height: 1.16;
  letter-spacing: -.8px;
  margin: 16px 0 9px;
  font-weight: 800;
}

.hero-content h1 span {
  display: block;
  color: var(--gold2);
  text-shadow: 0 0 22px rgba(244,198,94,.2);
}

.hero-content p {
  color: #c4b4d5;
  font-size: 10px;
  line-height: 1.6;
  margin: 0;
  max-width: 190px;
}

.hero-bottom {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 16px;
}

.hero-caption {
  color: #d4c1e9;
  font-size: 9px;
  font-weight: 700;
}

.hero-star {
  color: var(--gold);
  font-size: 14px;
  text-shadow: 0 0 12px var(--gold);
}

.hero-glow {
  position: absolute;
  z-index: 0;
  border-radius: 50%;
  filter: blur(30px);
  pointer-events: none;
}

.hero-glow-one {
  width: 130px;
  height: 130px;
  right: 0;
  top: 15px;
  background: rgba(179,102,255,.34);
}

.hero-glow-two {
  width: 90px;
  height: 90px;
  right: 55px;
  bottom: -35px;
  background: rgba(255,198,91,.13);
}

.hero-art {
  position: absolute;
  right: 1px;
  top: 0;
  width: 43%;
  height: 100%;
  display: grid;
  place-items: center;
}

.hero-orbit {
  position: absolute;
  border: 1px solid rgba(228,190,255,.24);
  border-radius: 50%;
  transform: rotate(-25deg);
}

.orbit-one {
  width: 135px;
  height: 68px;
  box-shadow: 0 0 18px rgba(174,106,255,.17);
}

.orbit-two {
  width: 112px;
  height: 112px;
  border-style: dashed;
  opacity: .5;
}

.hero-main-star {
  position: relative;
  z-index: 1;
  font-size: 91px;
  line-height: 1;
  color: #ffe5a0;
  background: linear-gradient(145deg,#fff5c9,#f5c45e 48%,#a9671d);
  background-clip: text;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  filter: drop-shadow(0 0 13px rgba(255,201,91,.42)) drop-shadow(0 12px 13px rgba(0,0,0,.3));
  transform: rotate(-12deg);
}

.hero-small-star {
  position: absolute;
  z-index: 2;
  color: #ffe6a2;
  text-shadow: 0 0 13px #f4c65e;
}

.star-one {
  right: 12px;
  top: 32px;
  font-size: 18px;
}

.star-two {
  left: 13px;
  top: 58px;
  font-size: 19px;
}

.star-three {
  right: 35px;
  bottom: 21px;
  font-size: 12px;
}

/* BALANCE */

.balance-card {
  position: relative;
  overflow: hidden;
  padding: 18px;
  margin-top: 14px;
  border-radius: 20px;
  border: 1px solid rgba(196,150,255,.24);
  background:
    radial-gradient(ellipse at 90% 0%,rgba(173,101,255,.29),transparent 48%),
    radial-gradient(ellipse at 0% 100%,rgba(95,45,154,.23),transparent 55%),
    linear-gradient(135deg,#251638,#171020 60%,#100c19);
  box-shadow: 0 12px 35px rgba(0,0,0,.25),inset 0 1px 0 rgba(255,255,255,.07);
}

.balance-card::after {
  content: "✦";
  position: absolute;
  right: 22px;
  top: 48px;
  font-size: 75px;
  color: rgba(255,220,145,.1);
  text-shadow: 0 0 35px rgba(201,147,255,.35);
  pointer-events: none;
}

.balance-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  position: relative;
  z-index: 1;
}

.muted-label {
  color: #c2b3d5;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: .8px;
}

.cashback {
  color: #d9c0fa;
  font-size: 10px;
  font-weight: 800;
}

.cashback span {
  color: var(--gold);
  font-size: 15px;
  margin-left: 3px;
}

.balance-value {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 13px 0 2px;
  position: relative;
  z-index: 1;
}

.balance-value strong {
  font-size: 35px;
  font-weight: 800;
  letter-spacing: -1.4px;
}

.balance-value span {
  color: #c4b6d5;
  font-size: 13px;
}

.balance-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.balance-hint {
  color: #9e90af;
  font-size: 10px;
}

.balance-decoration {
  color: rgba(255,226,154,.5);
  font-size: 15px;
}

.primary-button {
  width: 100%;
  min-height: 45px;
  border-radius: 13px;
  background: linear-gradient(110deg,#ffe49a,#efbd4e 55%,#d99b31);
  color: #25172b;
  font-weight: 800;
  font-size: 13px;
  box-shadow: 0 5px 18px rgba(226,172,68,.2),inset 0 1px 0 #fff9;
  transition: transform .15s,filter .15s;
  position: relative;
  z-index: 1;
}

.primary-button:active {
  transform: scale(.98);
  filter: brightness(.95);
}

.primary-button span {
  font-size: 18px;
  vertical-align: -1px;
  margin-right: 5px;
}

/* ADVANTAGES */

.advantages {
  display: grid;
  grid-template-columns: repeat(3,1fr);
  gap: 7px;
  margin: 13px 0;
}

.advantage {
  min-height: 43px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  border: 1px solid rgba(190,139,255,.13);
  border-radius: 12px;
  background: linear-gradient(145deg,rgba(37,26,55,.9),rgba(20,15,30,.9));
  color: #d8cce8;
  font-size: 9px;
  white-space: nowrap;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.035);
}

.advantage-icon {
  color: var(--gold);
  font-weight: 800;
  font-size: 13px;
}

/* RATING PREVIEW */

.rating-preview {
  display: flex;
  align-items: center;
  gap: 12px;
  background:
    radial-gradient(ellipse at 0% 50%,rgba(196,139,48,.17),transparent 65%),
    linear-gradient(120deg,#241a2d,#171020);
  border: 1px solid rgba(244,198,94,.24);
  border-radius: 16px;
  padding: 13px;
  margin-bottom: 23px;
  box-shadow: 0 7px 22px rgba(0,0,0,.16);
}

.rating-icon {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: 13px;
  background: linear-gradient(145deg,#49351b,#241a24);
  font-size: 22px;
  box-shadow: 0 0 20px rgba(244,198,94,.12);
}

.rating-info {
  flex: 1;
}

.rating-title {
  font-size: 12px;
  font-weight: 800;
}

.rating-bonus {
  color: var(--gold);
  font-size: 12px;
  font-weight: 800;
  margin-top: 3px;
}

.rating-position {
  color: #a99bb9;
  font-size: 10px;
  margin-top: 4px;
}

.rating-arrow {
  font-size: 23px;
  color: #b7a5ca;
}

/* CATALOG INTRO */

.catalog-intro,
.products-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 13px;
}

.eyebrow {
  color: #b99bda;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 1.3px;
  margin-bottom: 5px;
}

.catalog-intro h2,
.products-heading h2,
.section-heading h2,
.content-section h2 {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -.4px;
  margin: 0;
}

.catalog-decoration {
  color: var(--gold);
  font-size: 23px;
  text-shadow: 0 0 15px rgba(244,198,94,.4);
}

/* CATEGORY SHOWCASE */

.category-showcase {
  display: grid;
  grid-template-columns: repeat(2,minmax(0,1fr));
  gap: 10px;
  margin-bottom: 22px;
}

.category-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  min-height: 130px;
  overflow: hidden;
  padding: 13px;
  text-align: left;
  border-radius: 17px;
  border: 1px solid rgba(190,139,255,.19);
  background: linear-gradient(145deg,#241831,#15101f);
  box-shadow: 0 7px 20px rgba(0,0,0,.16),inset 0 1px 0 rgba(255,255,255,.04);
  transition: transform .16s,border-color .16s;
}

.category-card:active {
  transform: scale(.98);
}

.category-card.active {
  border-color: rgba(255,213,125,.48);
  box-shadow: 0 0 19px rgba(244,198,94,.09),inset 0 1px 0 rgba(255,255,255,.06);
}

.category-card::before {
  content: "";
  position: absolute;
  width: 115px;
  height: 115px;
  border-radius: 50%;
  right: -35px;
  top: -32px;
  filter: blur(27px);
  opacity: .35;
}

.category-stars {
  background: linear-gradient(145deg,#30213b,#171020);
}

.category-stars::before {
  background: #eab94d;
}

.category-gifts {
  background: linear-gradient(145deg,#352044,#191020);
}

.category-gifts::before {
  background: #d65fff;
}

.category-premium {
  background: linear-gradient(145deg,#1f2943,#131323);
}

.category-premium::before {
  background: #638aff;
}

.category-bonuses {
  background: linear-gradient(145deg,#392b24,#1b1420);
}

.category-bonuses::before {
  background: #ffbb58;
}

.category-art {
  position: absolute;
  right: 13px;
  top: 10px;
  z-index: 1;
  width: 65px;
  height: 65px;
  display: grid;
  place-items: center;
  font-size: 43px;
  color: var(--gold2);
  text-shadow: 0 0 15px rgba(255,204,103,.4),0 8px 12px rgba(0,0,0,.3);
  filter: drop-shadow(0 0 9px rgba(255,211,116,.18));
}

.category-gifts .category-art {
  font-size: 39px;
}

.category-premium .category-art {
  color: #b9baff;
  text-shadow: 0 0 17px rgba(121,139,255,.45);
}

.category-bonuses .category-art {
  color: #ffd28b;
}

.category-card-title {
  position: relative;
  z-index: 2;
  margin-top: auto;
  font-size: 15px;
  font-weight: 800;
}

.category-card-description {
  position: relative;
  z-index: 2;
  margin-top: 3px;
  color: #b4a5c6;
  font-size: 10px;
}

.category-card-arrow {
  position: absolute;
  right: 12px;
  bottom: 12px;
  color: var(--gold);
  font-size: 16px;
}

/* CATEGORY TABS */

.category-tabs {
  display: grid;
  grid-template-columns: repeat(3,1fr);
  gap: 8px;
  margin-bottom: 14px;
}

.category-tab {
  min-height: 42px;
  background: linear-gradient(145deg,#21182f,#151020);
  border: 1px solid rgba(190,139,255,.17);
  border-radius: 12px;
  color: #d2c5e3;
  font-size: 11px;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.035);
  transition: .2s;
}

.category-tab.active {
  background: radial-gradient(ellipse at 50% 0%,rgba(188,130,255,.25),transparent 80%),linear-gradient(145deg,#4a2b70,#29183f);
  color: #ffe19a;
  border-color: rgba(205,157,255,.55);
  box-shadow: 0 0 20px rgba(151,82,222,.2),inset 0 1px 0 #fff2;
}


/* Акценты категорий и пакетов */
.category-gifts {
  box-shadow: 0 12px 30px rgba(190, 82, 255, .20),
              0 5px 16px rgba(0, 0, 0, .30),
              inset 0 1px 0 rgba(255,255,255,.07);
}

.products-category-gifts .product-card {
  box-shadow: 0 12px 28px rgba(190, 82, 255, .16),
              0 6px 18px rgba(0, 0, 0, .28),
              inset 0 1px 0 rgba(255,255,255,.05);
}

.product-star-marks {
  display: block;
  min-height: 16px;
  margin: -5px 0 8px 28px;
  color: #ffd76a;
  font-size: 11px;
  line-height: 1;
  letter-spacing: 1px;
  white-space: nowrap;
}

.premium-best-label {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  margin: 0 0 9px 0;
  color: #42d985;
  font-size: 9px;
  line-height: 1.2;
  font-weight: 800;
  letter-spacing: .45px;
}

.premium-category-label {
  position: absolute;
  z-index: 3;
  left: 13px;
  top: 12px;
  margin: 0;
  font-size: 9px;
}

.category-premium .category-card-title {
  margin-top: 22px;
}

.product-card-premium .product-price {
  border-color: rgba(255,255,255,.16);
  color: #fff;
  background: rgba(255,255,255,.10);
}

/* PRODUCTS */

.products-heading {
  margin-bottom: 12px;
}

.details-button {
  background: transparent;
  color: #c5a9ed;
  font-size: 10px;
  font-weight: 700;
}

.products {
  display: grid;
  grid-template-columns: repeat(2,minmax(0,1fr));
  gap: 10px;
}

.product-card {
  min-width: 0;
  min-height: 120px;
  padding: 14px;
  background: radial-gradient(ellipse at 100% 0%,rgba(148,79,208,.15),transparent 65%),linear-gradient(145deg,#21182f,#15101f);
  border: 1px solid rgba(190,139,255,.18);
  border-radius: 16px;
  text-align: left;
  box-shadow: 0 7px 20px rgba(0,0,0,.15),inset 0 1px 0 rgba(255,255,255,.035);
  transition: border-color .15s,transform .15s;
}

.product-card:active {
  transform: scale(.98);
}

.product-card:hover {
  border-color: rgba(244,198,94,.5);
}

.product-amount {
  display: flex;
  align-items: center;
  gap: 8px;
}

.product-star {
  color: var(--gold);
  font-size: 20px;
  text-shadow: 0 0 15px rgba(244,198,94,.35);
}

.product-quantity {
  font-size: 26px;
  font-weight: 800;
  letter-spacing: -.7px;
}

.product-label {
  color: #b4a5c6;
  font-size: 11px;
  margin: 2px 0 12px 28px;
}

.product-price {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  border: 1px solid rgba(255,255,255,.16);
  border-radius: 8px;
  font-size: 12px;
  font-weight: 800;
  color: #ffffff;
  background: rgba(255,255,255,.10);
}

.loading,
.empty-state {
  grid-column: 1/-1;
  padding: 28px 12px;
  text-align: center;
  color: #a99bb9;
  font-size: 12px;
}

/* INVITE PREVIEW */

.invite-preview {
  position: relative;
  display: flex;
  min-height: 150px;
  align-items: center;
  overflow: hidden;
  margin-top: 23px;
  padding: 17px;
  border: 1px solid rgba(244,198,94,.23);
  border-radius: 19px;
  background: radial-gradient(ellipse at 85% 50%,rgba(209,143,66,.2),transparent 48%),linear-gradient(120deg,#34213d,#1c1424);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06);
}

.invite-preview-content {
  position: relative;
  z-index: 2;
  width: 68%;
}

.invite-preview h3 {
  font-size: 17px;
  margin: 8px 0 6px;
}

.invite-preview p {
  color: #c1b2d0;
  font-size: 10px;
  line-height: 1.6;
  margin: 0;
}

.invite-preview-button {
  margin-top: 12px;
  padding: 8px 12px;
  color: #291b2d;
  background: linear-gradient(110deg,#ffe49a,#e8b14c);
  border-radius: 9px;
  font-size: 10px;
  font-weight: 800;
}

.invite-preview-button span {
  margin-left: 5px;
}

.invite-preview-art {
  position: absolute;
  right: 5px;
  width: 37%;
  height: 100%;
  display: grid;
  place-items: center;
}

.invite-ring {
  position: absolute;
  width: 105px;
  height: 105px;
  border-radius: 50%;
  border: 1px solid rgba(255,222,154,.3);
  box-shadow: 0 0 25px rgba(255,190,83,.13),inset 0 0 25px rgba(255,190,83,.08);
}

.invite-gift {
  position: relative;
  font-size: 58px;
  filter: drop-shadow(0 9px 12px rgba(0,0,0,.4)) drop-shadow(0 0 12px rgba(255,197,88,.22));
}

.invite-spark {
  position: absolute;
  right: 12px;
  top: 27px;
  color: var(--gold2);
  font-size: 17px;
  text-shadow: 0 0 12px var(--gold);
}

/* OTHER PAGES */

.content-section {
  margin-top: 20px;
}

.page-heading {
  margin-bottom: 17px;
}

.page-heading h2 {
  margin: 5px 0;
}

.section-description {
  color: #b3a6c3;
  font-size: 12px;
  line-height: 1.6;
}

.info-card,
.profile-card,
.profile-stats {
  background: linear-gradient(145deg,#21182f,#15101f);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 15px;
  margin-top: 13px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.035);
}

.info-title {
  font-weight: 800;
  font-size: 15px;
}

.info-card p {
  color: #b7a9c8;
  font-size: 12px;
  line-height: 1.65;
}

.bonus-hero {
  position: relative;
  overflow: hidden;
  padding: 20px;
  border: 1px solid rgba(190,139,255,.25);
  border-radius: 19px;
  background: radial-gradient(ellipse at 85% 10%,rgba(164,94,255,.25),transparent 55%),linear-gradient(145deg,#2c1a3e,#171020);
}

.bonus-hero-art {
  font-size: 45px;
  margin-bottom: 8px;
  filter: drop-shadow(0 0 15px rgba(255,198,94,.25));
}

.bonus-hero-label {
  color: #c3a2e8;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 1.3px;
}

.bonus-hero h3 {
  margin: 8px 0;
  font-size: 20px;
}

.bonus-hero p {
  color: #bcaecb;
  font-size: 12px;
  line-height: 1.7;
}

.bonus-hero .primary-button {
  margin-top: 10px;
}

/* RATING PRIZES */

.rating-prizes {
  display: grid;
  grid-template-columns: repeat(3,minmax(0,1fr));
  gap: 8px;
}

.prize-card {
  min-width: 0;
  padding: 13px 5px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: linear-gradient(145deg,#251b31,#15101e);
}

.prize-icon {
  font-size: 25px;
}

.prize-card strong {
  font-size: 10px;
  color: var(--gold2);
}

.prize-card > span:last-child {
  font-size: 9px;
  color: #b6a8c7;
}

/* PROFILE */

.profile-card {
  display: flex;
  align-items: center;
  gap: 12px;
}

.profile-avatar {
  width: 46px;
  height: 46px;
  flex-shrink: 0;
  border-radius: 15px;
  background: linear-gradient(145deg,#ffe49a,#b67a27);
  color: #21142a;
  display: grid;
  place-items: center;
  font-size: 20px;
  font-weight: 800;
  box-shadow: 0 0 20px rgba(244,198,94,.15);
}

.profile-user-info {
  min-width: 0;
  flex: 1;
}

.profile-name {
  font-weight: 800;
  font-size: 14px;
  overflow-wrap: anywhere;
}

.profile-id {
  color: #a99bb9;
  font-size: 10px;
  margin-top: 4px;
}

.profile-status {
  color: var(--gold);
  font-size: 20px;
}

.profile-stats {
  display: grid;
  grid-template-columns: repeat(3,1fr);
  gap: 8px;
}

.profile-stats div {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.profile-stats span {
  color: #aa9bbd;
  font-size: 10px;
}

.profile-stats strong {
  font-size: 11px;
  overflow-wrap: anywhere;
}

.profile-menu {
  margin-top: 14px;
  padding: 0 12px;
  border: 1px solid var(--border);
  border-radius: 15px;
  background: rgba(25,17,36,.75);
}

.profile-action {
  display: flex;
  width: 100%;
  justify-content: space-between;
  align-items: center;
  padding: 16px 3px;
  background: transparent;
  border-bottom: 1px solid rgba(190,139,255,.13);
  text-align: left;
  font-size: 12px;
}

.profile-action:last-child {
  border-bottom: 0;
}

.profile-action span:last-child {
  color: var(--gold);
  font-size: 19px;
}

/* HISTORY */

.history-list {
  margin-top: 13px;
}

.history-item {
  background: linear-gradient(145deg,#21182f,#15101f);
  border: 1px solid var(--border);
  border-radius: 13px;
  padding: 13px;
  margin-bottom: 9px;
}

.history-item strong {
  display: block;
  margin-bottom: 5px;
}

.history-item span {
  color: #aa9bbd;
  font-size: 10px;
}

/* BOTTOM NAV */

.bottom-nav {
  position: fixed;
  z-index: 5;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 100%;
  max-width: 520px;
  min-height: 70px;
  padding: 8px 8px calc(8px + env(safe-area-inset-bottom));
  background: rgba(15,10,24,.94);
  border-top: 1px solid rgba(190,139,255,.18);
  backdrop-filter: blur(18px);
  display: grid;
  grid-template-columns: repeat(5,1fr);
  box-shadow: 0 -8px 30px rgba(0,0,0,.2);
}

.nav-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  background: transparent;
  color: #8e829e;
}

.nav-item span {
  font-size: 19px;
}

.nav-item small {
  font-size: 9px;
  font-weight: 700;
}

.nav-item.active {
  color: var(--gold);
  text-shadow: 0 0 15px rgba(244,198,94,.28);
}

/* MODALS */

.modal {
  position: fixed;
  inset: 0;
  z-index: 10;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(4,2,9,.78);
  backdrop-filter: blur(7px);
}

.modal-panel {
  position: relative;
  width: 100%;
  max-width: 520px;
  max-height: 82vh;
  overflow-y: auto;
  padding: 27px 18px 30px;
  background: radial-gradient(ellipse at 50% 0%,rgba(139,70,204,.2),transparent 60%),#191224;
  border: 1px solid rgba(190,139,255,.25);
  border-radius: 22px 22px 0 0;
  box-shadow: 0 -12px 40px rgba(0,0,0,.35);
}

.modal-close {
  position: absolute;
  top: 12px;
  right: 14px;
  background: transparent;
  color: #c5b6d5;
  font-size: 25px;
}

.modal-panel h3 {
  font-size: 18px;
  margin: 0 30px 16px 0;
}

.modal-panel p {
  color: #c0b2d0;
  line-height: 1.65;
}

.modal-panel input {
  width: 100%;
  min-height: 44px;
  margin: 8px 0 12px;
  padding: 0 12px;
  color: #fff;
  background: #100b18;
  border: 1px solid rgba(190,139,255,.25);
  border-radius: 11px;
  outline: none;
  font: inherit;
}


.topup-quick-amounts {

display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 9px;
  margin: 10px 0 8px;
}

.topup-quick-button {
  min-height: 43px;
  padding: 9px 10px;
  color: #eee5fa;
  background: rgba(255,255,255,.055);
  border: 1px solid rgba(190,139,255,.22);
  border-radius: 11px;
  font: inherit;
  font-size: 13px;

font-weight: 800;
  transition: background .18s ease, border-color .18s ease, transform .18s ease;
}

.topup-quick-button:active {
  transform: scale(.98);
}

.topup-quick-button.active {
  color: #fff;
  background: rgba(155,85,255,.22);
  border-color: var(--purple2);
  box-shadow: 0 0 0 2px rgba(155,85,255,.10);
}

.modal-panel input:focus {
  border-color: var(--purple2);
  box-shadow: 0 0 0 3px rgba(155,85,255,.12);
}

.modal-panel .primary-button {
  margin-top: 8px;
}

.modal-panel:has(.benefit-sheet) {
  padding: 24px 18px 26px;
  background: radial-gradient(ellipse at 50% 0%,rgba(160,88,230,.24),transparent 55%),#191224;
  border-color: rgba(190,139,255,.28);
}

.modal-panel:has(.benefit-sheet) h3 {
  display: none;
}

/* BENEFITS */

.benefit-sheet {
  padding-top: 5px;
}

.benefit-hero {
  position: relative;
  min-height: 140px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  margin-bottom: 10px;
  border: 1px solid rgba(190,139,255,.24);
  border-radius: 18px;
  background: radial-gradient(ellipse at 50% 45%,rgba(175,105,255,.3),transparent 60%),linear-gradient(145deg,#39204f,#1a1226 75%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06);
}

.benefit-hero-orbit {
  position: absolute;
  width: 118px;
  height: 118px;
  border: 1px solid rgba(222,186,255,.25);
  border-radius: 50%;
  box-shadow: 0 0 35px rgba(172,102,255,.18);
}

.benefit-hero-symbol {
  position: relative;
  font-size: 48px;
  filter: drop-shadow(0 0 18px rgba(255,218,140,.3));
}

.benefit-hero-label {
  position: relative;
  margin-top: 5px;
  color: var(--gold2);
  font-size: 12px;
  font-weight: 800;
}

.benefit-subtitle {
  color: #bcaed0;
  font-size: 12px;
  line-height: 1.6;
}

.benefit-list {
  display: grid;
  gap: 9px;
  margin: 15px 0;
}

.benefit-row {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 11px;
  border: 1px solid rgba(190,139,255,.14);
  border-radius: 13px;
  background: rgba(255,255,255,.025);
}

.benefit-icon {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  background: rgba(155,85,255,.13);
  font-size: 18px;
}

.benefit-copy {
  flex: 1;
}

.benefit-title {
  font-size: 12px;
  font-weight: 800;
}

.benefit-description {
  color: #a99bb9;
  font-size: 10px;
  line-height: 1.5;
  margin-top: 3px;
}

.benefit-cta {
  margin-top: 8px;
}

/* TOAST */

.toast {
  position: fixed;
  z-index: 20;
  bottom: 88px;
  left: 50%;
  transform: translateX(-50%);
  padding: 11px 16px;
  border-radius: 11px;
  background: #332344;
  border: 1px solid rgba(190,139,255,.25);
  color: #fff;
  font-size: 11px;
  opacity: 0;
  pointer-events: none;
  transition: opacity .2s;
  max-width: 90%;
  text-align: center;
  box-shadow: 0 8px 25px rgba(0,0,0,.3);
}

.toast.show {
  opacity: 1;
}

/* GENERAL */

.hidden {
  display: none !important;
}

button:focus-visible {
  outline: 2px solid var(--gold);
  outline-offset: 3px;
}

@media (max-width: 360px) {
  .app {
    padding-left: 11px;
    padding-right: 11px;
  }

  .hero-content h1 {
    font-size: 22px;
  }

  .hero-main-star {
    font-size: 76px;
  }

  .category-card {
    min-height: 120px;
    padding: 11px;
  }

  .category-art {
    font-size: 36px;
  }

  .product-card {
    padding: 11px;
  }

  .product-quantity {
    font-size: 23px;
  }

  .advantage {
    font-size: 8px;
  }

  .balance-value strong {
    font-size: 31px;
  }
}

/* ==========================================
   GOLD STAR STORE — UI REFINEMENT
   Typography, modal close button and spacing
========================================== */

/* Общая типографика */
body {
  font-size: 15px;
}

.brand-name {
  font-size: 20px;
}

.brand-subtitle {
  font-size: 10px;
}

.language-button {
  font-size: 13px;
}

.hero-label,
.hero-caption,
.eyebrow,
.bonus-hero-label {
  font-size: 10px;
}

.hero-content h1 {
  font-size: 27px;
}

.hero-content p {
  font-size: 11px;
}

.muted-label,
.cashback,
.balance-hint {
  font-size: 11px;
}

.balance-value strong {
  font-size: 37px;
}

.balance-value span {
  font-size: 14px;
}

.primary-button {
  font-size: 14px;
}

/* Преимущества */
.advantage {
  font-size: 10px;
}

.advantage-icon {
  font-size: 15px;
}

/* Рейтинг */
.rating-title,
.rating-bonus {
  font-size: 13px;
}

.rating-position {
  font-size: 11px;
}

/* Заголовки разделов */
.catalog-intro h2,
.products-heading h2,
.section-heading h2,
.content-section h2 {
  font-size: 19px;
}

/* Категории */
.category-card-title {
  font-size: 16px;
}

.category-card-description {
  font-size: 11px;
}

.category-tab {
  font-size: 12px;
}

/* Товары */
.product-quantity {
  font-size: 27px;
}

.product-label {
  font-size: 12px;
}

.product-price {
  font-size: 13px;
}

.details-button {
  font-size: 11px;
}

/* Приглашения */
.invite-preview h3 {
  font-size: 18px;
}

.invite-preview p,
.benefit-subtitle {
  font-size: 11px;
}

.invite-preview-button {
  font-size: 11px; }

/* Остальные страницы */
.section-description,
.info-card p,
.bonus-hero p {
  font-size: 13px;
}

.profile-name {
  font-size: 15px;
}

.profile-id,
.profile-stats span,
.history-item span {
  font-size: 11px;
}

.profile-action {
  font-size: 13px;
}

.nav-item small {
  font-size: 10px;
}

/* Заметная кнопка закрытия модального окна */
.modal-close {
  position: absolute;
  top: 10px;
  right: 12px;
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(255,255,255,.22);
  border-radius: 13px;
  background: rgba(255,255,255,.10);
  color: #fff;
  font-size: 29px;
  font-weight: 700;
  line-height: 1;
  text-shadow: 0 1px 8px rgba(0,0,0,.55);
  box-shadow: 0 4px 15px rgba(0,0,0,.22);
}

.modal-close:active {
  transform: scale(.95);
  background: rgba(255,255,255,.17);
}

/* Окно преимуществ */
.benefit-hero-symbol {
  font-size: 52px;
}

.benefit-hero-label {
  font-size: 13px;
}

.benefit-icon {
  font-size: 20px;
}

.benefit-title {
  font-size: 13px;
}

.benefit-description {
  font-size: 11px;
}

/* Уведомления */
.toast {
  font-size: 12px;
}

/* Маленькие экраны */
@media (max-width: 360px) {
  .hero-content h1 {
    font-size: 24px;
  }

  .advantage {
    font-size: 9px;
  }

  .balance-value strong {
    font-size: 33px;
  }

  .product-quantity {
    font-size: 24px;
  }

  .category-card-title {
    font-size: 15px;
  }
}


.modal-panel {
  position: relative;
  isolation: isolate;
}

.modal-close {
  position: absolute !important;
  top: 10px !important;
  right: 12px !important;
  z-index: 9999 !important;
  width: 42px !important;
  height: 42px !important;
  display: grid !important;
  place-items: center !important;
  padding: 0 !important;
  line-height: 1 !important;
  font-size: 29px !important;
  color: #fff !important;
  background: #292033 !important;
  border: 1px solid rgba(255,255,255,.3) !important;
  border-radius: 13px !important;
  box-shadow: 0 4px 15px rgba(0,0,0,.35) !important;
  cursor: pointer;
}

/* ==========================================
   GOLD STAR — CATALOG PRODUCT LAYOUT
   Compact Stars, 3-column Gifts, Premium rows
========================================== */

/* Telegram Stars: compact horizontal rows */
#products.products-category-stars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}



#products .stars-product-row {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 9px;
  width: 100%;
  min-height: 54px;
  padding: 8px 10px;
  border-radius: 12px;
  text-align: left;
}

#products .stars-product-icon {
  display: inline-flex;
  flex: 0 0 23px;
  width: 23px;
  height: 23px;
  align-items: center;
  justify-content: center;
  background: none;
  border: 0;
  box-shadow: none;
  font-size: 19px;
  line-height: 1;
}

#products .stars-product-info {
  display: flex;
  flex: 1 1 auto;
  min-width: 0;
  align-items: center;
}

#products .stars-product-quantity {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  font-size: 13px;
  line-height: 1.25;
  font-weight: 800;
}

#products .stars-product-price {
  flex: 0 0 auto;
  padding: 5px 8px;
  border: 1px solid rgba(255,255,255,.16);
  border-radius: 8px;
  color: #fff;
  background: rgba(255,255,255,.10);
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
}

/* Popular badge sits directly beside 250 Stars */
#products .product-popular-label {
  position: static;
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  margin: 0;
  padding: 0;
  color: #42d985;
  font-size: 9px;
  line-height: 1.2;
  font-weight: 900;
  white-space: nowrap;
}

/* Gifts: compact three-column product grid */
#products.products-category-gifts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

#products .gift-product-card {
  min-width: 0;
  min-height: 112px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 10px 6px;
  text-align: center;
  border-radius: 14px;
}
#products .gift-product-art {
  min-height: 42px;
  display: grid;
  place-items: center;
  font-size: 32px;
  line-height: 1;
  filter: drop-shadow(0 5px 8px rgba(0,0,0,.24));
  animation: goldStarGiftFloat 2.8s ease-in-out infinite;
}

#products .gift-product-card:nth-child(3n + 2) .gift-product-art {
  animation-delay: -.8s;
}

#products .gift-product-card:nth-child(3n) .gift-product-art {
  animation-delay: -1.5s;
}

#products .gift-product-name {
  width: 100%;
  overflow-wrap: anywhere;
  color: #f5efff;
  font-size: 10px;
  line-height: 1.25;
  font-weight: 800;
}

#products .gift-product-price {
  display: inline-flex;
  max-width: 100%;
  align-items: center;
  justify-content: center;
  padding: 5px 6px;
  border: 1px solid rgba(255,255,255,.15);
  border-radius: 7px;
  color: #fff;
  background: rgba(255,255,255,.09);
  font-size: 10px;
  line-height: 1.2;
  font-weight: 800;
  white-space: nowrap;
}

@keyframes goldStarGiftFloat {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-3px); }
}
/* Premium: horizontal product rows */
#products.products-category-premium {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

#products .premium-product-row {
  min-height: 68px;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 11px;
  border-radius: 14px;
}

#products .premium-product-icon {
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  font-size: 27px;
}

#products .premium-product-info {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

#products .premium-product-name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  font-size: 12px;
  line-height: 1.3;
  font-weight: 800;
}

/* Best-value badge sits beside Premium 12 title */
#products .premium-best-label {
  position: static;
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  width: fit-content;
  margin: 0;
  padding: 0;
  color: #42d985;
  font-size: 9px;
  line-height: 1.2;
  font-weight: 900;
  white-space: nowrap;
}

#products .premium-product-duration {
  color: #aa9dbd;
  font-size: 10px;
  line-height: 1.3;
}

#products .premium-product-price {
  flex: 0 0 auto;
  padding: 6px 8px;
  border: 1px solid rgba(255,255,255,.16);
  border-radius: 8px;
  color: #fff;
  background: rgba(255,255,255,.10);
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
}

@media (max-width: 380px) {
  #products .stars-product-row {
    min-height: 52px;
    padding: 7px 8px;
  }
  #products .stars-product-price {
    padding: 5px 6px;
    font-size: 10px;
  }
  #products .stars-product-quantity {
    font-size: 12px;
  }
  #products.products-category-gifts {
    gap: 6px;
  }
  #products .gift-product-card {
    min-height: 105px;
    padding: 8px 4px;
  }
  #products .gift-product-art {
    font-size: 29px;
  }
  #products .gift-product-name,
  #products .gift-product-price {
    font-size: 9px;
  }
}

/* Old decorative star marks are intentionally not used in product rows */
#products .product-star-marks,
#products .stars-product-marks,
#products .gold-star-shape,
#products .gold-star-crack {
  display: none !important;
}

/* ==========================================
   GOLD STAR — PURCHASE MODAL CONTROLS
   Fix native grey button appearance in Telegram WebView
========================================== */

.modal-panel:has(.purchase-sheet) {
  padding: 27px 18px 34px;
}

.purchase-sheet {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 0;
  min-width: 0;
}

.purchase-sheet .purchase-visual {
  display: block;
  margin: 0 0 4px;
  font-size: 25px;
  line-height: 1.25;
}

.purchase-sheet .purchase-product-name,
.purchase-sheet .purchase-description {
  display: block;
  color: #f7f1ff;
  font-size: 15px;
  line-height: 1.5;
}

.purchase-sheet .purchase-product-name {
  font-weight: 600;
}

.purchase-sheet .purchase-description {
  margin-bottom: 8px;
  color: #d0c3df;
}

.purchase-sheet > label {
  display: block;
  margin: 9px 0 2px;
  color: #f0e9f8;
  font-size: 13px;
  line-height: 1.4;
  font-weight: 700;
}

.purchase-sheet input:not([type="hidden"]) {
  display: block;
  width: 100%;
  min-height: 48px;
  margin: 7px 0 8px;
  padding: 0 14px;
  border: 1px solid rgba(190,139,255,.28);
  border-radius: 13px;
  color: #fff;
  background: #100b18;
  font: inherit;
  font-size: 14px;
  outline: none;
}

.purchase-sheet input:not([type="hidden"]):focus {
  border-color: #bd83ff;
  box-shadow: 0 0 0 3px rgba(155,85,255,.14);
}

.purchase-sheet .self-recipient-button {
  appearance: none;
  -webkit-appearance: none;
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 34px;
  margin: 0 0 8px;
  padding: 0 15px;
  border: 1px solid rgba(190,139,255,.38);
  border-radius: 10px;
  color: #eadcff;
  background: rgba(155,85,255,.16);
  font: inherit;
  font-size: 12px;
  font-weight: 800;
  line-height: 1;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.05);
}

.purchase-sheet .self-recipient-button:active {
  background: rgba(155,85,255,.28);
  transform: scale(.97);
}

.purchase-sheet .purchase-summary-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 7px;
  color: #d7cce3;
  font-size: 13px;
  line-height: 1.45;
}

.purchase-sheet .purchase-summary-row strong {
  color: #fff;
  font-weight: 800;
  text-align: right;
}

.purchase-sheet .purchase-balance-row {
  margin-top: 2px;
}

.purchase-sheet .purchase-shortage {
  margin-top: 5px;
  color: #ffb3a9;
  font-size: 12px;
  font-weight: 700;
}

.purchase-sheet .purchase-buy-button {
  min-height: 52px;
  margin-top: 14px;
  border-radius: 14px;
  font-size: 14px;
}

.purchase-sheet .purchase-topup-button {
  appearance: none;
  -webkit-appearance: none;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 44px;
  margin: 8px 0 0;
  padding: 9px 12px;
  border: 1px solid rgba(190,139,255,.42);
  border-radius: 12px;
  color: #f1e7ff;
  background: linear-gradient(110deg,rgba(155,85,255,.22),rgba(193,138,255,.12));
  font: inherit;
  font-size: 13px;
  font-weight: 800;
  line-height: 1.35;
  text-align: center;
  white-space: normal;
}

.purchase-sheet .purchase-topup-button:active {
  background: rgba(155,85,255,.3);
  transform: scale(.99);
}

.purchase-sheet .purchase-note {
  margin: 14px 0 0;
  color: #a99bb9;
  font-size: 12px;
  line-height: 1.65;
}

/* Обновлённая история операций */
.history-item {
  display: block;
  padding: 14px;
}
.history-item-main,
.history-item-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.history-item-main strong {
  min-width: 0;
  margin: 0;
  font-size: 13px;
  line-height: 1.4;
}
.history-amount {
  flex: 0 0 auto;
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  white-space: nowrap;
}
.history-item-meta {
  margin-top: 9px;
  flex-wrap: wrap;
}
.history-item-meta > span:first-child {
  font-size: 11px;
  color: #aa9bbd;
}
.history-status {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 4px 8px;
  font-size: 10px;
  font-weight: 700;
  background: rgba(255,255,255,.08);
  color: #d9d0e5;
}
.history-status.pending,
.history-status.processing {
  color: #ffd36e;
  background: rgba(244,198,94,.12);
}
.history-status.approved,
.history-status.confirmed,
.history-status.paid,
.history-status.delivered,
.history-status.completed {
  color: #55df98;
  background: rgba(66,217,133,.12);
}
.history-status.rejected,
.history-status.cancelled,
.history-status.refunded,
.history-status.failed {
  color: #ff8585;
  background: rgba(255,100,100,.12);
}
.purchase-receipt-qr {
  text-align: center;
  margin: 22px auto;
}

.heart-qr-frame {
  position: relative;
  width: 200px;
  height: 190px;
  margin: 0 auto 12px;
}

.heart-qr-outline {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  filter: drop-shadow(0 0 9px rgba(244, 198, 94, .25));
}

.heart-qr-code {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -43%);
  padding: 5px;
  background: #fff;
  border-radius: 9px;
  line-height: 0;
}

.heart-qr-code img {
  display: block;
  width: 140px;
  height: 140px;
}

.purchase-receipt-qr a {
  display: inline-block;
  margin-top: 7px;
  color: #f4c65e;
  text-decoration: none;
  font-weight: 700;
}


/* Gold Star updates: details status, Telegram profile photo and payment sheet */
.history-detail-status-row {
  display:flex; align-items:center; justify-content:space-between; gap:12px;
  padding:13px 0; border-bottom:1px solid rgba(255,255,255,.09);
}
.history-detail-status-row > span { color:var(--muted); font-size:12px; }
.history-detail-status {
  display:inline-flex; align-items:center; justify-content:center; max-width:65%;
  padding:7px 12px; border-radius:999px; font-size:11px; line-height:1.3;
  text-align:center; background:rgba(255,255,255,.08); color:#e7dff0;
}
.history-detail-status.pending { color:#ffd45f; background:rgba(255,196,55,.14); border:1px solid rgba(255,196,55,.28); }
.history-detail-status.processing { color:#ffb45f; background:rgba(255,151,55,.14); border:1px solid rgba(255,151,55,.28); }
.history-detail-status.success { color:#55e49a; background:rgba(55,220,135,.14); border:1px solid rgba(55,220,135,.28); }
.history-detail-status.danger { color:#ff8585; background:rgba(255,95,95,.14); border:1px solid rgba(255,95,95,.28); }

.profile-avatar { overflow:hidden; position:relative; }
.profile-avatar.has-photo { background:#21152f; color:transparent; }
.profile-avatar img { display:block; width:100%; height:100%; object-fit:cover; border-radius:inherit; }
.profile-handle { margin-top:4px; color:#c18aff; font-size:10px; overflow-wrap:anywhere; }

.topup-payment-sheet { display:flex; flex-direction:column; gap:13px; }
.topup-payment-intro { text-align:center; padding:5px 2px 12px; }
.topup-step-label { color:#bda9d2; font-size:10px; font-weight:800; letter-spacing:1.1px; }
.topup-payment-intro h4 { margin:8px 0 5px; font-size:16px; font-weight:800; }
.topup-total { font-size:29px; font-weight:800; letter-spacing:-.7px; }
.topup-total span { font-size:14px; color:#c5b8d3; }
.topup-copy-amount, .topup-copy-button {
  margin-top:8px; padding:9px 13px; border-radius:10px; color:#f4c65e;
  background:rgba(244,198,94,.10); border:1px solid rgba(244,198,94,.28);
  font-size:11px; font-weight:800;
}
.topup-requisites-card {
  padding:16px; border-radius:17px; background:linear-gradient(145deg,#241832,#171020);
  border:1px solid rgba(193,138,255,.24);
}
.topup-card-heading { display:flex; align-items:center; gap:8px; color:#d6c4e8; font-size:11px; font-weight:800; text-transform:uppercase; letter-spacing:.7px; }
.topup-card-symbol {
  display:grid; place-items:center; width:28px; height:28px; border-radius:9px;
  color:#25172c; background:linear-gradient(145deg,#fff0b7,#e5ad45); font-size:15px;
}
.topup-card-number { margin-top:14px; font-size:clamp(18px,5vw,23px); font-weight:800; letter-spacing:1px; overflow-wrap:anywhere; }
.topup-card-no-number { font-size:13px; font-weight:600; white-space:pre-wrap; }
.topup-recipient {
  display:flex; justify-content:space-between; gap:12px; margin-top:15px; padding-top:12px;
  border-top:1px solid rgba(255,255,255,.09); font-size:11px;
}
.topup-recipient span { color:#aa9dbd; }
.topup-recipient b { text-align:right; }
.topup-credit-confirmation {
  display:flex; align-items:center; gap:11px; padding:13px; border-radius:14px;
  color:#5ce49b; background:rgba(50,210,125,.10); border:1px solid rgba(50,210,125,.24);
}
.topup-credit-check {
  display:grid; place-items:center; flex:0 0 30px; width:30px; height:30px;
  border-radius:50%; color:#092617; background:#55df98; font-weight:900;
}
.topup-credit-confirmation div { display:flex; flex-direction:column; gap:3px; font-size:11px; }
.topup-credit-confirmation b { font-size:16px; }
.topup-payment-note, .topup-receipt-instruction { margin:0; color:#b9abc9; font-size:11px; line-height:1.55; }
.topup-click-link {
  display:block; padding:13px; border-radius:13px; text-align:center; text-decoration:none;
  color:#fff; background:linear-gradient(135deg,#2688e8,#1264bd); font-size:13px; font-weight:800;
}
.topup-receipt-button, .topup-close-button { width:100%; }

/* Gold Star product detail and top-up refinements */
.purchase-visual {
  display: grid;
  place-items: center;
  width: 100%;
  min-height: 176px;
  margin: 0 auto 12px;
  overflow: hidden;
  border-radius: 20px;
  background: radial-gradient(circle at 50% 42%, rgba(155,85,255,.20), rgba(23,16,32,.05) 68%);
}
.purchase-visual img {
  display: block;
  width: min(100%, 210px);
  height: 176px;
  object-fit: contain;
  filter: drop-shadow(0 12px 22px rgba(0,0,0,.28));
}
.purchase-visual span {
  display: block;
  font-size: 104px;
  line-height: 1;
  filter: drop-shadow(0 10px 20px rgba(0,0,0,.25));
}
.recipient-input-row {
  display: flex;
  align-items: stretch;
  gap: 8px;
  width: 100%;
}
.purchase-sheet .recipient-input-row input {
  flex: 1 1 auto;
  min-width: 0;
  margin: 7px 0 8px;
}
.purchase-sheet .recipient-input-row .self-recipient-button {
  flex: 0 0 auto;
  align-self: stretch;
  min-height: 48px;
  margin: 7px 0 8px;
  padding: 0 16px;
  border-radius: 13px;
  font-size: 13px;
}
.topup-value-row, .topup-card-value-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.topup-value-row .topup-copy-amount,
.topup-card-value-row .topup-copy-button {
  flex: 0 0 auto;
  margin-top: 0;
  min-height: 38px;
  padding: 0 12px;
}
.topup-card-value-row { margin-top: 12px; }
.topup-card-value-row .topup-card-number {
  min-width: 0;
  margin-top: 0;
  overflow-wrap: anywhere;
}
.topup-cancel-button {
  width: 100%;
  min-height: 52px;
  padding: 13px 16px;
  border: 1px solid rgba(255,105,125,.38);
  border-radius: 15px;
  color: #ffdce2;
  background: linear-gradient(135deg, rgba(184,54,82,.28), rgba(112,29,56,.30));
  font: inherit;
  font-size: 14px;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.05);
}
.topup-cancel-button:disabled { opacity: .6; }
.topup-receipt-button { min-height: 54px; border-radius: 15px; }
@media (max-width: 380px) {
  .purchase-visual { min-height: 150px; }
  .purchase-visual img { height: 150px; }
  .purchase-visual span { font-size: 88px; }
  .topup-card-value-row { align-items: flex-start; flex-direction: column; }
}

/* Full-height purchase receipt and raised payment-requisites sheets */
.modal:has(.purchase-success),
.modal:has(.topup-payment-sheet) {
  align-items: flex-start;
  padding: max(8px, env(safe-area-inset-top)) 0 max(8px, env(safe-area-inset-bottom));
  overflow-y: auto;
}
.modal-panel:has(.purchase-success),
.modal-panel:has(.topup-payment-sheet) {
  width: min(100%, 520px);
  max-height: calc(100dvh - max(16px, env(safe-area-inset-top)) - max(8px, env(safe-area-inset-bottom)));
  min-height: min(94dvh, 760px);
  margin: 0 auto;
  border-radius: 22px;
  overflow-y: auto;
  padding-top: 22px;
  padding-bottom: max(18px, env(safe-area-inset-bottom));
}
.modal-panel:has(.purchase-success) .purchase-receipt-qr {
  margin: 10px auto 12px;
}
.modal-panel:has(.purchase-success) .purchase-success-visual {
  margin-top: 0;
}
.modal-panel:has(.topup-payment-sheet) {
  min-height: 0;
  justify-content: flex-start;
}
.topup-payment-sheet { gap: 9px; }
.topup-payment-intro { padding: 0 2px 5px; }
.topup-requisites-card { padding: 13px; }

/* Gold Star — refined product, payment and purchase receipt modals */
.purchase-sheet .purchase-visual {
  margin-top: 10px;
  margin-bottom: 10px;
  min-height: 190px;
}
.purchase-sheet .purchase-visual img,
.purchase-sheet .purchase-visual span {
  animation: gsStickerFloat 3.2s ease-in-out infinite;
  transform-origin: 50% 60%;
}
.purchase-sheet .purchase-visual span {
  display: inline-block;
}
.purchase-success-visual {
  display: grid;
  place-items: center;
  min-height: 150px;
  margin: 4px auto 12px;
  color: #fff;
  font-size: 112px;
  line-height: 1;
  text-align: center;
}
.purchase-success-visual img {
  display: block;
  width: min(190px, 58vw);
  height: 165px;
  object-fit: contain;
  filter: drop-shadow(0 12px 24px rgba(0,0,0,.3));
  animation: gsStickerFloat 3.2s ease-in-out infinite;
}
.purchase-success-visual:not(:has(img)) {
  animation: gsStickerFloat 3.2s ease-in-out infinite;
}
.purchase-receipt-status {
  color: #ffd45f;
  font-weight: 800;
}
.purchase-success .purchase-status {
  margin: 18px 0 12px;
  padding: 13px 14px;
  border: 1px solid rgba(244,198,94,.28);
  border-radius: 14px;
  color: #ffe5a0;
  background: linear-gradient(110deg, rgba(244,198,94,.15), rgba(155,85,255,.10));
  font-weight: 800;
  text-align: center;
}
.topup-requisites-card .topup-card-value-row {
  margin-top: 0;
}
.topup-requisites-card .topup-card-number {
  margin-top: 0;
}
.topup-card-value-row .topup-copy-button {
  min-width: 112px;
}
@keyframes gsStickerFloat {
  0%, 100% { transform: translateY(0) scale(1); }
  50% { transform: translateY(-7px) scale(1.035); }
}
@media (prefers-reduced-motion: reduce) {
  .purchase-sheet .purchase-visual img,
  .purchase-sheet .purchase-visual span,
  .purchase-success-visual,
  .purchase-success-visual img {
    animation: none !important;
  }
}


/* В окне созданной заявки оставляем действия внутри самой формы. */
.modal-panel:has(.topup-payment-sheet) .modal-close {
  display: none !important;
}


/* Gold Star secure admin panel */
.admin-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:16px 0}
.admin-tabs button,.admin-refresh,.admin-product-edit button{border:1px solid rgba(193,138,255,.25);border-radius:10px;padding:10px 8px;color:#f4eaff;background:#241832;font:inherit;font-size:11px;font-weight:800}
.admin-tabs button:active,.admin-refresh:active{background:#39234f}
.admin-stat-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.admin-stat-grid>div{display:flex;flex-direction:column;gap:6px;min-width:0;padding:12px;border:1px solid rgba(193,138,255,.16);border-radius:13px;background:#171020}
.admin-stat-grid small,.admin-product-copy small,.admin-record-list small{color:#a99bb9;font-size:10px;line-height:1.4}
.admin-stat-grid b{font-size:14px;overflow-wrap:anywhere;color:#fff}
.admin-note{color:#b9abc9;font-size:11px;line-height:1.5;margin:13px 0}
.admin-product-list,.admin-record-list{display:flex;flex-direction:column;gap:8px;max-height:48vh;overflow:auto}
.admin-product-row,.admin-record-list>div{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:11px;border:1px solid rgba(193,138,255,.15);border-radius:12px;background:#171020}
.admin-product-copy{display:flex;flex-direction:column;gap:4px;min-width:0}
.admin-product-copy b,.admin-record-list b{font-size:12px;color:#fff}
.admin-product-edit{display:flex;flex-direction:column;align-items:flex-end;gap:6px;flex:0 0 auto}
.admin-product-edit strong{font-size:11px;white-space:nowrap}
.admin-product-edit button{padding:7px 10px}
.admin-record-list>div{align-items:flex-start;flex-direction:column;gap:5px}
.admin-record-list span{font-size:11px;color:#e4d9ee;overflow-wrap:anywhere}
.admin-table-wrap{max-height:48vh;overflow:auto}
.admin-table{width:100%;border-collapse:collapse;font-size:10px}
.admin-table th,.admin-table td{padding:8px 5px;text-align:left;border-bottom:1px solid rgba(255,255,255,.08);vertical-align:top}
.admin-table td small{display:block;color:#a99bb9;font-size:9px}
.admin-price-form{display:flex;flex-direction:column;gap:10px}
.admin-price-form p{color:#d8c9e8;font-size:13px}
.admin-price-form label{font-size:12px;color:#b9abc9}
.admin-price-form input{width:100%;min-height:46px;padding:10px 12px;border:1px solid rgba(193,138,255,.3);border-radius:12px;background:#100b18;color:#fff;font:inherit}
.admin-refresh{width:100%;margin-top:12px;min-height:42px}


/* Оригинальные анимации Telegram Gifts */
.gift-product-art[data-gift-animation] {
  width: 100%;
  height: 86px;
  min-height: 86px;
  display: grid;
  place-items: center;
  filter: none;
  animation: none;
}
.gift-product-art[data-gift-animation] svg {
  width: 86px !important;
  height: 86px !important;
  display: block;
}
.gift-modal-animation {
  display: block;
  width: min(220px, 70vw);
  height: 220px;
  margin: 0 auto 8px;
}
.gift-modal-animation svg {
  width: 100% !important;
  height: 100% !important;
}
.purchase-visual:has(.gift-modal-animation) {
  min-height: 220px;
  display: grid;
  place-items: center;
    }


/* GOLD STAR — iOS-inspired floating Liquid Glass navigation */
.bottom-nav {
  position: fixed;
  z-index: 20;
  left: 50%;
  bottom: calc(11px + env(safe-area-inset-bottom));
  transform: translateX(-50%);
  width: calc(100% - 24px);
  max-width: 496px;
  min-height: 72px;
  padding: 7px 7px;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  align-items: stretch;
  gap: 3px;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,.22);
  border-radius: 25px;
  background:
    linear-gradient(145deg, rgba(255,255,255,.16), rgba(255,255,255,.035) 42%, rgba(120,83,164,.12)),
    rgba(29, 22, 41, .58);
  -webkit-backdrop-filter: blur(30px) saturate(185%);
  backdrop-filter: blur(30px) saturate(185%);
  box-shadow:
    0 12px 34px rgba(0,0,0,.38),
    0 2px 8px rgba(0,0,0,.22),
    inset 0 1px 0 rgba(255,255,255,.24),
    inset 0 -1px 0 rgba(255,255,255,.055);
  isolation: isolate;
}

.bottom-nav::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  background:
    radial-gradient(ellipse at 12% 0%, rgba(255,255,255,.20), transparent 36%),
    radial-gradient(ellipse at 88% 100%, rgba(155,85,255,.15), transparent 42%);
}

.nav-item {
  position: relative;
  z-index: 0;
  min-width: 0;
  min-height: 56px;
  padding: 5px 1px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border-radius: 18px;
  background: transparent;
  color: rgba(239,231,249,.68);
  text-shadow: none;
  transition: color .2s ease, background .2s ease, transform .2s ease;
  -webkit-tap-highlight-color: transparent;
}

.nav-item::before {
  content: "";
  position: absolute;
  z-index: -1;
  inset: 1px 2px;
  border-radius: 16px;
  opacity: 0;
  background: linear-gradient(145deg, rgba(255,255,255,.20), rgba(181,132,255,.12));
  border: 1px solid rgba(255,255,255,.13);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.13), 0 2px 8px rgba(0,0,0,.10);
  transition: opacity .2s ease;
}

.nav-item span {
  width: 23px;
  height: 23px;
  display: grid;
  place-items: center;
  font-size: 19px;
  line-height: 1;
}

.nav-item span svg {
  display: block;
  width: 21px;
  height: 21px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  filter: drop-shadow(0 1px 2px rgba(0,0,0,.18));
}

.nav-item small {
  max-width: 100%;
  overflow: hidden;
  color: inherit;
  font-size: 9px;
  line-height: 1.15;
  font-weight: 700;
  letter-spacing: -.1px;
  white-space: nowrap;
}

.nav-item.active {
  color: #ffe4a0;
  text-shadow: 0 0 12px rgba(244,198,94,.22);
}

.nav-item.active::before {
  opacity: 1;
}

.nav-item.active span svg {
  filter: drop-shadow(0 0 5px rgba(244,198,94,.24));
}

.nav-item:active {
  transform: scale(.94);
}

@media (max-width: 360px) {
  .bottom-nav {
    width: calc(100% - 16px);
    bottom: calc(8px + env(safe-area-inset-bottom));
    min-height: 68px;
    padding: 6px 5px;
    border-radius: 22px;
    gap: 1px;
  }
  .nav-item {
    gap: 3px;
    border-radius: 15px;
  }
  .nav-item span,
  .nav-item span svg {
    width: 20px;
    height: 20px;
  }
  .nav-item small {
    font-size: 8px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .nav-item,
  .nav-item::before {
    transition: none;
  }
}

/* GOLD STAR — compact glass category cards and smaller floating navigation */
.category-showcase {
  gap: 9px;
  margin-bottom: 18px;
}

.category-card {
  min-height: 112px;
  padding: 11px;
  border-radius: 16px;
  border-color: rgba(220, 197, 255, .16);
  background: linear-gradient(145deg, rgba(255,255,255,.075), rgba(255,255,255,.018) 48%),
              linear-gradient(145deg, #241831, #15101f);
  box-shadow: 0 5px 16px rgba(0,0,0,.15),
              inset 0 1px 0 rgba(255,255,255,.075);
  -webkit-backdrop-filter: blur(16px) saturate(135%);
  backdrop-filter: blur(16px) saturate(135%);
  transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
}

.category-card:active {
  transform: scale(.965);
}

.category-card.active {
  border-color: rgba(255, 224, 157, .42);
  box-shadow: 0 0 16px rgba(244,198,94,.10),
              inset 0 1px 0 rgba(255,255,255,.12);
}

.category-card::before {
  width: 88px;
  height: 88px;
  right: -28px;
  top: -28px;
  filter: blur(25px);
  opacity: .28;
}

.category-stars,
.category-gifts,
.category-premium,
.category-bonuses {
  background: linear-gradient(145deg, rgba(255,255,255,.075), rgba(255,255,255,.018) 48%),
              linear-gradient(145deg, #261b34, #15101f);
}

.category-art {
  top: 7px;
  right: 8px;
  width: 53px;
  height: 53px;
  font-size: 35px;
  filter: drop-shadow(0 3px 8px rgba(0,0,0,.24));
}

.category-gifts .category-art {
  font-size: 33px;
}

.category-card-title {
  max-width: 78%;
  font-size: 13px;
  letter-spacing: -.2px;
}

.category-card-description {
  margin-top: 3px;
  font-size: 9px;
}

.category-card-arrow {
  right: 10px;
  bottom: 9px;
  font-size: 13px;
  opacity: .8;
}

/* Smaller Liquid Glass bottom navigation */
.bottom-nav {
  min-height: 62px;
  padding: 5px 6px;
  gap: 2px;
  border-radius: 22px;
}

.nav-item {
  min-height: 49px;
  padding: 3px 1px 2px;
  gap: 2px;
  border-radius: 15px;
}

.nav-item::before {
  inset: 1px 2px;
  border-radius: 13px;
}

.nav-item span {
  width: 20px;
  height: 20px;
  font-size: 17px;
}

.nav-item span svg {
  width: 18px;
  height: 18px;
}

.nav-item small {
  font-size: 8px;
  line-height: 1.1;
  letter-spacing: -.15px;
}

@media (max-width: 360px) {
  .bottom-nav {
    min-height: 58px;
    padding: 4px 4px;
    border-radius: 20px;
    gap: 1px;
  }

  .nav-item {
    min-height: 46px;
    gap: 2px;
  }

  .nav-item span,
  .nav-item span svg {
    width: 17px;
    height: 17px;
  }

  .nav-item small {
    font-size: 7px;
  }

  .category-card {
    min-height: 104px;
    padding: 10px;
  }

  .category-art {
    width: 47px;
    height: 47px;
    font-size: 31px;
  }
}


/* GOLD STAR — final compact navigation, animated square buttons and catalog heading */
.bottom-nav {
  min-height: 56px;
  padding: 3px 5px;
  gap: 2px;
  border-radius: 19px;
}

.nav-item {
  min-height: 43px;
  padding: 2px 1px;
  gap: 1px;
  border-radius: 13px;
  transition: color .22s ease, background .22s ease, transform .22s cubic-bezier(.2,.8,.2,1), filter .22s ease;
}

.nav-item::before {
  inset: 1px 2px;
  border-radius: 11px;
  transform: scale(.94);
  transition: opacity .22s ease, transform .22s cubic-bezier(.2,.8,.2,1), box-shadow .22s ease;
}

.nav-item span,
.nav-item span svg {
  width: 17px;
  height: 17px;
}

.nav-item span {
  font-size: 15px;
  transition: transform .22s ease;
}

.nav-item small {
  font-size: 7.2px;
  line-height: 1.05;
  letter-spacing: -.18px;
}

.nav-item.active::before {
  transform: scale(1);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.16), 0 3px 10px rgba(155,85,255,.14);
  animation: navSquareIn .28s ease-out both;
}

.nav-item.active span {
  transform: translateY(-1px) scale(1.04);
}

.nav-item:active {
  transform: scale(.91);
  filter: brightness(1.12);
}

@keyframes navSquareIn {
  0% { opacity: .35; transform: scale(.88); }
  70% { opacity: 1; transform: scale(1.035); }
  100% { opacity: 1; transform: scale(1); }
}

.catalog-intro h2 {
  font-family: 'Manrope', 'Segoe UI', sans-serif;
  font-size: clamp(19px, 5vw, 23px);
  line-height: 1.16;
  font-weight: 800;
  letter-spacing: -.75px;
  color: #fff;
  text-wrap: balance;
}

.category-art {
  font-family: 'Segoe UI Emoji', 'Apple Color Emoji', sans-serif;
  line-height: 1;
}

@media (max-width: 360px) {
  .bottom-nav {
    min-height: 52px;
    padding: 3px 4px;
    border-radius: 17px;
  }
  .nav-item {
    min-height: 40px;
    gap: 1px;
    border-radius: 11px;
  }
  .nav-item span,
  .nav-item span svg {
    width: 15px;
    height: 15px;
  }
  .nav-item small {
    font-size: 6.8px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .nav-item,
  .nav-item::before,
  .nav-item span {
    animation: none !important;
    transition: none !important;
  }
}


/* GOLD STAR — final alignment, sticker sizing, clean advantages and unified navigation */
.tgs-sticker {
  display: grid !important;
  place-items: center !important;
  overflow: hidden !important;
  line-height: 0 !important;
}
.tgs-sticker svg {
  display: block !important;
  width: 95% !important;
  height: 95% !important;
  transform: scale(.95);
  transform-origin: center;
}
.stars-product-icon.tgs-sticker,
.premium-product-icon.tgs-sticker {
  width: 42px !important;
  height: 42px !important;
  min-width: 42px !important;
  flex: 0 0 42px !important;
  margin-inline: auto !important;
}
.premium-product-icon.tgs-sticker {
  width: 46px !important;
  height: 46px !important;
  min-width: 46px !important;
  flex-basis: 46px !important;
}

/* Center catalog cards and their inner content consistently. */
.category-card {
  text-align: center;
}
.category-card .category-art,
.category-card .category-card-title,
.category-card .category-card-description {
  justify-self: center;
  text-align: center;
}
#products .gift-product-card {
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
}
#products .gift-product-art,
#products .gift-product-name,
#products .gift-product-price {
  align-self: center;
  text-align: center;
}
#products .premium-product-row {
  align-items: center;
}
#products .premium-product-info,
#products .premium-product-name,
#products .premium-product-duration {
  text-align: center;
}
#products .premium-product-icon {
  display: grid;
  place-items: center;
}
#products .stars-product-row {
  align-items: center;
}
#products .stars-product-info,
#products .stars-product-quantity {
  text-align: center;
}

/* Remove the rectangular frame around the advantages section and its items. */
.advantages,
.advantage {
  border: 0 !important;
  outline: 0 !important;
  box-shadow: none !important;
}
.advantages {
  background: transparent !important;
}

/* One unified rounded bottom navigation panel; no separate square buttons. */
.bottom-nav {
  display: grid !important;
  grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
  align-items: center !important;
  gap: 0 !important;
  min-height: 58px !important;
  padding: 5px 7px !important;
  border-radius: 24px !important;
  overflow: hidden !important;
}
.bottom-nav::before {
  border-radius: inherit !important;
}
.bottom-nav .nav-item {
  min-width: 0 !important;
  min-height: 46px !important;
  padding: 3px 1px !important;
  gap: 2px !important;
  border: 0 !important;
  border-radius: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
}
.bottom-nav .nav-item::before {
  content: none !important;
  display: none !important;
}
.bottom-nav .nav-item.active {
  background: transparent !important;
  box-shadow: none !important;
}
.bottom-nav .nav-item span,
.bottom-nav .nav-item span svg {
  width: 18px !important;
  height: 18px !important;
}
.bottom-nav .nav-item small {
  font-size: 8px !important;
  line-height: 1.05 !important;
  white-space: nowrap !important;
}
.bottom-nav .nav-item:active {
  transform: scale(.96) !important;
}
@media (max-width: 360px) {
  .bottom-nav {
    min-height: 54px !important;
    padding: 4px 5px !important;
    border-radius: 22px !important;
  }
  .bottom-nav .nav-item {
    min-height: 43px !important;
  }
  .bottom-nav .nav-item span,
  .bottom-nav .nav-item span svg {
    width: 16px !important;
    height: 16px !important;
  }
  .bottom-nav .nav-item small {
    font-size: 7px !important;
  }
}


/* Gold Star final polish: smaller bank-card digits and Telegram-like Liquid Glass tab motion. */
.topup-requisites-card .topup-card-number {
  font-size: clamp(16px, 4.25vw, 20px) !important;
  letter-spacing: .65px !important;
  line-height: 1.3 !important;
}
.bottom-nav {
  --nav-index: 0;
  position: fixed !important;
  isolation: isolate !important;
  overflow: hidden !important;
  touch-action: pan-y !important;
  background:
    linear-gradient(145deg, rgba(255,255,255,.19), rgba(255,255,255,.045) 45%, rgba(130,88,180,.16)),
    rgba(25, 19, 37, .64) !important;
  border: 1px solid rgba(255,255,255,.27) !important;
  -webkit-backdrop-filter: blur(34px) saturate(205%) !important;
  backdrop-filter: blur(34px) saturate(205%) !important;
  box-shadow:
    0 14px 38px rgba(0,0,0,.42),
    inset 0 1px 0 rgba(255,255,255,.30),
    inset 0 -1px 0 rgba(255,255,255,.07),
    0 0 22px rgba(173,128,255,.08) !important;
}
.bottom-nav::after {
  content: "" !important;
  position: absolute !important;
  z-index: 0 !important;
  pointer-events: none !important;
  top: 5px !important;
  bottom: 5px !important;
  left: 7px !important;
  width: calc((100% - 14px) / 5) !important;
  border-radius: 19px !important;
  transform: translateX(calc(var(--nav-index) * 100%)) !important;
  transition: transform .38s cubic-bezier(.22, 1, .36, 1), background .25s ease !important;
  background:
    linear-gradient(145deg, rgba(255,255,255,.24), rgba(255,255,255,.08) 55%, rgba(190,145,255,.16)) !important;
  border: 1px solid rgba(255,255,255,.19) !important;
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,.22),
    0 3px 12px rgba(0,0,0,.16),
    0 0 15px rgba(185,140,255,.10) !important;
}
.bottom-nav .nav-item {
  position: relative !important;
  z-index: 1 !important;
  border-radius: 18px !important;
  transition: color .22s ease, transform .22s ease !important;
  -webkit-user-select: none;
  user-select: none;
}
.bottom-nav .nav-item::before {
  display: none !important;
  content: none !important;
}
.bottom-nav .nav-item.active {
  color: #fff0c6 !important;
  text-shadow: 0 0 13px rgba(255,220,150,.32) !important;
}
.bottom-nav .nav-item.active span svg {
  filter: drop-shadow(0 0 6px rgba(255,224,160,.35)) !important;
}
.bottom-nav .nav-item:active {
  transform: scale(.93) !important;
}
@media (prefers-reduced-motion: reduce) {
  .bottom-nav::after, .bottom-nav .nav-item { transition: none !important; }
}


/* Gold Star gift animation alignment */
.products-category-gifts .gift-animation,
.products-category-gifts [data-gift-animation] {
  width: 58px !important;
  height: 58px !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  margin-inline: auto !important;
}
.gift-modal-animation {
  width: 240px !important;
  height: 220px !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  margin: 0 auto !important;
}
.purchase-visual {
  min-height: 238px !important;
  display: grid !important;
  place-items: center !important;
  text-align: center !important;
}
.purchase-visual .gift-modal-animation svg,
.products-category-gifts [data-gift-animation] svg {
  width: 100% !important;
  height: 100% !important;
  display: block !important;
}