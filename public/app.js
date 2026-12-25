"use strict";

const state = {
  lang: localStorage.getItem("cafe-lang") || "tg",
  token: localStorage.getItem("cafe-token") || sessionStorage.getItem("cafe-token") || "",
  me: null,
  cafe: null,
  today: "",
  view: "login",
  tab: "messages",
  params: {},
  cache: emptyCache(),
  filters: {date: "", role: "", waiter: "", table: "", q: ""},
  draft: {note: "", qty: {}},
  form: null,
  receipt: null,
  guest: false,
  net: null,
  modal: null,
  error: "",
  flash: "",
  warning: "",
  busy: false,
  initData: "",
  scrollReset: true,
  theme: localStorage.getItem("cafe-theme") === "dark" ? "dark" : "light",
  settings: false,
  more: false,
  loading: false,
  staffRole: "",
};

let I18N = {};
let seq = 0;

function emptyCache() {
  return {
    staff: [], dishes: [], tables: [], feed: null, overview: null,
    payments: [], admins: [], work: null, notes: [], menu: [], options: [],
  };
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function t(key, vars) {
  let text = Object.prototype.hasOwnProperty.call(I18N, key) ? I18N[key] : key;
  if (vars) {
    for (const [name, value] of Object.entries(vars)) {
      text = text.split("{" + name + "}").join(String(value));
    }
  }
  return text;
}

const BUTTON_ICON = {
  logout: "🚪",
  login_button: "🔑",
  back: "⬅️",
  role_admin: "👤",
  role_staff: "👥",
  role_waiter: "🍽️",
  role_cook: "👨‍🍳",
  role_cashier: "💵",
  notifications: "🔔",
  messages: "💬",
  employees: "👥",
  payroll: "💰",
  oversight: "👀",
  food_menu: "🍲",
  tables: "🪑",
  cafe_name: "🏠",
  access: "🔐",
  today: "📅",
  search: "🔍",
  save: "💾",
  reset_form: "↩️",
  edit: "✏️",
  edit_payment: "✏️",
  record_pay: "💰",
  cancel_order: "❌",
  receipt: "🧾",
  create_table: "➕",
  delete: "🗑️",
  add: "➕",
  ready_now: "✅",
  take_table: "🪑",
  served_btn: "✅",
  new_order: "📝",
  send_bill: "🧾",
  submit_order: "✅",
  cook_take: "👨‍🍳",
  cook_ready: "✅",
  paid_btn: "💵",
  to_guest: "👁️",
  mark_read: "✅",
  cancel: "✖️",
  yes: "✅",
  table_free: "🟢",
  table_busy: "🟠",
  table_bill: "🧾",
};

function label(key, vars) {
  const icon = BUTTON_ICON[key] || "";
  const text = t(key, vars);
  return icon ? icon + " " + text : text;
}

function iconOf(key) {
  return BUTTON_ICON[key] || "";
}

function errorText(code) {
  const key = "error_" + (code || "generic");
  const text = t(key);
  return text === key ? t("error_generic") : text;
}

function formatAmount(value) {
  const minor = Math.round(Number(value) * 100);
  if (!Number.isFinite(minor)) return "0";
  const sign = minor < 0 ? "-" : "";
  const abs = Math.abs(minor);
  const whole = Math.floor(abs / 100);
  const frac = abs % 100;
  if (frac === 0) return sign + whole;
  if (frac % 10 === 0) return sign + whole + "." + (frac / 10);
  return sign + whole + "." + String(frac).padStart(2, "0");
}

function money(value) {
  return formatAmount(value) + " " + t("somoni_word");
}

function loc(obj, prefix) {
  if (!obj) return "";
  const current = String(obj[prefix + "_" + state.lang] || "").trim();
  if (current) return current;
  return String(obj[prefix + "_tg"] || "").trim();
}

function apiBase() {
  return String(window.CAFE_API || "").replace(/\/$/, "");
}

function apiUrl(path) {
  if (/^https?:\/\//.test(path)) return path;
  return apiBase() + path;
}

function dishPhoto(dish) {
  const photo = String((dish && dish.photo) || "");
  if (/^https:\/\/res\.cloudinary\.com\//.test(photo)) {
    if (photo.includes("/image/upload/") && !photo.includes("/image/upload/f_auto")) {
      return photo.replace("/image/upload/", "/image/upload/f_auto,q_auto,c_limit,w_640/");
    }
    return photo;
  }
  if (/^\/img\/(?:soup|tea)\.jpg$/.test(photo)) return photo;
  if (/^\/img\/dishes\/\d+\.(?:jpg|png|webp)$/.test(photo)) return apiUrl(photo);
  return "";
}

function dishThumb(dish, className) {
  const src = dishPhoto(dish);
  if (!src) return `<span class="${className} dish-empty" aria-hidden="true">🍽️</span>`;
  return `<img class="${className}" src="${esc(src)}" alt="" loading="lazy" width="54" height="54">`;
}

function readDishPhoto(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const max = 640;
      const scale = Math.min(1, max / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(img.width * scale));
      canvas.height = Math.max(1, Math.round(img.height * scale));
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      canvas.toBlob((blob) => {
        if (!blob) {
          reject(new Error("photo"));
          return;
        }
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ""));
        reader.onerror = () => reject(new Error("photo"));
        reader.readAsDataURL(blob);
      }, "image/jpeg", 0.82);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("photo"));
    };
    img.src = url;
  });
}

function cafeName() {
  return loc(state.cafe, "name") || "Кафе";
}

function formatTable(label) {
  const value = String(label ?? "").trim();
  if (!value) return t("table");
  const low = value.toLowerCase();
  if (low.startsWith("стол") || low.startsWith("table") || low.startsWith("миз")) return value;
  if (/^\d+$/.test(value)) return t("table") + " " + value;
  return value;
}

function statusText(status) {
  return t("status_" + status);
}

function homeOf() {
  if (!state.me) return "login";
  return state.me.role === "admin" ? "admin" : state.me.role;
}

function isSession(err) {
  return err && err.status === 401 && err.data && err.data.error === "session";
}

function typing() {
  const el = document.activeElement;
  return !!el && ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName);
}

async function api(path, opts = {}) {
  const res = await fetch(apiUrl(path), {
    method: opts.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(state.token ? {Authorization: "Bearer " + state.token} : {}),
    },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || "generic");
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

async function loadI18n(lang) {
  I18N = await api("/api/i18n?lang=" + encodeURIComponent(lang));
}

function keepToken(token) {
  state.token = token || "";
  if (state.token) localStorage.setItem("cafe-token", state.token);
  else localStorage.removeItem("cafe-token");
  sessionStorage.removeItem("cafe-token");
}

function dropSession() {
  keepToken("");
  state.me = null;
  state.view = "login";
  state.cache = emptyCache();
  state.guest = false;
  state.receipt = null;
  state.modal = null;
  state.settings = false;
  state.more = false;
  state.loading = false;
  state.staffRole = "";
}

async function enter(res) {
  localStorage.removeItem("cafe-signed-out");
  keepToken(res.token);
  state.me = res.user;
  state.lang = res.user.language || state.lang;
  localStorage.setItem("cafe-lang", state.lang);
  await loadI18n(state.lang);
  state.view = homeOf();
  state.tab = "messages";
  state.scrollReset = true;
  state.error = "";
  await reloadCurrent();
}

async function reloadCurrent() {
  if (!state.me) return;
  const role = state.me.role;
  if (role === "admin") {
    const filters = state.filters;
    if (state.view === "receipt") return;
    if (state.tab === "messages") {
      const params = new URLSearchParams({
        date: filters.date || state.today,
        role: filters.role || "",
        waiter_id: filters.waiter || "",
        table: filters.table || "",
      });
      state.cache.feed = await api("/api/admin/messages?" + params.toString());
    } else if (state.tab === "staff") {
      state.cache.staff = await api("/api/admin/staff");
    } else if (state.tab === "salary") {
      state.cache.staff = await api("/api/admin/staff");
      state.cache.payments = await api("/api/admin/salary");
    } else if (state.tab === "oversight") {
      const params = new URLSearchParams({date: filters.date || state.today, q: filters.q || ""});
      state.cache.overview = await api("/api/admin/overview?" + params.toString());
    } else if (state.tab === "menu") {
      state.cache.dishes = await api("/api/admin/dishes");
    } else if (state.tab === "tables") {
      state.cache.tables = await api("/api/admin/tables");
    } else if (state.tab === "cafe") {
      state.cafe = await api("/api/cafe");
    } else if (state.tab === "access") {
      state.cache.admins = await api("/api/admin/admins");
    }
    return;
  }
  if (state.view === "alerts") {
    state.cache.notes = await api("/api/notifications");
    return;
  }
  if (state.view === "waiter-order" || state.view === "waiter-menu") state.cache.menu = await api("/api/waiter/menu");
  if (state.view !== "receipt") {
    state.cache.work = await api("/api/work");
    state.me.unread = state.cache.work.unread || 0;
  }
}

async function refresh() {
  const ticket = ++seq;
  try {
    await reloadCurrent();
  } catch (err) {
    if (isSession(err)) {
      dropSession();
      render();
      return;
    }
    state.error = (err.data && err.data.error) || "generic";
  }
  if (ticket !== seq) return;
  state.loading = false;
  if (typing()) return;
  render();
}

function go(view, params) {
  state.view = view;
  state.params = params || {};
  state.error = "";
  state.scrollReset = true;
  state.more = false;
  if (view !== "receipt") state.guest = false;
  const wait = !!(state.me && view !== "receipt");
  state.loading = wait;
  render();
  if (wait) refresh();
}

function setTab(tab) {
  state.tab = tab;
  state.form = null;
  state.view = "admin";
  state.more = false;
  state.error = "";
  state.scrollReset = true;
  state.loading = true;
  render();
  refresh();
}

async function setLang(lang) {
  state.settings = false;
  state.lang = lang;
  localStorage.setItem("cafe-lang", lang);
  state.error = "";
  try {
    await loadI18n(lang);
    if (state.token && state.me) {
      await api("/api/language", {method: "POST", body: {language: lang}});
      state.me.language = lang;
      if (state.view === "receipt" && state.receipt) {
        state.receipt = await api("/api/cashier/receipts/" + state.receipt.id + "/language", {
          method: "POST",
          body: {language: lang},
        });
      } else {
        await reloadCurrent();
      }
    }
  } catch (err) {
    if (isSession(err)) dropSession();
    else state.error = (err.data && err.data.error) || "generic";
  }
  render();
}

function flashLater() {
  const key = state.flash;
  if (!key) return;
  setTimeout(() => {
    if (state.flash === key) {
      state.flash = "";
      render();
    }
  }, 2200);
}

async function run(job) {
  if (state.busy) return;
  state.busy = true;
  state.error = "";
  render();
  try {
    await job();
  } catch (err) {
    if (isSession(err)) dropSession();
    else state.error = (err.data && err.data.error) || "generic";
  } finally {
    state.busy = false;
  }
  render();
  flashLater();
}

function ask(text, action) {
  state.modal = {text, action};
  render();
}

function field(label, inner) {
  return `<label class="field"><span>${label}</span>${inner}</label>`;
}

function options(pairs, current) {
  return pairs.map(([value, label]) => {
    const selected = String(current ?? "") === String(value) ? " selected" : "";
    return `<option value="${esc(value)}"${selected}>${esc(label)}</option>`;
  }).join("");
}

function banners() {
  let html = "";
  if (state.flash) html += `<div class="flash">${esc(t(state.flash))}</div>`;
  if (state.warning) html += `<div class="warn">${esc(t(state.warning))}</div>`;
  if (state.error) html += `<div class="error">${esc(errorText(state.error))}</div>`;
  return html;
}

function settingsPanel() {
  const langs = [["tg", "Тоҷикӣ"], ["ru", "Русский"], ["en", "English"]];
  const themeIcon = state.theme === "dark" ? "☀️" : "🌙";
  const themeLabel = state.theme === "dark"
    ? {tg: "Рушан", ru: "Светлая", en: "Light"}[state.lang] || "Рушан"
    : {tg: "Торик", ru: "Тёмная", en: "Dark"}[state.lang] || "Торик";
  return `<button type="button" class="sheet-dim" data-action="settings" aria-label="close"></button>
  <div class="set-panel">
    <span class="grab"></span>
    ${langs.map(([id, name]) => `<button type="button" class="set-row ${state.lang === id ? "on" : ""}" data-lang="${id}">${name}</button>`).join("")}
    <button type="button" class="set-row" data-action="theme">${themeIcon} ${themeLabel}</button>
  </div>`;
}

function langSwitch() {
  const unread = state.me && state.me.role !== "admin" ? (state.me.unread || 0) : 0;
  const bell = state.me && state.me.role !== "admin"
    ? `<button type="button" class="mini" data-action="alerts" aria-label="${esc(t("notifications"))}">🔔${unread ? `<b>${unread}</b>` : ""}</button>`
    : "";
  return `<div class="langs"><span class="${netClass()}">${esc(netLabel())}</span><div class="gear-wrap">
    <button type="button" class="mini gear ${state.settings ? "on" : ""}" data-action="settings" aria-label="settings">⚙️</button>
    ${state.settings ? settingsPanel() : ""}
  </div>${bell}</div>`;
}

function moreWord() {
  return {tg: "Дигар", ru: "Ещё", en: "More"}[state.lang] || "Дигар";
}

function helloWord() {
  return {tg: "Хуш омадед", ru: "Добро пожаловать", en: "Welcome"}[state.lang] || "Хуш омадед";
}

function staffOnlyWord() {
  return {tg: "Барои кормандон", ru: "Для сотрудников", en: "Staff only"}[state.lang] || "Барои кормандон";
}

function clockWord() {
  return {tg: "Соат", ru: "Время", en: "Time"}[state.lang] || "Соат";
}

function cafePart(options) {
  const lang = state.lang === "en" ? "en-GB" : state.lang === "ru" ? "ru-RU" : "tg-TJ";
  try {
    return new Intl.DateTimeFormat(lang, Object.assign({timeZone: "Asia/Dushanbe"}, options)).format(new Date());
  } catch (err) {
    return new Intl.DateTimeFormat("ru-RU", Object.assign({timeZone: "Asia/Dushanbe"}, options)).format(new Date());
  }
}

function cafeClock() {
  return cafePart({hour: "2-digit", minute: "2-digit", hourCycle: "h23"});
}

function cafeDate() {
  if (state.lang !== "tg") return cafePart({weekday: "long", day: "numeric", month: "long"});
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Dushanbe",
    weekday: "short",
    day: "numeric",
    month: "numeric"
  }).formatToParts(new Date());
  const bit = (type) => parts.find((part) => part.type === type).value;
  const weeks = ["Душанбе", "Сешанбе", "Чоршанбе", "Панҷшанбе", "Ҷумъа", "Шанбе", "Якшанбе"];
  const months = ["январ", "феврал", "март", "апрел", "май", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр"];
  const index = {Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6}[bit("weekday")];
  return weeks[index] + ", " + bit("day") + " " + months[Number(bit("month")) - 1];
}

function dockButton(on, attrs, icon, text) {
  return `<button type="button" class="${on ? "on" : ""}" ${attrs}><span>${icon}</span><small>${esc(text)}</small></button>`;
}

function moreSheet() {
  if (!state.more || !state.me) return "";
  const extra = state.me.role === "admin"
    ? [["salary", "payroll"], ["oversight", "oversight"], ["cafe", "cafe_name"], ["access", "access"]]
    : [];
  const rows = extra.map(([id, key]) =>
    `<button type="button" class="set-row ${state.tab === id ? "on" : ""}" data-action="tab" data-tab="${id}"><span class="mark">${esc(iconOf(key))}</span>${esc(t(key))}</button>`
  ).join("");
  return `<div class="sheet-back"><button type="button" class="sheet-dim" data-action="close-more" aria-label="close"></button>
    <div class="sheet">
      <span class="grab"></span>
      ${rows}
      <button type="button" class="set-row out" data-action="logout"><span class="mark">🚪</span>${esc(t("logout"))}</button>
    </div>
  </div>`;
}

function bottomDock() {
  if (!state.me || state.guest) return "";
  const more = dockButton(false, `data-action="more"`, "⋯", moreWord());
  let buttons = "";
  let cols = "cols-4";
  if (state.me.role === "admin") {
    cols = "cols-5";
    const main = [["messages", "messages"], ["staff", "employees"], ["menu", "food_menu"], ["tables", "tables"]];
    buttons = main.map(([id, key]) => dockButton(
      state.view === "admin" && state.tab === id,
      `data-action="tab" data-tab="${id}"`,
      esc(iconOf(key)),
      t(key)
    )).join("") + more;
  } else if (state.me.role === "waiter") {
    const homeOn = state.view !== "alerts";
    buttons = dockButton(homeOn, `data-action="waiter-home"`, esc(iconOf("role_waiter")), t("role_waiter"))
      + dockButton(state.view === "alerts", `data-action="alerts"`, "🔔", t("notifications"))
      + more;
    cols = "cols-3";
  } else {
    cols = "cols-3";
    const key = state.me.role === "cook" ? "role_cook" : "role_cashier";
    buttons = dockButton(state.view !== "alerts", `data-action="go-home"`, esc(iconOf(key)), t(key))
      + dockButton(state.view === "alerts", `data-action="alerts"`, "🔔", t("notifications"))
      + more;
  }
  return `<nav class="dock ${cols}">${buttons}</nav>${moreSheet()}`;
}

function loginDock() {
  return `<nav class="dock cols-2 login-dock">
    <div><span class="clock">${esc(cafeClock())}</span><small>${esc(clockWord())}</small></div>
    <div><span>☕</span><small>${esc(staffOnlyWord())}</small></div>
  </nav>`;
}

function netClass() {
  if (!navigator.onLine) return "net off";
  if (state.net != null && state.net < 2) return "net slow";
  return "net";
}

function netLabel() {
  if (!navigator.onLine) {
    const text = t("net_offline");
    if (text !== "net_offline") return text;
    return {tg: "Бе интернет", ru: "Нет сети", en: "Offline"}[state.lang] || "Бе интернет";
  }
  if (state.net == null) return "…";
  const n = state.net >= 10 ? String(Math.round(state.net)) : state.net.toFixed(1);
  return t("net_speed", {n});
}

function paintNet() {
  const node = document.querySelector(".net");
  if (!node) return;
  node.textContent = netLabel();
  node.className = netClass();
}

function linkDownlink() {
  const link = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
  return link && link.downlink > 0 ? link.downlink : 0;
}

async function sampleUrl(url) {
  const ctrl = typeof AbortController === "function" ? new AbortController() : null;
  const timer = ctrl ? setTimeout(() => ctrl.abort(), 8000) : null;
  try {
    const started = performance.now();
    const res = await fetch(apiUrl(url), {
      cache: "no-store",
      credentials: "omit",
      referrerPolicy: "no-referrer",
      signal: ctrl ? ctrl.signal : undefined
    });
    if (!res.ok) throw new Error("net");
    const buf = await res.arrayBuffer();
    const seconds = (performance.now() - started) / 1000;
    if (!buf.byteLength || seconds <= 0) throw new Error("net");
    return {mbps: (buf.byteLength * 8) / seconds / 1e6, seconds};
  } finally {
    if (timer) clearTimeout(timer);
  }
}

let netBusy = false;
async function measureSpeed() {
  if (netBusy) return;
  if (!navigator.onLine) {
    state.net = null;
    paintNet();
    return;
  }
  netBusy = true;
  try {
    let sample = null;
    const local = location.hostname === "localhost" || location.hostname === "127.0.0.1";
    const faster = (a, b) => (a && b ? (a.mbps >= b.mbps ? a : b) : (a || b));
    if (!local) {
      try {
        const first = await sampleUrl("/api/speed?bytes=524288&r=" + Date.now());
        const second = await sampleUrl("/api/speed?bytes=524288&r=" + (Date.now() + 1));
        sample = faster(first, second);
        if (sample && sample.seconds < 0.25) {
          sample = faster(sample, await sampleUrl("/api/speed?bytes=1048576&r=" + Date.now()));
        }
      } catch (err) {
        sample = null;
      }
    }
    if (!sample) {
      try {
        await sampleUrl("https://speed.cloudflare.com/__down?bytes=16384&r=" + Date.now());
        const first = await sampleUrl("https://speed.cloudflare.com/__down?bytes=400000&r=" + Date.now());
        const second = await sampleUrl("https://speed.cloudflare.com/__down?bytes=400000&r=" + (Date.now() + 1));
        sample = faster(first, second);
        if (sample && sample.seconds < 0.25) {
          sample = faster(sample, await sampleUrl("https://speed.cloudflare.com/__down?bytes=900000&r=" + Date.now()));
        }
      } catch (err) {
        sample = null;
      }
    }
    if (sample) state.net = sample.mbps;
    else if (linkDownlink()) state.net = linkDownlink();
  } catch (err) {
    if (linkDownlink()) state.net = linkDownlink();
  } finally {
    netBusy = false;
    paintNet();
  }
}
function showHeading() {
  return ["login-admin", "login-staff", "waiter-table", "waiter-order", "waiter-checks", "cook-purchases", "cashier-expenses", "alerts", "receipt"].includes(state.view);
}

function header(title) {
  const team = !!(state.me && state.view === state.me.role && state.me.role !== "admin");
  const who = state.me ? `${t("role_" + state.me.role)} · ${state.me.name}` : "";
  return `<header class="bar">
    <div class="brand">
      <img class="logo" src="/img/logo.jpg" alt="">
      <div class="bar-title">
        <strong>${esc(cafeName())}</strong>
        ${who ? `<small>${esc(who)}</small>` : ""}
      </div>
    </div>
    ${langSwitch()}
    ${title && (showHeading() || team) ? `<h1 class="page-title${team ? " team" : ""}">${esc(title)}</h1>` : ""}
  </header>`;
}

function waiterBar() {
  return "";
}

function adminNav() {
  return "";
}

function shell(title, body) {
  const nav = state.me && state.me.role === "admin" ? adminNav() : waiterBar();
  const docked = !!state.me && !state.guest;
  return `<div class="screen${docked ? " has-dock" : ""}">${header(title)}${nav}${banners()}${body}${bottomDock()}</div>`;
}

function staffRoles(people) {
  const order = ["waiter", "cook", "cashier"];
  const known = new Set(order);
  const groups = order.map((role) => ({
    role,
    people: people.filter((person) => person.role === role)
  })).filter((group) => group.people.length);
  const rest = people.filter((person) => !known.has(person.role));
  if (rest.length) groups.push({role: "staff", people: rest});
  return groups;
}

function roleButtons(groups) {
  return `<div class="picker"><div class="picker-list">${groups.map((group) =>
    `<button type="button" class="picker-row" data-action="pick-role" data-role="${group.role}"><span class="mark">${esc(iconOf("role_" + group.role))}</span><span class="who"><strong>${esc(t("role_" + group.role))}</strong></span></button>`
  ).join("")}</div></div>`;
}

function nameButtons(people) {
  return `<div class="picker"><div class="name-list">${people.map((person) =>
    `<button type="button" class="name-row" data-action="pick-staff" data-id="${person.id}"><span class="mark">${esc(iconOf("role_" + person.role))}</span><strong>${esc(person.name)}</strong></button>`
  ).join("")}</div></div>`;
}

function loginView() {
  if (state.view === "login-admin") {
    return `<div class="screen">${header(t("role_admin"))}${banners()}
      <form data-form="login-admin">
        ${field(t("login_name"), `<input name="login" autocomplete="username" required>`)}
        ${field(t("login_password"), `<input name="password" type="password" autocomplete="current-password" required>`)}
        <button class="primary" type="submit">${esc(label("login_button"))}</button>
      </form>
      <div class="stack"><button type="button" class="ghost" data-action="show-login">${esc(label("back"))}</button></div>
    </div>`;
  }
  if (state.view === "login-staff") {
    const people = state.cache.options || [];
    const groups = staffRoles(people);
    const chosen = groups.find((group) => group.role === state.staffRole);
    return `<div class="screen picker-screen">${header(chosen ? t("role_" + chosen.role) : t("pick_name"))}${banners()}
      ${people.length ? (chosen ? nameButtons(chosen.people) : roleButtons(groups)) : `<p class="empty">${esc(t("no_staff_login"))}</p>`}
      <button type="button" class="picker-back" data-action="${chosen ? "staff-roles" : "show-login"}">${esc(label("back"))}</button>
    </div>`;
  }
  return `<div class="screen has-dock">${header("")}${banners()}
    <section class="greet">
      <div class="greet-copy">
        <p class="greet-hello">${esc(helloWord())}</p>
        <p class="greet-date">${esc(cafeDate())}</p>
      </div>
      <div class="stage"></div>
    </section>
    <div class="menu-home">
      <button type="button" class="tile" data-action="show-admin"><span class="mark">${esc(iconOf("role_admin"))}</span><span class="who"><strong>${esc(t("role_admin"))}</strong></span></button>
      <button type="button" class="tile" data-action="show-staff"><span class="mark">${esc(iconOf("role_staff"))}</span><span class="who"><strong>${esc(t("role_staff"))}</strong></span></button>
    </div>
    <figure class="hero"><img src="/img/hero.jpg" alt=""></figure>
    ${loginDock()}
  </div>`;
}

function msgCard(msg) {
  const bits = [msg.time_text, msg.actor_role_text, msg.actor_name].filter(Boolean).join(" · ");
  const extra = [];
  if (msg.to_text && msg.to_text !== "—") extra.push(t("to") + ": " + msg.to_text);
  if (msg.table_label) extra.push(formatTable(msg.table_label));
  if (msg.order_id) extra.push(t("order_no", {id: msg.order_id}));
  return `<article class="card">
    <div class="meta">${esc(bits)}</div>
    <div class="msg">${esc(msg.text)}</div>
    ${extra.length ? `<div class="meta">${esc(extra.join(" · "))}</div>` : ""}
  </article>`;
}

function messagesView() {
  const feed = state.cache.feed || {messages: [], waiters: []};
  return shell(t("messages"), `
    <p class="hint">${esc(t("msg_readonly"))}</p>
    <form data-form="msg-filters">
      ${field(t("date"), `<input type="date" name="date" value="${esc(state.filters.date || state.today)}">`)}
      <button type="button" class="ghost" data-action="today">${esc(label("today"))}</button>
      ${field(t("filter_role"), `<select name="role">${options([["", t("all")], ["admin", t("role_admin")], ["waiter", t("role_waiter")], ["cook", t("role_cook")], ["cashier", t("role_cashier")]], state.filters.role)}</select>`)}
      ${field(t("filter_waiter"), `<select name="waiter">${options([["", t("all")], ...(feed.waiters || []).map((w) => [w.id, w.name])], state.filters.waiter)}</select>`)}
      ${field(t("filter_table"), `<input name="table" value="${esc(state.filters.table)}" placeholder="${esc(t("filter_table_ph"))}">`)}
      <button class="primary" type="submit">${esc(label("search"))}</button>
    </form>
    ${(feed.messages || []).length ? feed.messages.map(msgCard).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_messages"))}</p>`)}
  `);
}

function staffView() {
  const form = state.form || {};
  const editing = !!form.id;
  return shell(t("employees"), `
    <p class="hint">${esc(t("staff_no_password"))}</p>
    <form data-form="staff" class="card">
      <input type="hidden" name="id" value="${esc(form.id || "")}">
      <strong>${esc(editing ? t("edit_staff") : t("new_staff"))}</strong>
      ${field(t("name"), `<input name="name" value="${esc(form.name || "")}" required>`)}
      ${field(t("role"), `<select name="role">${options([["waiter", t("role_waiter")], ["cook", t("role_cook")], ["cashier", t("role_cashier")]], form.role || "waiter")}</select>`)}
      ${field(t("monthly_salary"), `<input name="salary" inputmode="decimal" value="${esc(form.salary ?? "")}" required>`)}
      ${editing ? field(t("status"), `<select name="active">${options([["1", t("active")], ["0", t("inactive")]], form.active ? "1" : "0")}</select>`) : ""}
      <button class="primary" type="submit">${esc(label("save"))}</button>
      ${editing ? `<div class="stack"><button type="button" class="ghost" data-action="reset-form">${esc(label("reset_form"))}</button></div>` : ""}
    </form>
    ${(state.cache.staff || []).map((person) => `<article class="card ${person.active ? "" : "off"}">
      <div class="row-between"><span class="mark">${esc(iconOf("role_" + person.role))}</span><strong>${esc(person.name)}</strong><span class="chip">${esc(t("role_" + person.role))}</span></div>
      <div class="meta">${esc(t("salary"))}: ${esc(money(person.salary))} · ${esc(person.active ? t("active") : t("inactive"))}</div>
      <div class="meta">${esc(person.telegram_linked ? t("tg_linked") : t("tg_not"))}</div>
      <div class="stack"><button type="button" class="ghost" data-action="edit-staff" data-id="${person.id}">${esc(label("edit"))}</button></div>
    </article>`).join("")}
  `);
}

function salaryView() {
  const form = state.form || {};
  const editing = !!form.id;
  const people = state.cache.staff || [];
  return shell(t("payroll"), `
    <p class="hint">${esc(t("salary_hint"))}</p>
    <form data-form="salary" class="card">
      <input type="hidden" name="id" value="${esc(form.id || "")}">
      <strong>${esc(editing ? t("edit_payment") : t("record_pay"))}</strong>
      ${field(t("role_staff"), `<select name="staff_id" required>${options(people.map((p) => [p.id, p.name]), form.staff_id || "")}</select>`)}
      ${field(t("pay_date"), `<input type="date" name="pay_date" value="${esc(form.pay_date || state.today)}" required>`)}
      ${field(t("pay_amount"), `<input name="amount" inputmode="decimal" value="${esc(form.amount ?? "")}" required>`)}
      ${field(t("pay_note"), `<input name="note" value="${esc(form.note || "")}" placeholder="${esc(t("pay_note_ph"))}">`)}
      <button class="primary" type="submit">${esc(editing ? label("edit_payment") : label("record_pay"))}</button>
      ${editing ? `<div class="stack"><button type="button" class="ghost" data-action="reset-form">${esc(label("reset_form"))}</button></div>` : ""}
    </form>
    <h2>${esc(t("payments"))}</h2>
    ${(state.cache.payments || []).length ? state.cache.payments.map((pay) => `<article class="card">
      <strong>${esc(pay.staff_name)}</strong>
      <div>${esc(pay.pay_date_text)} · ${esc(money(pay.amount))}</div>
      ${pay.note ? `<div class="meta">${esc(pay.note)}</div>` : ""}
      <div class="meta">${esc(t("recorded_by"))}: ${esc(pay.admin_name)}</div>
      <div class="stack"><button type="button" class="ghost" data-action="edit-pay" data-id="${pay.id}">${esc(label("edit"))}</button></div>
    </article>`).join("") : `<p class="empty">${esc(t("no_payments"))}</p>`}
  `);
}

function oversightView() {
  const data = state.cache.overview || {waiters: [], tables: [], receipts: []};
  return shell(t("oversight"), `
    <form data-form="over-filters">
      ${field(t("date"), `<input type="date" name="date" value="${esc(state.filters.date || state.today)}">`)}
      <button type="button" class="ghost" data-action="today">${esc(label("today"))}</button>
      ${field(t("search"), `<input name="q" value="${esc(state.filters.q)}" placeholder="${esc(t("search_ph"))}">`)}
      <button class="primary" type="submit">${esc(label("search"))}</button>
    </form>
    <h2>${esc(t("oversight_waiters"))}</h2>
    ${(data.waiters || []).length ? data.waiters.map((waiter) => `<article class="card">
      <strong>${esc(waiter.name)}</strong>
      <div class="meta">${esc(t("orders_count"))}: ${waiter.orders_count} · ${esc(t("tables_count"))}: ${waiter.tables_count}</div>
      <div>${esc(t("orders_sum"))}: ${esc(money(waiter.total))}</div>
      ${(waiter.orders || []).map((order) => `<div class="card">
        <div class="row-between"><span>${esc(t("order_no", {id: order.id}))}</span><span class="chip st-${order.status}">${esc(order.status_text)}</span></div>
        <div class="meta">${esc(order.time_text)} · ${esc(formatTable(order.table_label))}</div>
        <div>${esc(order.items_text)}</div>
        ${order.note ? `<div class="note">${esc(order.note)}</div>` : ""}
        <div>${esc(money(order.total))}</div>
        ${order.can_cancel ? `<div class="stack"><button type="button" class="danger" data-action="admin-cancel" data-id="${order.id}">${esc(label("cancel_order"))}</button></div>` : ""}
      </div>`).join("")}
    </article>`).join("") : `<p class="empty">${esc(t("no_results"))}</p>`}
    <h2>${esc(t("oversight_tables"))}</h2>
    ${(data.tables || []).map((table) => `<article class="card">
      <strong>${esc(formatTable(table.label))}</strong>
      <div class="meta">${esc(t("who_served"))}: ${esc(table.waiter_name)} · ${esc(table.state_text)}</div>
      <div>${esc(table.items_text || "—")}</div>
      ${table.note ? `<div class="note">${esc(table.note)}</div>` : ""}
      <div>${esc(money(table.total))}</div>
    </article>`).join("")}
    <h2>${esc(t("receipts"))}</h2>
    <p class="hint">${esc(t("receipts_hint"))}</p>
    ${(data.receipts || []).length ? data.receipts.map((rec) => `<article class="card">
      <strong>${esc(t("receipt_no", {id: rec.id}))}</strong>
      <div class="meta">${esc(rec.time_text)} · ${esc(formatTable(rec.table_label))} · ${esc(rec.cafe_name)}</div>
      <div>${esc(money(rec.total))} · ${esc(rec.paid ? t("paid_yes") : t("paid_no"))}</div>
      <div class="meta">${esc(t("language_shown"))}: ${esc(rec.language)}</div>
      <div class="stack"><button type="button" class="ghost" data-action="preview-receipt" data-id="${rec.id}">${esc(label("receipt"))}</button></div>
    </article>`).join("") : `<p class="empty">${esc(t("no_receipts"))}</p>`}
  `);
}

function menuView() {
  const form = state.form || {};
  const editing = !!form.id;
  return shell(t("food_menu"), `
    <p class="hint">${esc(t("menu_hint"))}</p>
    <p class="hint">${esc(t("required_tg"))}</p>
    <form data-form="dish" class="card">
      <input type="hidden" name="id" value="${esc(form.id || "")}">
      <strong>${esc(editing ? t("edit_dish") : t("new_dish"))}</strong>
      ${field(t("name_tg"), `<input name="name_tg" value="${esc(form.name_tg || "")}" required>`)}
      ${field(t("name_ru"), `<input name="name_ru" value="${esc(form.name_ru || "")}">`)}
      ${field(t("name_en"), `<input name="name_en" value="${esc(form.name_en || "")}">`)}
      ${field(t("section_tg"), `<input name="section_tg" value="${esc(form.section_tg || "")}" required>`)}
      ${field(t("section_ru"), `<input name="section_ru" value="${esc(form.section_ru || "")}">`)}
      ${field(t("section_en"), `<input name="section_en" value="${esc(form.section_en || "")}">`)}
      ${field(t("price"), `<input name="price" inputmode="decimal" value="${esc(form.price ?? "")}" required>`)}
      ${field(t("dish_photo"), `${form.photo ? dishThumb(form, "thumb") : ""}<input name="photo" type="file" accept="image/*">`)}
      <p class="hint">${esc(t("photo_hint"))}</p>
      ${field(t("status"), `<select name="active">${options([["1", t("active")], ["0", t("inactive")]], form.active === false ? "0" : "1")}</select>`)}
      <button class="primary" type="submit">${esc(label("save"))}</button>
      ${editing ? `<div class="stack"><button type="button" class="ghost" data-action="reset-form">${esc(label("reset_form"))}</button></div>` : ""}
    </form>
    ${(state.cache.dishes || []).length ? state.cache.dishes.map((dish) => `<article class="card ${dish.active ? "" : "off"}">
      <div class="row-between">${dishThumb(dish, "thumb")}<strong>${esc(loc(dish, "name"))}</strong><span>${esc(money(dish.price))}</span></div>
      <div class="meta">${esc(loc(dish, "section"))} · ${esc(dish.active ? t("active") : t("inactive"))}</div>
      <div class="stack"><button type="button" class="ghost" data-action="edit-dish" data-id="${dish.id}">${esc(label("edit"))}</button></div>
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_dishes"))}</p>`)}
  `);
}

function tablesView() {
  return shell(t("tables"), `
    <p class="hint">${esc(t("tables_hint"))}</p>
    <form data-form="table">
      ${field(t("table_label"), `<input name="label" placeholder="${esc(t("table_label_ph"))}" required>`)}
      <button class="primary" type="submit">${esc(label("create_table"))}</button>
    </form>
    ${(state.cache.tables || []).length ? state.cache.tables.map((table) => `<article class="card">
      <div class="row-between"><strong>${esc(formatTable(table.label))}</strong><span class="chip">${esc(t("table_" + table.status))}</span></div>
      ${table.waiter_name ? `<div class="meta">${esc(table.waiter_name)}</div>` : ""}
      ${table.status === "free" ? `<div class="stack"><button type="button" class="ghost" data-action="delete-table" data-id="${table.id}">${esc(label("delete"))}</button></div>` : ""}
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_tables"))}</p>`)}
  `);
}

function cafeView() {
  const cafe = state.cafe || {};
  return shell(t("cafe_name"), `
    <p class="hint">${esc(t("cafe_hint"))}</p>
    <form data-form="cafe">
      ${field(t("name_tg"), `<input name="name_tg" value="${esc(cafe.name_tg || "")}" required>`)}
      ${field(t("name_ru"), `<input name="name_ru" value="${esc(cafe.name_ru || "")}">`)}
      ${field(t("name_en"), `<input name="name_en" value="${esc(cafe.name_en || "")}">`)}
      <button class="primary" type="submit">${esc(label("save"))}</button>
    </form>
  `);
}

function accessView() {
  return shell(t("access"), `
    <p class="hint">${esc(t("access_hint"))}</p>
    <form data-form="password" class="card">
      <strong>${esc(t("change_password"))}</strong>
      ${field(t("old_password"), `<input name="old_password" type="password" autocomplete="current-password" required>`)}
      ${field(t("new_password"), `<input name="new_password" type="password" autocomplete="new-password" required>`)}
      <button class="primary" type="submit">${esc(label("save"))}</button>
    </form>
    <form data-form="new-admin" class="card">
      <strong>${esc(t("add_admin"))}</strong>
      ${field(t("login_name"), `<input name="login" autocomplete="off" required>`)}
      ${field(t("new_password"), `<input name="password" type="password" autocomplete="new-password" required>`)}
      <button class="primary" type="submit">${esc(label("add"))}</button>
    </form>
    ${(state.cache.admins || []).map((admin) => `<article class="card">${esc(admin.login)}</article>`).join("")}
  `);
}

function workData() {
  return state.cache.work || {tables: [], orders: [], unread: 0};
}

function waiterMenuView() {
  const menu = state.cache.menu || [];
  const groups = new Map();
  for (const dish of menu) {
    const name = loc(dish, "section") || t("section");
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(dish);
  }
  let html = "";
  for (const [name, dishes] of groups) {
    html += `<h2>${esc(name)}</h2>`;
    html += dishes.map((dish) => `<article class="dish-card">
      ${dishThumb(dish, "")}
      <div><strong>${esc(loc(dish, "name"))}</strong><small>${esc(name)}</small></div>
      <b>${esc(money(dish.price))}</b>
    </article>`).join("");
  }
  return shell(t("food_menu"), menu.length ? html : (state.loading ? "" : `<p class="empty">${esc(t("no_dishes"))}</p>`));
}

function waiterView() {
  const orders = workData().orders || [];
  const ready = orders.filter((order) => order.status === "ready");
  const seen = new Set();
  const toSend = orders.filter((order) => order.can_send && !seen.has(order.table_id) && seen.add(order.table_id));
  return shell(t("role_waiter"), `
    ${ready.map((order) => `<article class="card">
      <div class="row-between"><strong>${esc(t("order_no", {id: order.id}))}</strong><span class="chip st-ready">${esc(t("status_ready"))}</span></div>
      <div class="meta">${esc(formatTable(order.table_label))}</div>
      <button type="button" class="primary" data-action="accept-order" data-id="${order.id}">${esc(t("accept_order"))}</button>
    </article>`).join("")}
    ${toSend.map((order) => `<article class="card">
      <div class="meta">${esc(formatTable(order.table_label))}</div>
      <button type="button" class="primary" data-action="send-check" data-id="${order.id}">${esc(t("send_check"))}</button>
    </article>`).join("")}
    <button type="button" class="primary order-start" data-action="open-order">${esc(label("new_order"))}</button>
    <button type="button" class="order-start checks-open" data-action="open-checks">${esc(t("my_checks"))}</button>
    <button type="button" class="ghost order-start" data-action="logout">${esc(label("logout"))}</button>
  `);
}

function waiterChecksView() {
  const checks = workData().receipts || [];
  return shell(t("my_checks"), `
    ${checks.length ? checks.map(checkCard).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_receipts"))}</p>`)}
    <div class="stack"><button type="button" class="ghost" data-action="back" data-view="waiter">${esc(label("back"))}</button></div>
  `);
}

function checkCard(receipt) {
  return `<button type="button" class="person" data-action="open-check" data-id="${receipt.id}">
    <span>${esc(t("receipt_no", {id: receipt.id}))}</span>
    <small>${esc(formatTable(receipt.table_label))} · ${esc(money(receipt.total))}</small>
  </button>`;
}

function tableButton(table) {
  return `<button type="button" class="person" data-action="open-table" data-id="${table.id}">
    <span>${esc(formatTable(table.label))}</span>
    <small>${esc(label("table_" + table.status))} · ${esc(money(table.total || 0))}</small>
  </button>`;
}

function orderBrief(order) {
  return `<article class="card">
    <div class="row-between"><strong>${esc(t("order_no", {id: order.id}))}</strong><span class="chip st-${order.status}">${esc(statusText(order.status))}</span></div>
    <div class="meta">${esc(formatTable(order.table_label))} · ${esc(order.time_text)}</div>
    <div>${esc(money(order.total || 0))}</div>
  </article>`;
}

function waiterTableView() {
  const data = workData();
  const table = (data.tables || []).find((item) => String(item.id) === String(state.params.tableId));
  const orders = (data.orders || []).filter((order) => String(order.table_id) === String(state.params.tableId));
  if (!table) {
    return shell(t("table"), `<p class="empty">${esc(t("no_tables"))}</p>
      <button type="button" class="ghost" data-action="back" data-view="waiter">${esc(label("back"))}</button>`);
  }
  const open = table.status === "busy";
  return shell(formatTable(table.label), `
    <div class="meta">${esc(t("table_" + table.status))} · ${esc(money(table.total || 0))}</div>
    ${table.status === "bill" ? `<p class="hint">${esc(t("at_cashier"))}</p>` : ""}
    ${orders.map((order) => `<article class="card">
      <div class="row-between"><strong>${esc(t("order_no", {id: order.id}))}</strong><span class="chip st-${order.status}">${esc(statusText(order.status))}</span></div>
      <ul class="lines">${(order.items || []).map((item) => `<li class="food-line">${dishThumb(item, "")}<span>${item.qty} × ${esc(loc(item, "name"))} — ${esc(money(item.price * item.qty))}</span></li>`).join("")}</ul>
      ${order.note ? `<div class="note">${esc(order.note)}</div>` : ""}
      <div>${esc(t("line_total"))}: ${esc(money(order.total || 0))}</div>
      <div class="stack">
        ${order.status === "ready" ? `<button type="button" class="primary" data-action="served" data-id="${order.id}">${esc(label("served_btn"))}</button>` : ""}
        ${order.status === "new" ? `<button type="button" class="danger" data-action="cancel-order" data-id="${order.id}">${esc(label("cancel_order"))}</button>` : ""}
      </div>
    </article>`).join("")}
    <div class="stack">
      ${open ? `<button type="button" class="primary" data-action="open-order" data-id="${table.id}">${esc(label("new_order"))}</button>` : ""}
      ${open && orders.length ? `<button type="button" class="ghost" data-action="send-bill" data-id="${table.id}">${esc(label("send_bill"))}</button>` : ""}
      <button type="button" class="ghost" data-action="back" data-view="waiter">${esc(label("back"))}</button>
    </div>
  `);
}

function waiterOrderView() {
  const menu = state.cache.menu || [];
  const groups = new Map();
  for (const dish of menu) {
    const name = loc(dish, "section") || t("section");
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(dish);
  }
  let html = "";
  for (const [name, dishes] of groups) {
    html += `<h2>${esc(name)}</h2>`;
    html += dishes.map((dish) => {
      const qty = state.draft.qty[dish.id] || 0;
      return `<div class="dish">
        ${dishThumb(dish, "dish-photo")}
        <div class="dish-name"><strong>${esc(loc(dish, "name"))}</strong><div class="meta">${esc(money(dish.price))}</div></div>
        <div class="stepper">
          <button type="button" data-action="qty" data-id="${dish.id}" data-dir="-1" aria-label="-">➖</button>
          <span class="qty">${qty}</span>
          <button type="button" data-action="qty" data-id="${dish.id}" data-dir="1" aria-label="+">➕</button>
        </div>
      </div>`;
    }).join("");
  }
  const total = menu.reduce((sum, dish) => sum + (state.draft.qty[dish.id] || 0) * Number(dish.price || 0), 0);
  return shell(t("new_order"), `
    ${field(t("table_number"), `<input data-field="table" inputmode="numeric" value="${esc(state.draft.table || "")}" required>`)}
    ${menu.length ? html : (state.loading ? "" : `<p class="empty">${esc(t("no_dishes"))}</p>`)}
    ${field(t("note"), `<textarea data-field="note" placeholder="${esc(t("note_ph"))}">${esc(state.draft.note || "")}</textarea>`)}
    <div class="card"><div class="meta">${esc(t("total"))}</div><div class="big-sum">${esc(formatAmount(total))}</div><div class="cur">${esc(t("somoni_word"))}</div></div>
    <div class="stack">
      <button type="button" class="primary" data-action="save-order">${esc(label("send_cook"))}</button>
      <button type="button" class="ghost" data-action="back" data-view="waiter">${esc(label("back"))}</button>
    </div>
  `);
}

function cookView() {
  const orders = workData().orders || [];
  return shell(t("role_cook"), `
    ${orders.length ? orders.map((order) => `<article class="card">
      <div class="row-between"><strong>${esc(t("order_no", {id: order.id}))}</strong><span class="chip st-${order.status}">${esc(statusText(order.status))}</span></div>
      <div class="meta">${esc(order.time_text)} · ${esc(formatTable(order.table_label))} · ${esc(t("role_waiter"))}: ${esc(order.waiter_name)}</div>
      <ul class="lines">${(order.items || []).map((item) => `<li class="food-line">${dishThumb(item, "")}<span>${item.qty} × ${esc(loc(item, "name"))}</span></li>`).join("")}</ul>
      ${order.note ? `<div class="note">${esc(t("note_word"))}: ${esc(order.note)}</div>` : ""}
      ${order.cook_name ? `<div class="meta">${esc(t("cook_name"))}: ${esc(order.cook_name)}</div>` : ""}
      <div class="stack">
        ${order.status === "new" || order.status === "kitchen" ? `<button type="button" class="primary" data-action="cook-ready" data-id="${order.id}">${esc(label("cook_ready"))}</button>` : ""}
      </div>
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("empty_kitchen"))}</p>`)}
    <button type="button" class="order-start checks-open" data-action="open-purchases">${esc(t("purchases"))}</button>
  `);
}

function cookPurchasesView() {
  const data = workData();
  const purchases = data.expenses || [];
  return shell(t("purchases"), `
    <form data-form="purchase" class="card">
      <strong>${esc(t("purchases"))}</strong>
      ${field(t("product_name"), `<input name="title" required maxlength="80">`)}
      ${field(t("price"), `<input name="amount" inputmode="decimal" required placeholder="0">`)}
      <button class="primary" type="submit">${esc(label("add"))}</button>
    </form>
    <div class="card sum-card">
      <div class="meta">${esc(t("expense_total"))}</div>
      <div class="big-sum">${esc(formatAmount(data.expense_total || 0))}</div>
      <div class="cur">${esc(t("somoni_word"))}</div>
    </div>
    ${purchases.length ? purchases.map((item) => `<article class="card">
      <div class="row-between"><strong>${esc(item.title)}</strong><b>${esc(money(item.amount))}</b></div>
      <div class="meta">${esc(item.time_text)}</div>
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_expenses"))}</p>`)}
    <div class="stack"><button type="button" class="ghost" data-action="back" data-view="cook">${esc(label("back"))}</button></div>
  `);
}

function cashierView() {
  const tables = workData().tables || [];
  return shell(t("role_cashier"), `
    <h2>${esc(t("bills"))}</h2>
    ${tables.length ? tables.map((table) => `<article class="card bill-card">
      <img class="bill-photo" src="/img/hero.jpg" alt="">
      <div class="meta">${esc(formatTable(table.label))} · ${esc(t("role_waiter"))}: ${esc(table.waiter_name)}</div>
      <div class="big-sum">${esc(formatAmount(table.total))}</div>
      <div class="cur">${esc(t("somoni_word"))}</div>
      <div class="stack">
        <button type="button" class="ghost" data-action="receipt" data-id="${table.id}">${esc(label("receipt"))}</button>
        <button type="button" class="primary pay" data-action="pay" data-id="${table.id}">${esc(label("paid_btn"))}</button>
      </div>
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_bills"))}</p>`)}
    <button type="button" class="order-start checks-open" data-action="open-expenses">${esc(t("expenses"))}</button>
  `);
}

function cashierExpensesView() {
  const data = workData();
  const expenses = data.expenses || [];
  return shell(t("expenses"), `
    <div class="card sum-card">
      <div class="meta">${esc(t("expense_total"))}</div>
      <div class="big-sum">${esc(formatAmount(data.expense_total || 0))}</div>
      <div class="cur">${esc(t("somoni_word"))}</div>
    </div>
    <form data-form="expense" class="card">
      ${field(t("expense_name"), `<input name="title" required maxlength="80">`)}
      ${field(t("price"), `<input name="amount" inputmode="decimal" required placeholder="0">`)}
      <button class="primary" type="submit">${esc(label("add"))}</button>
    </form>
    ${expenses.length ? expenses.map((item) => `<article class="card">
      <div class="row-between"><strong>${esc(item.title)}</strong><b>${esc(money(item.amount))}</b></div>
      <div class="meta">${esc(item.staff_name)} · ${esc(item.time_text)}${item.kind === "purchase" ? " · " + esc(t("purchases")) : ""}</div>
    </article>`).join("") : (state.loading ? "" : `<p class="empty">${esc(t("no_expenses"))}</p>`)}
    <div class="stack"><button type="button" class="ghost" data-action="back" data-view="cashier">${esc(label("back"))}</button></div>
  `);
}

function slip(receipt) {
  return `<article class="slip">
    <img class="slip-logo" src="/img/logo.jpg" alt="">
    <div class="slip-cafe">${esc(receipt.cafe_name || cafeName())}</div>
    <div class="slip-no">${esc(t("receipt_no", {id: receipt.id}))}</div>
    <div class="slip-meta">${esc(receipt.time_text || "")}</div>
    <div class="slip-meta">${esc(formatTable(receipt.table_label))}</div>
    ${receipt.cashier_name ? `<div class="slip-meta">${esc(t("cashier"))}: ${esc(receipt.cashier_name)}</div>` : ""}
    <div class="slip-line"></div>
    <div class="slip-label">${esc(t("total"))}</div>
    <div class="slip-sum">${esc(formatAmount(receipt.total))}</div>
    <div class="slip-cur">${esc(t("somoni_word"))}</div>
  </article>`;
}

function receiptView() {
  if (state.guest && state.receipt) {
    return `<div class="screen"><div class="guest-wrap">
      <button type="button" class="guest-x" data-action="exit-guest" aria-label="${esc(label("back"))}">⬅️</button>
      ${slip(state.receipt)}
    </div></div>`;
  }
  if (!state.receipt) return shell(t("receipt"), `<p class="empty">${esc(t("no_receipts"))}</p>`);
  const role = state.me ? state.me.role : "";
  const back = role === "waiter" ? (state.receiptFrom || "waiter") : role === "cashier" ? "cashier" : "admin";
  return shell(t("receipt"), `
    ${slip(state.receipt)}
    <div class="stack">
      ${role === "cashier" ? `<button type="button" class="primary" data-action="to-guest">${esc(label("to_guest"))}</button>` : ""}
      ${role === "cashier" && !state.receipt.paid ? `<button type="button" class="primary pay" data-action="pay" data-id="${state.receipt.table_id}">${esc(label("paid_btn"))}</button>` : ""}
      <button type="button" class="ghost" data-action="back" data-view="${back}">${esc(label("back"))}</button>
    </div>
  `);
}

function alertsView() {
  const notes = state.cache.notes || [];
  return shell(t("notifications"), `
    ${notes.length ? `<div class="stack"><button type="button" class="ghost" data-action="mark-read">${esc(label("mark_read"))}</button></div>` : ""}
    ${notes.length ? notes.map((note) => `<article class="card ${note.read ? "off" : ""}">
      <div class="meta">${esc(note.time_text)}</div>
      <div class="msg">${esc(note.text)}</div>
    </article>`).join("") : `<p class="empty">${esc(t("no_notifications"))}</p>`}
    <div class="stack"><button type="button" class="ghost" data-action="back" data-view="${esc(homeOf())}">${esc(label("back"))}</button></div>
  `);
}

function screen() {
  if (!state.me) return loginView();
  if (state.view === "alerts") return alertsView();
  if (state.view === "receipt") return receiptView();
  if (state.me.role === "waiter" && state.view === "waiter-table") return waiterTableView();
  if (state.me.role === "waiter" && state.view === "waiter-order") return waiterOrderView();
  if (state.me.role === "waiter" && state.view === "waiter-menu") return waiterMenuView();
  if (state.me.role === "waiter" && state.view === "waiter-checks") return waiterChecksView();
  if (state.me.role === "waiter") return waiterView();
  if (state.me.role === "cook" && state.view === "cook-purchases") return cookPurchasesView();
  if (state.me.role === "cook") return cookView();
  if (state.me.role === "cashier" && state.view === "cashier-expenses") return cashierExpensesView();
  if (state.me.role === "cashier") return cashierView();
  if (state.tab === "staff") return staffView();
  if (state.tab === "salary") return salaryView();
  if (state.tab === "oversight") return oversightView();
  if (state.tab === "menu") return menuView();
  if (state.tab === "tables") return tablesView();
  if (state.tab === "cafe") return cafeView();
  if (state.tab === "access") return accessView();
  return messagesView();
}

function modalBox() {
  if (!state.modal) return "";
  return `<div class="modal-back"><div class="modal" role="dialog">
    <p>${esc(state.modal.text)}</p>
    <div class="row">
      <button type="button" class="ghost" data-action="modal-no">${esc(label("cancel"))}</button>
      <button type="button" class="primary" data-action="modal-yes">${esc(label("yes"))}</button>
    </div>
  </div></div>`;
}

function render() {
  const sig = [state.view, state.tab, state.guest ? 1 : 0, state.me ? state.me.id : 0].join("|");
  const enter = sig !== state.paintSig;
  state.paintSig = sig;
  const y = state.scrollReset ? 0 : window.scrollY;
  document.body.classList.toggle("guest", !!(state.guest && state.view === "receipt"));
  document.title = cafeName();
  document.documentElement.lang = state.lang === "en" ? "en" : state.lang === "ru" ? "ru" : "tg";
  const app = document.getElementById("app");
  app.classList.toggle("enter", enter);
  app.innerHTML = screen() + modalBox();
  mountCup();
  state.scrollReset = false;
  window.scrollTo(0, y);
}

async function applyFilter() {
  state.error = "";
  try {
    await reloadCurrent();
  } catch (err) {
    if (isSession(err)) {
      dropSession();
      render();
      return;
    }
    state.error = (err.data && err.data.error) || "generic";
  }
  render();
}

async function onSubmit(event) {
  const form = event.target;
  if (!(form instanceof HTMLFormElement) || !form.dataset.form) return;
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form).entries());
  const kind = form.dataset.form;
  if (kind === "msg-filters" || kind === "over-filters") {
    state.filters.date = data.date || state.today;
    if (kind === "msg-filters") {
      state.filters.role = data.role || "";
      state.filters.waiter = data.waiter || "";
      state.filters.table = data.table || "";
    } else {
      state.filters.q = data.q || "";
    }
    await applyFilter();
    return;
  }
  if (kind === "login-admin") {
    await run(async () => {
      const res = await api("/api/login/admin", {
        method: "POST",
        body: {login: data.login, password: data.password, language: state.lang},
      });
      await enter(res);
    });
    return;
  }
  await run(async () => {
    if (kind === "staff") {
      const body = {name: data.name, role: data.role, salary: data.salary, active: data.active !== "0"};
      if (data.id) await api("/api/admin/staff/" + data.id, {method: "PATCH", body});
      else await api("/api/admin/staff", {method: "POST", body});
      state.form = null;
      state.flash = "staff_saved";
    } else if (kind === "salary") {
      const body = {staff_id: data.staff_id, pay_date: data.pay_date, amount: data.amount, note: data.note || ""};
      if (data.id) await api("/api/admin/salary/" + data.id, {method: "PATCH", body});
      else await api("/api/admin/salary", {method: "POST", body});
      state.form = null;
      state.flash = "pay_saved";
    } else if (kind === "dish") {
      const body = {
        name_tg: data.name_tg, name_ru: data.name_ru || "", name_en: data.name_en || "",
        section_tg: data.section_tg, section_ru: data.section_ru || "", section_en: data.section_en || "",
        price: data.price, active: data.active !== "0",
      };
      const photoFile = form.querySelector('input[name="photo"]');
      if (photoFile && photoFile.files && photoFile.files[0]) body.photo = await readDishPhoto(photoFile.files[0]);
      if (data.id) await api("/api/admin/dishes/" + data.id, {method: "PATCH", body});
      else await api("/api/admin/dishes", {method: "POST", body});
      state.form = null;
      state.flash = "dish_saved";
    } else if (kind === "table") {
      await api("/api/admin/tables", {method: "POST", body: {label: data.label}});
      state.flash = "table_saved";
    } else if (kind === "cafe") {
      state.cafe = await api("/api/admin/cafe", {
        method: "PUT",
        body: {name_tg: data.name_tg, name_ru: data.name_ru || "", name_en: data.name_en || ""},
      });
      state.flash = "cafe_saved";
    } else if (kind === "password") {
      await api("/api/admin/password", {
        method: "POST",
        body: {old_password: data.old_password, new_password: data.new_password},
      });
      state.flash = "password_changed";
    } else if (kind === "new-admin") {
      await api("/api/admin/admins", {method: "POST", body: {login: data.login, password: data.password}});
      state.flash = "admin_saved";
    } else if (kind === "purchase") {
      await api("/api/cook/purchases", {method: "POST", body: {title: data.title, amount: data.amount}});
      state.flash = "purchase_saved";
    } else if (kind === "expense") {
      await api("/api/cashier/expenses", {method: "POST", body: {title: data.title, amount: data.amount}});
      state.flash = "expense_saved";
    }
    await reloadCurrent();
  });
}

async function onClick(event) {
  if (state.settings && !event.target.closest(".gear-wrap")) {
    state.settings = false;
    if (!event.target.closest("[data-action], [data-lang]")) {
      render();
      return;
    }
  }
  if (event.target.closest("button")) spark(event.clientX, event.clientY);
  const langBtn = event.target.closest("[data-lang]");
  if (langBtn) {
    setLang(langBtn.dataset.lang);
    return;
  }
  const btn = event.target.closest("[data-action]");
  if (!btn) return;
  const action = btn.dataset.action;
  if (action === "settings") {
    state.more = false;
    state.settings = !state.settings;
    render();
    return;
  }
  if (action === "more") {
    state.settings = false;
    state.more = !state.more;
    render();
    return;
  }
  if (action === "close-more") {
    state.more = false;
    render();
    return;
  }
  if (action === "open-purchases") {
    go("cook-purchases");
    return;
  }
  if (action === "open-expenses") {
    go("cashier-expenses");
    return;
  }
  if (action === "go-home") {
    state.more = false;
    state.view = homeOf();
    state.scrollReset = true;
    render();
    refresh();
    return;
  }
  if (action === "theme") {
    applyTheme(state.theme === "dark" ? "light" : "dark");
    render();
    return;
  }
  if (action === "modal-no") {
    state.modal = null;
    render();
    return;
  }
  if (action === "modal-yes") {
    const job = state.modal && state.modal.action;
    state.modal = null;
    if (job) await run(job);
    return;
  }
  if (action === "show-login") {
    state.view = "login";
    state.staffRole = "";
    state.error = "";
    render();
    return;
  }
  if (action === "show-admin") {
    state.view = "login-admin";
    state.error = "";
    render();
    return;
  }
  if (action === "show-staff") {
    try {
      state.cache.options = await api("/api/staff/options");
      state.view = "login-staff";
      state.staffRole = "";
      state.error = "";
    } catch (err) {
      state.error = (err.data && err.data.error) || "generic";
    }
    render();
    return;
  }
  if (action === "pick-role") {
    state.staffRole = btn.dataset.role || "";
    state.error = "";
    render();
    return;
  }
  if (action === "staff-roles") {
    state.staffRole = "";
    state.error = "";
    render();
    return;
  }
  if (action === "pick-staff") {
    await run(async () => {
      const res = await api("/api/login/staff", {
        method: "POST",
        body: {staff_id: Number(btn.dataset.id), language: state.lang, init_data: state.initData},
      });
      await enter(res);
    });
    return;
  }
  if (action === "logout") {
    try { await api("/api/logout", {method: "POST", body: {}}); } catch (err) { /* session may already be gone */ }
    localStorage.setItem("cafe-signed-out", "1");
    dropSession();
    render();
    return;
  }
  if (action === "tab") {
    setTab(btn.dataset.tab);
    return;
  }
  if (action === "today") {
    state.filters.date = state.today;
    await applyFilter();
    return;
  }
  if (action === "reset-form") {
    state.form = null;
    render();
    return;
  }
  if (action === "edit-staff") {
    state.form = (state.cache.staff || []).find((person) => String(person.id) === btn.dataset.id) || null;
    state.scrollReset = true;
    render();
    return;
  }
  if (action === "edit-dish") {
    state.form = (state.cache.dishes || []).find((dish) => String(dish.id) === btn.dataset.id) || null;
    state.scrollReset = true;
    render();
    return;
  }
  if (action === "edit-pay") {
    state.form = (state.cache.payments || []).find((pay) => String(pay.id) === btn.dataset.id) || null;
    state.scrollReset = true;
    render();
    return;
  }
  if (action === "qty") {
    const id = btn.dataset.id;
    const next = Math.max(0, Math.min(99, (state.draft.qty[id] || 0) + Number(btn.dataset.dir)));
    state.draft.qty[id] = next;
    render();
    return;
  }
  if (action === "back") {
    state.guest = false;
    go(btn.dataset.view, {tableId: btn.dataset.id});
    return;
  }
  if (action === "waiter-home") {
    go("waiter");
    return;
  }
  if (action === "waiter-menu") {
    go("waiter-menu");
    return;
  }
  if (action === "open-table") {
    go("waiter-table", {tableId: btn.dataset.id});
    return;
  }
  if (action === "open-order") {
    state.draft = {note: "", qty: {}, table: ""};
    go("waiter-order", {});
    return;
  }
  if (action === "open-checks") {
    go("waiter-checks");
    return;
  }
  if (action === "open-check") {
    const rec = (workData().receipts || []).find((item) => String(item.id) === btn.dataset.id);
    if (!rec) return;
    state.receipt = rec;
    state.receiptFrom = state.view === "waiter-checks" ? "waiter-checks" : "waiter";
    state.view = "receipt";
    state.scrollReset = true;
    render();
    return;
  }
  if (action === "alerts") {
    go("alerts");
    try {
      await api("/api/notifications/read", {method: "POST", body: {}});
      if (state.me) state.me.unread = 0;
      state.cache.notes = await api("/api/notifications");
    } catch (err) {
      if (isSession(err)) dropSession();
    }
    render();
    return;
  }
  if (action === "mark-read") {
    await run(async () => {
      await api("/api/notifications/read", {method: "POST", body: {}});
      if (state.me) state.me.unread = 0;
      state.cache.notes = await api("/api/notifications");
    });
    return;
  }
  if (action === "to-guest") {
    state.guest = true;
    render();
    return;
  }
  if (action === "exit-guest") {
    state.guest = false;
    render();
    return;
  }
  if (action === "preview-receipt") {
    const rec = ((state.cache.overview || {}).receipts || []).find((item) => String(item.id) === btn.dataset.id);
    if (!rec) return;
    state.receipt = rec;
    state.guest = false;
    state.view = "receipt";
    state.scrollReset = true;
    render();
    return;
  }
  if (action === "save-order") {
    const items = Object.entries(state.draft.qty)
      .filter(([, qty]) => qty > 0)
      .map(([id, qty]) => ({dish_id: Number(id), qty}));
    const table = (state.draft.table || "").trim();
    if (!table) {
      state.error = "label_required";
      render();
      return;
    }
    if (!items.length) {
      state.error = "need_items";
      render();
      return;
    }
    await run(async () => {
      const res = await api("/api/waiter/checks", {
        method: "POST",
        body: {table_label: table, items, note: state.draft.note || ""},
      });
      state.warning = res.warning || "";
      state.flash = "order_to_cook";
      state.receipt = res.receipt;
      state.draft = {note: "", qty: {}, table: ""};
      state.view = "receipt";
      state.scrollReset = true;
    });
    return;
  }
  if (action === "take-table" || action === "served" || action === "accept-order" || action === "send-check" || action === "cook-take" || action === "cook-ready" || action === "receipt") {
    await run(async () => {
      const id = btn.dataset.id;
      if (action === "take-table") {
        await api("/api/waiter/tables/" + id + "/take", {method: "POST", body: {}});
        state.flash = "took_table";
        state.view = "waiter-table";
        state.params = {tableId: id};
      } else if (action === "served") {
        await api("/api/waiter/orders/" + id + "/served", {method: "POST", body: {}});
        state.flash = "served_done";
      } else if (action === "accept-order") {
        await api("/api/waiter/orders/" + id + "/accept", {method: "POST", body: {}});
        state.flash = "order_accepted";
      } else if (action === "send-check") {
        await api("/api/waiter/orders/" + id + "/send-check", {method: "POST", body: {}});
        state.flash = "check_to_cashier";
      } else if (action === "cook-take") {
        await api("/api/cook/orders/" + id + "/take", {method: "POST", body: {}});
      } else if (action === "cook-ready") {
        await api("/api/cook/orders/" + id + "/ready", {method: "POST", body: {}});
      } else if (action === "receipt") {
        state.receipt = await api("/api/cashier/tables/" + id + "/receipt", {
          method: "POST",
          body: {language: state.lang},
        });
        state.view = "receipt";
        state.guest = false;
        state.scrollReset = true;
      }
      if (action !== "receipt") await reloadCurrent();
    });
    return;
  }
  if (action === "send-bill" || action === "cancel-order" || action === "admin-cancel" || action === "pay" || action === "delete-table") {
    const id = btn.dataset.id;
    const text = action === "send-bill" ? t("send_bill_q")
      : action === "pay" ? t("pay_q")
      : action === "delete-table" ? t("delete_q")
      : t("cancel_q");
    ask(text, async () => {
      if (action === "send-bill") {
        const res = await api("/api/waiter/tables/" + id + "/bill", {method: "POST", body: {}});
        state.warning = res.warning || "";
        state.flash = "bill_sent";
        state.view = "waiter";
      } else if (action === "cancel-order") {
        await api("/api/waiter/orders/" + id + "/cancel", {method: "POST", body: {}});
        state.flash = "cancelled_done";
      } else if (action === "admin-cancel") {
        await api("/api/admin/orders/" + id + "/cancel", {method: "POST", body: {}});
        state.flash = "cancelled_done";
      } else if (action === "pay") {
        state.receipt = await api("/api/cashier/tables/" + id + "/pay", {method: "POST", body: {}});
        state.flash = "pay_done";
        state.view = "receipt";
        state.guest = false;
        state.scrollReset = true;
      } else if (action === "delete-table") {
        await api("/api/admin/tables/" + id, {method: "DELETE"});
        state.flash = "table_deleted";
      }
      if (action !== "pay") await reloadCurrent();
    });
  }
}

function applyTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = state.theme;
  localStorage.setItem("cafe-theme", state.theme);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", state.theme === "dark" ? "#0e1726" : "#f4f9ff");
  const web = window.Telegram && window.Telegram.WebApp;
  if (web && web.setHeaderColor) {
    try { web.setHeaderColor(state.theme === "dark" ? "#0e1726" : "#f4f9ff"); } catch (err) { /* ignore */ }
  }
}

function mountCup() {
  if (!cupCanvas) {
    cupCanvas = document.createElement("canvas");
    cupCanvas.className = "cup3d";
    cupCanvas.setAttribute("aria-hidden", "true");
    const ctx = cupCanvas.getContext("2d");
    const spin = () => {
      cupAngle += 0.01;
      drawCup(ctx, cupCanvas, cupAngle);
      requestAnimationFrame(spin);
    };
    requestAnimationFrame(spin);
  }
  const slot = document.querySelector(".stage") || document.querySelector(".logo-slot");
  if (slot && cupCanvas.parentElement !== slot) slot.appendChild(cupCanvas);
}

function drawCup(ctx, canvas, angle) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = canvas.clientWidth || 64;
  const h = canvas.clientHeight || 64;
  const pw = Math.max(1, Math.round(w * dpr));
  const ph = Math.max(1, Math.round(h * dpr));
  if (canvas.width !== pw || canvas.height !== ph) {
    canvas.width = pw;
    canvas.height = ph;
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.imageSmoothingEnabled = true;
  const dark = document.documentElement.dataset.theme === "dark";
  const s = Math.min(w, h);
  const scale = s * 0.36;
  const cx = w / 2;
  const cy = h * 0.5;
  const topRx = scale * 0.56;
  const botRx = scale * 0.48;
  const topRy = topRx * 0.58;
  const botRy = botRx * 0.58;
  const topY = cy - scale * 0.42;
  const botY = cy + scale * 0.46;
  const handle = handlePoints(angle);

  ctx.beginPath();
  ctx.fillStyle = dark ? "rgba(90,150,230,0.16)" : "rgba(29,111,216,0.13)";
  ctx.ellipse(cx, botY + scale * 0.16, topRx * 1.15, topRy * 0.85, 0, 0, Math.PI * 2);
  ctx.fill();

  const plate = ctx.createRadialGradient(cx, botY + scale * 0.02, topRx * 0.2, cx, botY, topRx * 1.55);
  plate.addColorStop(0, dark ? "#243650" : "#f7fbff");
  plate.addColorStop(0.72, dark ? "#1c314c" : "#d5e6f6");
  plate.addColorStop(1, dark ? "#15283f" : "#b9d0e8");
  ctx.beginPath();
  ctx.fillStyle = plate;
  ctx.ellipse(cx, botY + scale * 0.04, topRx * 1.42, topRy * 1.55, 0, 0, Math.PI * 2);
  ctx.fill();

  if (handle.front <= 0) strokeHandle(ctx, handle, cx, cy, scale, dark);
  fillBody(ctx, cx, topY, botY, topRx, botRx, topRy, botRy, angle, dark);
  fillRim(ctx, cx, topY, topRx, topRy, dark);
  fillCoffee(ctx, cx, topY, topRx, topRy, dark);
  if (handle.front > 0) strokeHandle(ctx, handle, cx, cy, scale, dark);
}

function fillBody(ctx, cx, topY, botY, topRx, botRx, topRy, botRy, angle, dark) {
  const shine = 0.5 + 0.28 * Math.sin(angle);
  const grad = ctx.createLinearGradient(cx - topRx, 0, cx + topRx, 0);
  const stops = [
    [0, dark ? "#16365f" : "#17498f"],
    [shine - 0.2, dark ? "#2f6eae" : "#3c86d6"],
    [shine, dark ? "#e7f3ff" : "#f7fbff"],
    [shine + 0.16, dark ? "#2a62a0" : "#2f6fbe"],
    [1, dark ? "#102848" : "#14386e"],
  ];
  let prev = -0.05;
  for (const [t, color] of stops) {
    const at = Math.min(0.98, Math.max(prev + 0.05, t));
    grad.addColorStop(at, color);
    prev = at;
  }
  ctx.beginPath();
  ctx.moveTo(cx - botRx, botY);
  ctx.lineTo(cx - topRx, topY);
  ctx.ellipse(cx, topY, topRx, topRy, 0, Math.PI, 0, false);
  ctx.lineTo(cx + botRx, botY);
  ctx.ellipse(cx, botY, botRx, botRy, 0, 0, Math.PI, false);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();
}

function fillRim(ctx, cx, topY, topRx, topRy, dark) {
  ctx.beginPath();
  ctx.ellipse(cx, topY, topRx, topRy, 0, 0, Math.PI * 2);
  ctx.ellipse(cx, topY, topRx * 0.8, topRy * 0.8, 0, 0, Math.PI * 2, true);
  ctx.fillStyle = dark ? "#d7e7f8" : "#f4f8fd";
  ctx.fill("evenodd");
}

function fillCoffee(ctx, cx, topY, topRx, topRy, dark) {
  const rx = topRx * 0.76;
  const ry = topRy * 0.76;
  const brew = ctx.createRadialGradient(cx - rx * 0.25, topY - ry * 0.35, rx * 0.05, cx, topY, rx);
  brew.addColorStop(0, dark ? "#c98958" : "#e0a56a");
  brew.addColorStop(0.55, "#a86b3c");
  brew.addColorStop(1, "#6d4124");
  ctx.beginPath();
  ctx.ellipse(cx, topY + ry * 0.15, rx, ry, 0, 0, Math.PI * 2);
  ctx.fillStyle = brew;
  ctx.fill();
}

function handlePoints(angle) {
  const pts = [];
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  for (let i = 0; i <= 36; i++) {
    const t = -1.15 + (i / 36) * 2.3;
    const x = 0.02 + Math.cos(t) * 0.78;
    const y = Math.sin(t) * 0.42;
    pts.push([x * c, y, -x * s]);
  }
  let front = 0;
  for (const p of pts) if (p[2] > front) front = p[2];
  return {pts, front};
}

function strokeHandle(ctx, handle, cx, cy, scale, dark) {
  const screen = handle.pts.map((p) => [cx + p[0] * scale, cy - p[1] * scale]);
  const left = [];
  const right = [];
  const width = scale * 0.095;
  for (let i = 0; i < screen.length; i++) {
    const a = screen[Math.max(0, i - 1)];
    const b = screen[Math.min(screen.length - 1, i + 1)];
    let dx = b[0] - a[0];
    let dy = b[1] - a[1];
    const len = Math.hypot(dx, dy) || 1;
    dx /= len;
    dy /= len;
    left.push([screen[i][0] - dy * width, screen[i][1] + dx * width]);
    right.push([screen[i][0] + dy * width, screen[i][1] - dx * width]);
  }
  ctx.beginPath();
  ctx.moveTo(left[0][0], left[0][1]);
  for (let i = 1; i < left.length; i++) ctx.lineTo(left[i][0], left[i][1]);
  for (let i = right.length - 1; i >= 0; i--) ctx.lineTo(right[i][0], right[i][1]);
  ctx.closePath();
  const a = screen[0];
  const b = screen[screen.length - 1];
  const grad = ctx.createLinearGradient(a[0], a[1], b[0], b[1]);
  grad.addColorStop(0, dark ? "#1d4e86" : "#1d5eae");
  grad.addColorStop(0.5, dark ? "#d6e9ff" : "#eef6ff");
  grad.addColorStop(1, dark ? "#1d4e86" : "#1d5eae");
  ctx.fillStyle = grad;
  ctx.fill();
}


let cupCanvas = null;
let cupAngle = 0.6;

function spark(x, y) {
  const dot = document.createElement("span");
  dot.className = "burst";
  dot.style.left = x + "px";
  dot.style.top = y + "px";
  document.body.appendChild(dot);
  dot.addEventListener("animationend", () => dot.remove());
}

function onInput(event) {
  if (event.target.dataset.field === "note") state.draft.note = event.target.value;
  if (event.target.dataset.field === "table") state.draft.table = event.target.value;
}

function fitFrame() {
  const web = window.Telegram && window.Telegram.WebApp;
  const inner = Math.round(window.innerHeight || window.visualViewport && window.visualViewport.height || 0);
  let visible = inner;
  if (web && web.viewportStableHeight > 0) visible = web.viewportStableHeight;
  else if (web && web.viewportHeight > 0) visible = web.viewportHeight;
  else if (window.visualViewport && window.visualViewport.height > 0) visible = window.visualViewport.height;
  visible = Math.round(visible);
  const root = document.documentElement;
  const collapsed = visible < 320 || (inner > 0 && visible < inner * 0.55);
  if (collapsed) {
    root.style.setProperty("--app-h", "100dvh");
    root.style.setProperty("--tg-bottom", "0px");
    return;
  }
  const inset = Math.min(72, Math.max(0, inner - visible));
  root.style.setProperty("--app-h", visible + "px");
  root.style.setProperty("--tg-bottom", inset + "px");
}

function bindTelegram() {
  const web = window.Telegram && window.Telegram.WebApp;
  if (!web) return;
  web.ready();
  web.expand();
  if (web.disableVerticalSwipes) web.disableVerticalSwipes();
  if (web.onEvent) web.onEvent("viewportChanged", fitFrame);
  try { web.setHeaderColor(state.theme === "dark" ? "#0e1726" : "#f4f9ff"); } catch (err) { /* desktop Telegram may ignore the color */ }
  state.initData = web.initData || "";
}

async function boot() {
  applyTheme(state.theme);
  fitFrame();
  window.addEventListener("resize", fitFrame);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") fitFrame();
  });
  if (window.visualViewport) window.visualViewport.addEventListener("resize", fitFrame);
  bindTelegram();
  fitFrame();
  setTimeout(fitFrame, 400);
  state.cafe = await api("/api/cafe");
  state.today = state.cafe.today;
  if (!state.filters.date) state.filters.date = state.today;
  if (state.token) {
    try {
      state.me = await api("/api/me");
      state.lang = state.me.language || state.lang;
    } catch (err) {
      dropSession();
    }
  }
  if (!state.me && state.initData && localStorage.getItem("cafe-signed-out") !== "1") {
    try {
      const res = await api("/api/login/telegram", {method: "POST", body: {init_data: state.initData}});
      localStorage.removeItem("cafe-signed-out");
      keepToken(res.token);
      state.me = res.user;
      state.lang = res.user.language || state.lang;
    } catch (err) { /* name is still chosen on the login screen */ }
  }
  await loadI18n(state.lang);
  if (state.me) {
    state.view = homeOf();
    await reloadCurrent();
  } else {
    state.view = "login";
  }
  render();
  measureSpeed();
  setInterval(() => {
    if (!document.hidden) measureSpeed();
  }, 45000);
  setInterval(() => {
    const node = document.querySelector(".clock");
    if (node) node.textContent = cafeClock();
  }, 1000);
  window.addEventListener("online", measureSpeed);
  window.addEventListener("offline", () => {
    state.net = null;
    paintNet();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) measureSpeed();
  });
  const link = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
  if (link && link.addEventListener) link.addEventListener("change", measureSpeed);
  setInterval(() => {
    if (!state.me || state.busy || state.modal || state.guest || state.view === "receipt") return;
    if (!["waiter", "waiter-menu", "waiter-table", "waiter-order", "waiter-checks", "cook", "cook-purchases", "cashier", "cashier-expenses", "alerts"].includes(state.view)
      && !(state.me.role === "admin" && state.tab === "messages" && state.view === "admin")) return;
    if (typing()) return;
    refresh();
  }, 4000);
}

const root = document.getElementById("app");
root.addEventListener("click", onClick);
root.addEventListener("submit", onSubmit);
root.addEventListener("input", onInput);
boot().catch((err) => {
  root.innerHTML = `<div class="screen"><p class="error">${esc(err.message || "error")}</p></div>`;
});
