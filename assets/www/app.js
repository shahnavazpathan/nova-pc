/* Nova PC front-end: talks to the local Python server. */
"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const ICONS = {
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  send: '<path d="M22 2 11 13"/><path d="M22 2 15 22 11 13 2 9 22 2"/>',
  mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1"/><line x1="12" y1="19" x2="12" y2="22"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 1.55V21a2 2 0 1 1-4 0v-.09A1.7 1.7 0 0 0 9 19.4a1.7 1.7 0 0 0-1.88.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3a2 2 0 1 1 0-4h.09A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.34-1.88l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.55V3a2 2 0 1 1 4 0v.09A1.7 1.7 0 0 0 15 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 19.4 9v.09a1.7 1.7 0 0 0 1.55 1H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.55 1z"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  refresh: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  trash: '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  power: '<path d="M18.36 6.64a9 9 0 1 1-12.73 0"/><line x1="12" y1="2" x2="12" y2="12"/>',
  speaker: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
  "volume-down": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/>',
  "volume-up": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  "volume-mute": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/>',
  play: '<polygon points="5 3 19 12 5 21 5 3"/>',
  next: '<polygon points="5 4 15 12 5 20 5 4"/><line x1="19" y1="5" x2="19" y2="19"/>',
  camera: '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 14"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ""}</svg>`;
}

function iconify(el) {
  const name = el.dataset.icon;
  if (!name || !ICONS[name]) return;
  const label = el.textContent.trim();
  el.innerHTML = icon(name) + (label ? `<span>${esc(label)}</span>` : "");
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function gb(value) {
  const n = Number(value || 0);
  if (!n) return "0";
  return n >= 10 ? n.toFixed(1) : n.toFixed(2);
}

function shortCpu(name) {
  const text = String(name || "CPU");
  return text.replace(/\(R\)|\(TM\)|CPU|@.*$/gi, "").replace(/\s+/g, " ").trim() || "CPU";
}

function timeAgo(seconds) {
  const then = Number(seconds || 0) * 1000;
  if (!then) return "";
  const mins = Math.max(0, Math.round((Date.now() - then) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return new Date(then).toLocaleDateString();
}

function toast(text, ms = 2600) {
  const el = $("#toast");
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove("show"), ms);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let data = {};
  try { data = await res.json(); } catch (_) { /* empty body */ }
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

/* ---------- state ---------- */
let S = null;
let CAT = null;
let APPS = null;
let APPS_AT = 0;
let busy = false;
let listening = false;
let lastWake = 0;
let activeTab = "chat";
let dialogResolver = null;

function providerLabel(provider) {
  return { router: "quick", ollama: "local", online: "online", error: "error" }[provider] || provider || "";
}

function applyTheme(theme) {
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const dark = theme === "dark" || (theme === "system" && prefersDark);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

function renderHeader() {
  if (!S) return;
  $("#aname").textContent = S.name;
  $("#hello").textContent = `How can I help, ${S.name}?`;
  const model = S.model || "No model";
  $("#modelName").textContent = model;
  $("#modelPickName").textContent = model;
  const sub = $("#modelName");
  const localReady = !!(S.status && S.status.ollama);
  sub.classList.toggle("ok", localReady || !!(S.online && S.online.enabled));
  sub.classList.toggle("busy", busy);
  document.title = `${S.name} PC`;
  const tts = !!(S.voice && S.voice.tts);
  $("#voiceSw").setAttribute("aria-checked", tts ? "true" : "false");
  $("#voiceLbl").textContent = tts ? "Voice" : "Muted";
}

function updateComposer() {
  const send = $("#sendBtn");
  send.classList.toggle("stop", busy);
  $("#inp").disabled = busy;
}

/* ---------- chat ---------- */
function renderHistory() {
  const box = $("#msgs");
  box.innerHTML = "";
  const history = (S && S.history) || [];
  $("#empty").classList.toggle("hide", history.length > 0);
  for (const item of history) {
    addBubble(item.role === "user" ? "user" : "ai", item.content, item.meta || {}, false);
  }
  if (S && S.pending && S.pending_tool) addConfirm(S.pending_tool, false);
  scrollEnd();
}

function addBubble(role, text, meta = {}, scroll = true) {
  const box = $("#msgs");
  $("#empty").classList.add("hide");
  const el = document.createElement("div");
  el.className = "m " + (role === "user" ? "user" : "ai");
  if (role === "user") {
    el.textContent = text;
  } else {
    const provider = providerLabel(meta.provider);
    const who = document.createElement("div");
    who.className = "who";
    who.innerHTML = `<b>${esc((S && S.name) || "Nova")}</b>${provider ? `<span class="tag">${esc(provider)}</span>` : ""}`;
    const body = document.createElement("div");
    body.className = "body";
    body.textContent = text;
    el.appendChild(who);
    el.appendChild(body);
  }
  box.appendChild(el);
  if (scroll) scrollEnd();
  return el;
}

function addTyping() {
  const box = $("#msgs");
  $("#empty").classList.add("hide");
  const el = document.createElement("div");
  el.className = "m ai";
  el.innerHTML = `<div class="who"><b>${esc((S && S.name) || "Nova")}</b><span class="tag">thinking</span></div><span class="cursor"></span>`;
  box.appendChild(el);
  scrollEnd();
  return el;
}

function addConfirm(tool, scroll = true) {
  const box = $("#msgs");
  $("#empty").classList.add("hide");
  const el = document.createElement("div");
  el.className = "m act confirm";
  el.innerHTML =
    `<div class="ic">${icon("check")}</div>` +
    `<div class="tx"><b>Confirm: ${esc(String(tool || "action").replace(/_/g, " "))}</b><small>This will change something on your PC.</small></div>` +
    `<div class="yn"><button class="yes">Yes</button><button class="no">No</button></div>`;
  el.querySelector(".yes").addEventListener("click", () => doConfirm(true, el));
  el.querySelector(".no").addEventListener("click", () => doConfirm(false, el));
  box.appendChild(el);
  if (scroll) scrollEnd();
}

function scrollEnd() {
  const box = $("#msgs");
  box.scrollTop = box.scrollHeight;
}

async function doConfirm(ok, el) {
  if (busy) return;
  if (el) el.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  busy = true;
  updateComposer(); renderHeader();
  const typing = addTyping();
  try {
    const r = await api("/api/confirm", {
      method: "POST",
      body: JSON.stringify({ ok, chat_id: S.active_chat_id }),
    });
    typing.remove();
    addBubble("ai", r.reply, r);
    if (S) {
      S.history.push({ role: "assistant", content: r.reply, meta: { provider: r.provider } });
      S.pending = false;
      S.pending_tool = null;
    }
    refreshChatList();
  } catch (err) {
    typing.remove();
    toast(err.message);
  } finally {
    busy = false;
    updateComposer(); renderHeader();
  }
}

async function send(text) {
  text = (text || $("#inp").value || "").trim();
  if (!text || busy) return;
  if (!S || !S.active_chat_id) {
    await newChat(false);
  }
  if (!S || !S.active_chat_id) {
    toast("No chat is available. Try reloading.");
    return;
  }
  busy = true;
  $("#inp").value = "";
  autosize();
  addBubble("user", text);
  if (S) S.history.push({ role: "user", content: text, meta: {} });
  updateComposer(); renderHeader();
  const typing = addTyping();
  try {
    const r = await api("/api/send", {
      method: "POST",
      body: JSON.stringify({ text, chat_id: S.active_chat_id }),
    });
    typing.remove();
    addBubble("ai", r.reply, r);
    if (S) {
      S.history.push({ role: "assistant", content: r.reply, meta: { provider: r.provider } });
      S.pending = !!r.pending;
      S.pending_tool = r.pending_tool || null;
    }
    if (r.pending) addConfirm(r.pending_tool);
    if (r.provider === "error") toast("Model unavailable — open Models", 4000);
    refreshChatList();
  } catch (err) {
    typing.remove();
    addBubble("ai", `I couldn't reach the local server.\n${err.message}`, { provider: "error" });
    toast("Server error");
  } finally {
    busy = false;
    updateComposer(); renderHeader();
  }
}

/* ---------- chats / history sheet ---------- */
function applyChatBundle(r) {
  if (!S) return;
  if (r.chat) S.chat = r.chat;
  if (r.active_chat_id) S.active_chat_id = r.active_chat_id;
  if (r.chats) S.chats = r.chats;
  if (r.history) S.history = r.history;
  S.pending = false;
  S.pending_tool = null;
  renderHistory();
  renderChatList();
}

function renderChatList() {
  const box = $("#chatList");
  if (!box) return;
  const chats = (S && S.chats) || [];
  if (!chats.length) {
    box.innerHTML = '<div class="empty-list">No chats yet.</div>';
    return;
  }
  box.innerHTML = chats.map((c) => {
    const active = c.id === (S && S.active_chat_id);
    const preview = c.preview ? String(c.preview).replace(/\s+/g, " ").slice(0, 70) : "Empty chat";
    return `<div class="chat-row ${active ? "on" : ""}">` +
      `<button class="chat-open" data-chat="${esc(c.id)}">` +
      `<span class="tx"><b>${esc(c.title || "New chat")}</b><small>${esc(preview)}</small></span>` +
      `<span class="count">${c.count || 0}</span>` +
      `</button>` +
      `<button class="del" data-del="${esc(c.id)}" aria-label="Delete chat">${icon("trash")}</button>` +
      `</div>`;
  }).join("");
}

function openSheet() {
  renderChatList();
  $("#sheetWrap").classList.remove("hide");
}

function closeSheet() {
  $("#sheetWrap").classList.add("hide");
}

async function newChat(openHistory = true) {
  try {
    const r = await api("/api/chats/new", { method: "POST", body: "{}" });
    applyChatBundle(r);
    switchTab("chat");
    if (openHistory) openSheet();
    setTimeout(() => $("#inp").focus(), 50);
  } catch (err) { toast(err.message); }
}

async function selectChat(id) {
  if (busy) { toast("Wait for Nova to finish first"); return; }
  try {
    const r = await api("/api/chats/select", { method: "POST", body: JSON.stringify({ id }) });
    if (!r.ok) { toast(r.error || "Chat not found"); return; }
    applyChatBundle(r);
    closeSheet();
    switchTab("chat");
  } catch (err) { toast(err.message); }
}

async function deleteChat(id) {
  const ok = await askDialog("Delete this chat?", "Its messages will be removed. This cannot be undone.", "Delete", true);
  if (!ok) return;
  try {
    const r = await api("/api/chats/delete", { method: "POST", body: JSON.stringify({ id }) });
    applyChatBundle(r);
    toast("Chat deleted");
  } catch (err) { toast(err.message); }
}

async function clearAllChats() {
  const ok = await askDialog("Delete all chats?", "Every chat will be removed. Notes and settings stay.", "Delete all", true);
  if (!ok) return;
  try {
    const r = await api("/api/chats/clear-all", { method: "POST", body: "{}" });
    applyChatBundle(r);
    toast("All chats deleted");
  } catch (err) { toast(err.message); }
}

async function refreshChatList() {
  try {
    const r = await api("/api/chats");
    if (!S) return;
    S.chats = r.chats || S.chats;
    S.active_chat_id = r.active_chat_id || S.active_chat_id;
    S.chat = r.chat || S.chat;
    renderChatList();
  } catch (_) { /* non-critical */ }
}

/* ---------- apps ---------- */
function ensureApps(refresh = false) {
  if (APPS && !refresh && Date.now() - APPS_AT < 120000) {
    renderApps();
    return Promise.resolve();
  }
  $("#appList").innerHTML = '<div class="empty-list">Finding installed apps…</div>';
  return api(`/api/apps${refresh ? "?refresh=1" : ""}`)
    .then((r) => {
      APPS = r.apps || [];
      APPS_AT = Date.now();
      renderApps();
    })
    .catch((err) => {
      $("#appList").innerHTML = `<div class="empty-list">${esc(err.message)}</div>`;
      toast("Could not load apps");
    });
}

function renderApps() {
  if (!APPS) return;
  const query = ($("#appSearch").value || "").trim().toLowerCase();
  const list = query
    ? APPS.filter((a) => String(a.name || "").toLowerCase().includes(query))
    : APPS;
  $("#appCount").textContent = `${list.length}${query ? " / " + APPS.length : ""}`;
  if (!list.length) {
    $("#appList").innerHTML = `<div class="empty-list">No app matches “${esc(query)}”.</div>`;
    return;
  }
  $("#appList").innerHTML = list.map((a) => {
    const initial = String(a.name || "?").trim().charAt(0) || "?";
    const source = { windows: "Windows", start: "Installed", installed: "Installed", desktop: "Shortcut", alias: "App" }[a.source] || "App";
    return `<button class="app-tile" data-app="${esc(a.name)}" title="Open ${esc(a.name)}">` +
      `<span class="badge">${esc(initial)}</span>` +
      `<span class="tx"><b>${esc(a.name)}</b><small>${esc(source)}</small></span>` +
      `</button>`;
  }).join("");
}

async function openApp(name) {
  try {
    const r = await api("/api/apps/open", { method: "POST", body: JSON.stringify({ name }) });
    toast(r.message || `Opening ${name}`, r.ok ? 2200 : 4200);
  } catch (err) { toast(err.message); }
}

async function quickAction(action, data = {}) {
  if (action === "lock") {
    const ok = await askDialog("Lock the PC?", "Windows will lock immediately.", "Lock", true);
    if (!ok) return;
  }
  try {
    const r = await api("/api/quick", { method: "POST", body: JSON.stringify({ action, ...data }) });
    toast(r.message || "Done", r.ok ? 2200 : 4200);
  } catch (err) { toast(err.message); }
}

async function quickSearch() {
  const query = ($("#quickSearch").value || "").trim();
  if (!query) { toast("Type something to search"); return; }
  $("#quickSearch").value = "";
  await quickAction("search", { query });
}

/* ---------- system cards ---------- */
function renderSystemCards(sys) {
  if (!sys && S) sys = S.system;
  const box = $("#sysCards");
  if (!box) return;
  const s = sys || {};
  const ramFree = Number(s.ram_free_gb || 0);
  const ramTotal = Number(s.ram_total_gb || 0);
  const diskFree = Number(s.disk_free_gb || 0);
  const diskTotal = Number(s.disk_total_gb || 0);
  const ramPct = Number(s.ram_percent || 0);
  const diskPct = Number(s.disk_percent || 0);
  box.innerHTML =
    `<div class="sys-card"><div class="lbl">Free RAM</div><div class="val">${gb(ramFree)} <small>GB</small></div>` +
    `<div class="bar ${ramPct > 85 ? "warn" : ""}"><span style="width:${Math.min(100, Math.max(0, ramPct))}%"></span></div>` +
    `<div class="fine">of ${gb(ramTotal)} GB</div></div>` +
    `<div class="sys-card"><div class="lbl">Free storage</div><div class="val">${gb(diskFree)} <small>GB</small></div>` +
    `<div class="bar ${diskPct > 90 ? "warn" : ""}"><span style="width:${Math.min(100, Math.max(0, diskPct))}%"></span></div>` +
    `<div class="fine">of ${gb(diskTotal)} GB</div></div>` +
    `<div class="sys-card"><div class="lbl">CPU</div><div class="val">${Number(s.cores || 0)} <small>cores</small></div>` +
    `<div class="bar"><span style="width:100%;opacity:.25"></span></div>` +
    `<div class="fine" title="${esc(s.cpu || "")}">${esc(shortCpu(s.cpu))}</div></div>`;
}

/* ---------- models ---------- */
function pullFor(model) {
  if (!CAT || !CAT.pulls) return null;
  return CAT.pulls[model.ollama] || CAT.pulls[model.name] || null;
}

function modelStatusChip(m) {
  if (m.installed) return '<span class="chip ok">Installed</span>';
  if (m.status === "ready") return '<span class="chip ok">Fits now</span>';
  if (m.status === "tight") return '<span class="chip warn">Tight on free RAM</span>';
  if (m.status === "no_space") return '<span class="chip bad">Not enough storage</span>';
  if (m.status === "too_big") return '<span class="chip bad">Too big for RAM</span>';
  return `<span class="chip">${esc(m.status_text || "")}</span>`;
}

function modelAction(m) {
  const pulling = pullFor(m);
  if (pulling && !pulling.done) {
    return `<span class="status">${esc(pulling.status || "Installing")} ${Number(pulling.percent || 0)}%</span>`;
  }
  if (m.installed) {
    const inUse = S && S.model === m.ollama;
    return `<button class="btn ${inUse ? "ghost" : "primary"}" data-use="${esc(m.ollama)}" ${inUse ? "disabled" : ""}>${inUse ? "In use" : "Use"}</button>`;
  }
  const disabled = m.can_install ? "" : "disabled";
  return `<button class="btn primary" data-install="${esc(m.ollama)}" ${disabled}>Install</button>`;
}

function renderModelRow(m) {
  const pulling = pullFor(m);
  const progress = pulling && !pulling.done
    ? `<div class="progress"><span style="width:${Math.min(100, Math.max(0, Number(pulling.percent || 0)))}%"></span></div>` +
      `<div class="progress-text">${esc(pulling.status || "Downloading")}${pulling.total ? " — " + gb((pulling.completed || 0) / 1e9) + " / " + gb((pulling.total || 0) / 1e9) + " GB" : ""}</div>`
    : "";
  return `<div class="model-row ${m.recommended ? "rec" : ""}">` +
    `<div class="top"><div class="tx"><b>${esc(m.name)}</b><small>${esc(m.note || "")}</small></div>` +
    `<span class="chip">${esc(m.ollama)}</span></div>` +
    `<div class="meta"><span class="chip">${gb(m.size_gb)} GB download</span><span class="chip">${gb(m.ram_gb)} GB RAM</span>` +
    `<span class="chip">${esc(m.tps || "")} tok/s</span>${modelStatusChip(m)}` +
    `${m.recommended ? '<span class="chip ok">Best for this PC</span>' : ""}</div>` +
    progress +
    `<div class="actions"><span class="status">${esc(m.status_text || "")}</span>${modelAction(m)}</div>` +
    `</div>`;
}

function renderModels() {
  if (!CAT) return;
  const sys = CAT.system || (S && S.system);
  renderSystemCards(sys);
  const banner = $("#ollamaBanner");
  if (!CAT.ollama_ready) {
    banner.classList.remove("hide");
    banner.innerHTML = `<span>${icon("cpu")}</span><div>Ollama is not running. Install it, then click refresh. <a href="${esc(CAT.ollama_download || "https://ollama.com/download")}" target="_blank" rel="noreferrer">Download Ollama</a></div>`;
  } else if (!(CAT.installed || []).length) {
    banner.classList.remove("hide");
    banner.innerHTML = `<span>${icon("check")}</span><div>Ollama is ready. Install a model below to start chatting.</div>`;
  } else {
    banner.classList.add("hide");
  }

  const bestBox = $("#bestCard");
  if (CAT.best) {
    const b = CAT.best;
    const pulling = pullFor(b);
    const inUse = S && S.model === b.ollama;
    let action = "";
    if (pulling && !pulling.done) action = `<span class="chip warn">${esc(pulling.status)} ${Number(pulling.percent || 0)}%</span>`;
    else if (b.installed) action = `<button class="btn ${inUse ? "ghost" : "primary"}" data-use="${esc(b.ollama)}" ${inUse ? "disabled" : ""}>${inUse ? "In use" : "Use this model"}</button>`;
    else action = `<button class="btn primary" data-install="${esc(b.ollama)}" ${b.can_install ? "" : "disabled"}>Install ${gb(b.size_gb)} GB</button>`;
    bestBox.classList.remove("hide");
    bestBox.innerHTML = `<div class="top"><b>${esc(b.name)}</b><span class="pill">Recommended</span></div>` +
      `<p>${esc(b.note || "")} Fits in ${gb(b.ram_gb)} GB RAM and uses ${gb(b.size_gb)} GB of storage.</p>` +
      `<div class="meta"><span class="chip">${esc(b.tps)} tok/s</span><span class="chip">${esc(b.speed)}</span>${modelStatusChip(b)}</div>` +
      `<div class="actions">${action}</div>`;
  } else {
    bestBox.classList.add("hide");
  }

  const list = CAT.models || [];
  $("#modelList").innerHTML = list.map(renderModelRow).join("") ||
    '<div class="empty-list">No models in the catalog.</div>';

  const extra = CAT.installed_extra || [];
  if (extra.length) {
    $("#modelList").innerHTML += extra.map((name) =>
      `<div class="model-row"><div class="top"><div class="tx"><b>${esc(name)}</b><small>Installed outside the catalog</small></div></div>` +
      `<div class="actions"><span class="status">Already on this PC</span>` +
      `<button class="btn ${S && S.model === name ? "ghost" : "primary"}" data-use="${esc(name)}" ${S && S.model === name ? "disabled" : ""}>${S && S.model === name ? "In use" : "Use"}</button></div></div>`
    ).join("");
  }

  fillModelPickers();
}

async function loadModels(refresh = false) {
  try {
    const [catalog, pulls] = await Promise.all([
      api(`/api/models${refresh ? "?refresh=1" : ""}`),
      api("/api/models/pull").catch(() => ({ pulls: [] })),
    ]);
    CAT = catalog;
    CAT.pulls = {};
    for (const p of (pulls.pulls || [])) CAT.pulls[p.name] = p;
    if (S && CAT.system) S.system = CAT.system;
    if (S) S.models = CAT.installed || S.models;
    renderModels();
    if (refresh) toast(`${(CAT.models || []).length} models checked`);
  } catch (err) {
    toast(err.message);
  }
}

function fillModelPickers() {
  const select = $("#localModel");
  if (!select) return;
  const installed = (CAT && CAT.installed) || (S && S.models) || [];
  const current = (S && S.model) || "";
  const names = installed.slice();
  if (current && !names.includes(current)) names.unshift(current);
  select.innerHTML = names.length
    ? names.map((name) => `<option value="${esc(name)}">${esc(name)}${name === current && !installed.includes(name) ? " (not installed)" : ""}</option>`).join("")
    : '<option value="">No local models</option>';
  select.value = current || names[0] || "";
}

async function installModel(name) {
  try {
    const r = await api("/api/models/pull", { method: "POST", body: JSON.stringify({ name }) });
    toast(r.message || `Installing ${name}…`, 3600);
    if (r.pull && CAT) {
      CAT.pulls = CAT.pulls || {};
      CAT.pulls[name] = r.pull;
      renderModels();
    }
  } catch (err) { toast(err.message); }
}

async function useModel(name) {
  try {
    const r = await api("/api/models/use", { method: "POST", body: JSON.stringify({ name }) });
    if (!r.ok) { toast(r.message || "Could not use that model"); return; }
    if (r.state) {
      S = r.state;
      renderHeader();
      renderSystemCards(S.system);
    }
    toast(r.message || `Using ${name}`);
    loadModels(true);
  } catch (err) { toast(err.message); }
}

/* ---------- online ---------- */
function currentPreset() {
  const id = ($("#onlinePreset").value || (S && S.online && S.online.preset) || "custom");
  return ((S && S.presets) || []).find((p) => p.id === id) || { id: "custom", label: "Custom", key_label: "API key", key_prefix: "", help: "", url: "" };
}

function applyPresetInfo() {
  const p = currentPreset();
  $("#onlineKeyLabel").textContent = p.key_label || "API key";
  $("#onlineNote").textContent = p.help || "";
  $("#onlineNote").className = "fine";
  $("#onlineKey").placeholder = (S && S.online && S.online.has_key)
    ? "saved — leave blank to keep"
    : (p.key_prefix ? `${p.key_prefix}…` : "Paste your key");
  const link = $("#onlineHelp");
  if (p.url) {
    link.href = p.url;
    link.classList.remove("hide");
  } else {
    link.removeAttribute("href");
    link.classList.add("hide");
  }
}

function fillOnlineForm() {
  if (!S) return;
  const select = $("#onlinePreset");
  select.innerHTML = ((S.presets) || []).map((p) =>
    `<option value="${esc(p.id)}">${esc(p.label)}</option>`
  ).join("");
  select.value = (S.online && S.online.preset) || "custom";
  $("#onlineBase").value = (S.online && S.online.base_url) || "";
  $("#onlineModel").value = (S.online && S.online.model) || "";
  $("#onlineKey").value = "";
  $("#onlineEnabled").checked = !!(S.online && S.online.enabled);
  applyPresetInfo();
}

function onlinePresetChange() {
  const p = currentPreset();
  $("#onlineBase").value = p.base_url || "";
  $("#onlineModel").value = p.model || "";
  applyPresetInfo();
}

async function testOnline() {
  const btn = $("#testOnline");
  btn.disabled = true;
  const old = btn.textContent;
  btn.textContent = "Testing…";
  try {
    const r = await api("/api/online/test", {
      method: "POST",
      body: JSON.stringify({
        preset: $("#onlinePreset").value,
        base_url: $("#onlineBase").value.trim(),
        model: $("#onlineModel").value.trim(),
        api_key: $("#onlineKey").value.trim(),
      }),
    });
    const note = $("#onlineNote");
    note.textContent = r.message || (r.ok ? "Connected." : "Could not connect.");
    note.className = "fine " + (r.ok ? "ok" : "err");
    if (r.ok && r.base_url) $("#onlineBase").value = r.base_url;
    toast(r.ok ? "Connection works" : "Connection failed", r.ok ? 2400 : 4800);
  } catch (err) {
    toast(err.message, 4200);
  } finally {
    btn.disabled = false;
    btn.textContent = old;
  }
}

async function saveOnline() {
  const patch = {
    online: {
      enabled: $("#onlineEnabled").checked,
      preset: $("#onlinePreset").value,
      base_url: $("#onlineBase").value.trim(),
      model: $("#onlineModel").value.trim(),
    },
  };
  const key = $("#onlineKey").value.trim();
  if (key) patch.online.api_key = key;
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch }) });
    S = r.state;
    renderHeader();
    fillOnlineForm();
    toast("Online settings saved");
  } catch (err) { toast(err.message); }
}

async function saveLocal() {
  const patch = {
    provider: $("#providerSel").value,
    ollama_url: $("#ollamaUrl").value.trim() || "http://127.0.0.1:11434",
  };
  const model = $("#localModel").value;
  if (model) patch.model = model;
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch }) });
    S = r.state;
    renderHeader();
    await loadModels(true);
    toast("Local settings saved");
  } catch (err) { toast(err.message); }
}

/* ---------- settings / voice / notes ---------- */
function updateRateLabel() {
  const rate = Number($("#s-rate").value || 0);
  $("#rateV").textContent = rate === 0 ? "normal" : (rate > 0 ? `+${rate} fast` : `${rate} slow`);
}

function fillSettings() {
  if (!S) return;
  $("#s-name").value = S.name || "";
  $("#s-theme").value = S.theme || "dark";
  $("#s-personality").value = S.personality || "";
  $("#s-safe").checked = !!S.safe_mode;
  $("#s-tts").checked = !!(S.voice && S.voice.tts);
  $("#s-rate").value = (S.voice && S.voice.rate) || 0;
  $("#s-stt").value = (S.voice && S.voice.stt_model) || "base.en";
  $("#ollamaUrl").value = S.ollama_url || "";
  $("#providerSel").value = S.provider || "auto";
  $("#aboutVersion").textContent = `Nova PC v${S.version || "0.2.0"} — local-first Windows assistant.`;
  updateRateLabel();
  renderVoice();
  renderNotes();
  fillModelPickers();
}

function renderVoice() {
  if (!S || !S.voice) return;
  const v = S.voice;
  const wake = $("#wakeNote");
  if (wake) {
    wake.textContent = v.wake_on
      ? 'Listening for "Hey Nova"'
      : (v.wake_ready ? "Off — click to enable" : "Needs openwakeword + sounddevice");
  }
  const note = $("#voiceNote");
  if (note) {
    note.innerHTML = v.stt_ready
      ? `Speech input is ready (${esc(v.stt_model)}). Spoken replies use the built-in Windows voice.`
      : "Spoken replies use the built-in Windows voice. Speech input needs <b>faster-whisper</b> and <b>sounddevice</b>.";
  }
  $("#s-tts").checked = !!v.tts;
  $("#s-rate").value = v.rate || 0;
  $("#s-stt").value = v.stt_model || "base.en";
  updateRateLabel();
}

function renderNotes() {
  const list = (S && S.notes) || [];
  const box = $("#noteList");
  if (!box) return;
  if (!list.length) {
    box.innerHTML = '<div class="row-link plain"><div class="tx"><small>No notes yet.</small></div></div>';
    return;
  }
  box.innerHTML = list.map((n) => {
    const when = new Date(n.created * 1000).toLocaleString();
    return `<div class="row-link"><div class="tx"><b>${esc(n.text)}</b><small>${esc(when)}</small></div>` +
      `<button class="icon-btn small" data-del="${n.id}" aria-label="Delete note">${icon("trash")}</button></div>`;
  }).join("");
}

async function addNote() {
  const text = $("#noteInp").value.trim();
  if (!text) return;
  try {
    const r = await api("/api/notes", { method: "POST", body: JSON.stringify({ text }) });
    S.notes = r.notes;
    $("#noteInp").value = "";
    renderNotes();
    toast("Noted");
  } catch (err) { toast(err.message); }
}

async function deleteNote(id) {
  try {
    const r = await api("/api/notes/delete", { method: "POST", body: JSON.stringify({ id }) });
    S.notes = r.notes;
    renderNotes();
  } catch (err) { toast(err.message); }
}

async function saveAssistant() {
  const patch = {
    name: $("#s-name").value.trim() || "Nova",
    theme: $("#s-theme").value,
    personality: $("#s-personality").value,
    safe_mode: $("#s-safe").checked,
  };
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch }) });
    S = r.state;
    applyTheme(S.theme);
    renderHeader();
    toast("Settings saved");
  } catch (err) { toast(err.message); }
}

async function saveVoice() {
  const patch = {
    voice: {
      tts: $("#s-tts").checked,
      rate: Number($("#s-rate").value),
      stt_model: $("#s-stt").value,
    },
  };
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch }) });
    S = r.state;
    renderHeader();
    renderVoice();
    toast("Voice updated");
  } catch (err) { toast(err.message); }
}

async function toggleWake() {
  const on = !(S && S.voice && S.voice.wake_on);
  try {
    const r = await api("/api/wake", { method: "POST", body: JSON.stringify({ on }) });
    if (r.ok) {
      S.voice.wake_on = on;
      renderVoice();
      toast(on ? 'Listening for "Hey Nova"' : "Wake word off");
    } else {
      toast(r.message || "Wake word unavailable", 4200);
    }
  } catch (err) { toast(err.message); }
}

async function toggleVoice() {
  const on = !(S && S.voice && S.voice.tts);
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch: { voice: { tts: on } } }) });
    S = r.state;
    renderHeader();
    renderVoice();
    toast(on ? "Spoken replies on" : "Spoken replies off");
  } catch (err) { toast(err.message); }
}

async function quitNova() {
  const ok = await askDialog("Quit Nova?", "The local server will stop and this window can close.", "Quit", true);
  if (!ok) return;
  try { await api("/api/shutdown", { method: "POST", body: "{}" }); } catch (_) { /* already gone */ }
  document.body.innerHTML =
    '<div style="display:grid;place-items:center;height:100vh;color:#a3a3a3;font:16px system-ui;text-align:center">' +
    "Nova stopped.<br>You can close this window.</div>";
  setTimeout(() => window.close(), 800);
}

/* ---------- voice input ---------- */
async function listen(seconds = 5) {
  if (listening || busy) return;
  if (!S || !S.voice || !S.voice.stt_ready) {
    toast("Speech input needs: pip install faster-whisper sounddevice", 4200);
    return;
  }
  listening = true;
  toast(`Listening for ${seconds} seconds…`, 1800);
  try {
    const r = await api("/api/listen", { method: "POST", body: JSON.stringify({ seconds }) });
    if (r.error) {
      toast(r.error, 4200);
    } else if (r.text) {
      await send(r.text);
    } else {
      toast("I didn't hear anything. Try again.");
    }
  } catch (err) {
    toast(err.message);
  } finally {
    listening = false;
  }
}

/* ---------- dialog ---------- */
function askDialog(title, text, confirmText = "Confirm", danger = true) {
  return new Promise((resolve) => {
    $("#dialogTitle").textContent = title;
    $("#dialogText").textContent = text;
    const yes = $("#dialogYes");
    yes.textContent = confirmText;
    yes.classList.toggle("danger", danger);
    yes.classList.toggle("primary", !danger);
    $("#dialogWrap").classList.remove("hide");
    dialogResolver = resolve;
  });
}

function closeDialog(ok) {
  $("#dialogWrap").classList.add("hide");
  const resolver = dialogResolver;
  dialogResolver = null;
  if (resolver) resolver(ok);
}

/* ---------- tabs / boot ---------- */
function switchTab(name) {
  activeTab = name;
  $$(".view").forEach((v) => v.classList.add("hide"));
  const view = $("#v-" + name);
  if (view) view.classList.remove("hide");
  $$("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.t === name));
  if (name === "chat") scrollEnd();
  if (name === "apps") ensureApps();
  if (name === "models") loadModels();
  if (name === "settings") fillSettings();
}

async function loadState() {
  try {
    S = await api("/api/state");
    applyTheme(S.theme || "dark");
    renderHeader();
    renderHistory();
    renderChatList();
    fillSettings();
    renderSystemCards();
    fillOnlineForm();
  } catch (err) {
    toast("Cannot reach the Nova server: " + err.message, 5000);
  }
}

function connectEvents() {
  const es = new EventSource("/api/events");
  es.onmessage = (event) => {
    let d;
    try { d = JSON.parse(event.data); } catch (_) { return; }
    if (d.type === "timer") {
      addBubble("ai", `⏰ ${d.text}`, { provider: "quick" });
      toast(d.text, 5000);
      if (S && S.voice && S.voice.tts) {
        api("/api/tts", { method: "POST", body: JSON.stringify({ text: d.text }) }).catch(() => {});
      }
    } else if (d.type === "wake") {
      const now = Date.now();
      if (now - lastWake < 4000) return;
      lastWake = now;
      switchTab("chat");
      listen(6);
    } else if (d.type === "model-pull") {
      if (CAT) {
        CAT.pulls = CAT.pulls || {};
        CAT.pulls[d.name] = { ...(CAT.pulls[d.name] || {}), ...d };
        if (activeTab === "models") renderModels();
      }
      if (d.done && d.ok) {
        toast(d.message || `${d.name} installed`, 3200);
        loadModels(true);
      } else if (d.done && d.ok === false) {
        toast(`Install failed: ${d.message}`, 5200);
      }
    } else if (d.type === "action") {
      if (d.text) toast(d.text);
    } else if (d.type === "error") {
      toast(d.text || "Error", 4000);
    }
  };
  es.onerror = () => { /* EventSource retries automatically */ };
}

function autosize() {
  const el = $("#inp");
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 140) + "px";
}

function bind() {
  $$("[data-icon]").forEach(iconify);

  $$("#tabs button").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.t)));
  $("#newChatBtn").addEventListener("click", () => newChat(true));
  $("#titleBtn").addEventListener("click", openSheet);
  $("#sheetNew").addEventListener("click", () => newChat(false));
  $$("[data-close-sheet]").forEach((el) => el.addEventListener("click", closeSheet));
  $("#dialogNo").addEventListener("click", () => closeDialog(false));
  $("#dialogYes").addEventListener("click", () => closeDialog(true));
  $$("[data-close-dialog]").forEach((el) => el.addEventListener("click", () => closeDialog(false)));

  $("#modelPick").addEventListener("click", () => switchTab("models"));
  $("#sendBtn").addEventListener("click", () => send());
  $("#inp").addEventListener("input", autosize);
  $("#inp").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  });
  $$("#empty [data-q]").forEach((b) =>
    b.addEventListener("click", () => send(b.dataset.q))
  );

  $("#micBtn").addEventListener("click", () => listen(5));
  $("#voiceSw").addEventListener("click", toggleVoice);

  $("#chatList").addEventListener("click", (e) => {
    const del = e.target.closest("[data-del]");
    if (del) { e.stopPropagation(); deleteChat(del.dataset.del); return; }
    const row = e.target.closest("[data-chat]");
    if (row) selectChat(row.dataset.chat);
  });

  $("#appSearch").addEventListener("input", renderApps);
  $("#refreshApps").addEventListener("click", () => ensureApps(true));
  $("#appList").addEventListener("click", (e) => {
    const tile = e.target.closest("[data-app]");
    if (tile) openApp(tile.dataset.app);
  });
  $("#quickGrid").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-quick]");
    if (!btn) return;
    const action = btn.dataset.quick;
    if (action === "timer") quickAction(action, { minutes: Number(btn.dataset.minutes || 5) });
    else quickAction(action, { value: btn.dataset.value || "" });
  });
  $("#quickSearchBtn").addEventListener("click", quickSearch);
  $("#quickSearch").addEventListener("keydown", (e) => { if (e.key === "Enter") quickSearch(); });

  $("#refreshModels").addEventListener("click", () => loadModels(true));
  $("#bestCard").addEventListener("click", (e) => {
    const use = e.target.closest("[data-use]");
    const install = e.target.closest("[data-install]");
    if (use) useModel(use.dataset.use);
    if (install) installModel(install.dataset.install);
  });
  $("#modelList").addEventListener("click", (e) => {
    const use = e.target.closest("[data-use]");
    const install = e.target.closest("[data-install]");
    if (use) useModel(use.dataset.use);
    if (install) installModel(install.dataset.install);
  });
  $("#onlinePreset").addEventListener("change", onlinePresetChange);
  $("#testOnline").addEventListener("click", testOnline);
  $("#saveOnline").addEventListener("click", saveOnline);
  $("#saveLocal").addEventListener("click", saveLocal);

  $("#saveAssistant").addEventListener("click", saveAssistant);
  $("#s-tts").addEventListener("change", saveVoice);
  $("#s-stt").addEventListener("change", saveVoice);
  $("#s-rate").addEventListener("input", updateRateLabel);
  $("#s-rate").addEventListener("change", saveVoice);
  $("#wakeBtn").addEventListener("click", toggleWake);

  $("#addNoteBtn").addEventListener("click", addNote);
  $("#noteInp").addEventListener("keydown", (e) => { if (e.key === "Enter") addNote(); });
  $("#noteList").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-del]");
    if (btn) deleteNote(btn.dataset.del);
  });

  $("#clearChatsBtn").addEventListener("click", clearAllChats);
  $("#quitBtn").addEventListener("click", quitNova);

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("#dialogWrap").classList.contains("hide")) { closeDialog(false); return; }
    if (!$("#sheetWrap").classList.contains("hide")) closeSheet();
  });

  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (S && S.theme === "system") applyTheme("system");
  });
}

bind();
loadState();
connectEvents();
