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
  speaker: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  note: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="14" y2="17"/>',
  refresh: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  trash: '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
};

function icon(name) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ""}</svg>`;
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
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
let busy = false;
let listening = false;
let lastWake = 0;

function providerLabel(provider) {
  return { router: "quick", ollama: "local", online: "online", error: "error" }[provider] || provider || "";
}

function applyTheme(theme) {
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const dark = theme === "dark" || (theme === "system" && prefersDark);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

function updateHeader() {
  if (!S) return;
  $("#aname").textContent = S.name;
  $("#hello").textContent = `How can I help, ${S.name}?`;
  const model = S.model || "No model";
  $("#modelName").textContent = model;
  $("#modelPickName").textContent = model;
  const sub = $("#modelName");
  sub.classList.toggle("ok", !!(S.models && S.models.length) || !!(S.online && S.online.enabled));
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

function renderHistory() {
  const box = $("#msgs");
  box.innerHTML = "";
  const history = (S && S.history) || [];
  $("#empty").classList.toggle("hide", history.length > 0);
  for (const item of history) {
    addBubble(item.role === "user" ? "user" : "ai", item.content, item.meta || {});
  }
  scrollEnd();
}

function addBubble(role, text, meta = {}) {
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
    body.textContent = text;
    el.appendChild(who);
    el.appendChild(body);
  }
  box.appendChild(el);
  scrollEnd();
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

function addConfirm(tool) {
  const box = $("#msgs");
  const el = document.createElement("div");
  el.className = "m act confirm";
  el.innerHTML =
    `<div class="ic">${icon("check")}</div>` +
    `<div class="tx"><b>Confirm: ${esc(String(tool || "action").replace(/_/g, " "))}</b><small>This will change something on your PC.</small></div>` +
    `<div class="yn"><button class="yes">Yes</button><button class="no">No</button></div>`;
  el.querySelector(".yes").addEventListener("click", () => doConfirm(true, el));
  el.querySelector(".no").addEventListener("click", () => doConfirm(false, el));
  box.appendChild(el);
  scrollEnd();
}

function scrollEnd() {
  const box = $("#msgs");
  box.scrollTop = box.scrollHeight;
}

async function doConfirm(ok, el) {
  if (busy) return;
  el.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  busy = true;
  updateHeader(); updateComposer();
  const typing = addTyping();
  try {
    const r = await api("/api/confirm", { method: "POST", body: JSON.stringify({ ok }) });
    typing.remove();
    addBubble("ai", r.reply, r);
  } catch (err) {
    typing.remove();
    toast(err.message);
  } finally {
    busy = false;
    updateHeader(); updateComposer();
  }
}

/* ---------- sending ---------- */
async function send(text) {
  text = (text || $("#inp").value || "").trim();
  if (!text || busy) return;
  busy = true;
  $("#inp").value = "";
  autosize();
  addBubble("user", text);
  updateHeader(); updateComposer();
  const typing = addTyping();
  try {
    const r = await api("/api/send", { method: "POST", body: JSON.stringify({ text }) });
    typing.remove();
    addBubble("ai", r.reply, r);
    if (r.pending) addConfirm(r.pending_tool);
    if (r.provider === "error") toast("Model unavailable — see Settings");
  } catch (err) {
    typing.remove();
    addBubble("ai", `I couldn't reach the local server.\n${err.message}`, { provider: "error" });
    toast("Server error");
  } finally {
    busy = false;
    updateHeader(); updateComposer();
    if (S && S.voice && S.voice.tts) { /* server speaks the reply */ }
  }
}

/* ---------- voice ---------- */
async function listen(seconds = 5) {
  if (listening || busy) return;
  if (!S || !S.voice || !S.voice.stt_ready) {
    toast("Speech input needs: pip install faster-whisper sounddevice");
    return;
  }
  listening = true;
  updateVoiceUI("Listening…");
  try {
    const r = await api("/api/listen", { method: "POST", body: JSON.stringify({ seconds }) });
    if (r.error) {
      $("#vStatus").textContent = r.error;
      toast(r.error, 4000);
    } else if (r.text) {
      $("#vHeard").textContent = `“${r.text}”`;
      listening = false;
      updateVoiceUI();
      await send(r.text);
      return;
    } else {
      $("#vStatus").textContent = "I didn't hear anything. Try again.";
    }
  } catch (err) {
    toast(err.message);
  } finally {
    listening = false;
    updateVoiceUI();
  }
}

function updateVoiceUI(status) {
  const orb = $("#bigPower");
  if (orb) orb.classList.toggle("on", listening);
  const wave = $("#wave");
  if (wave) wave.classList.toggle("hide", !listening);
  const label = $("#pwLabel");
  if (label) label.textContent = listening ? "Listening…" : "Tap to talk";
  const st = $("#vStatus");
  if (st && status) st.textContent = status;
  const talk = $("#talkBtn");
  if (talk) talk.disabled = listening || busy;
}

function renderVoice() {
  if (!S || !S.voice) return;
  const v = S.voice;
  const rows = [
    ["Spoken replies", "Windows built-in voice", true],
    ["Speech input", v.stt_ready ? `faster-whisper (${esc(v.stt_model)})` : "pip install faster-whisper sounddevice", v.stt_ready],
    ["Wake word", v.wake_ready ? 'openWakeWord — say "Hey Nova"' : "pip install openwakeword sounddevice", v.wake_ready],
  ];
  $("#checklist").innerHTML = rows.map(([title, detail, ok]) =>
    `<div class="row-link plain"><div class="ic">${icon(ok ? "check" : "x")}</div>` +
    `<div class="tx"><b>${esc(title)}</b><small>${detail}</small></div></div>`
  ).join("");
  $("#wakeBtn").textContent = v.wake_on ? 'Disable "Hey Nova"' : 'Enable "Hey Nova"';
  $("#wakeBtn").disabled = !v.wake_ready;
  updateVoiceUI();
}

/* ---------- notes ---------- */
function renderNotes() {
  const list = (S && S.notes) || [];
  const box = $("#noteList");
  if (!list.length) {
    box.innerHTML = `<div class="row-link plain"><div class="tx"><small>No notes yet.</small></div></div>`;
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

/* ---------- settings ---------- */
function fillSettings() {
  if (!S) return;
  $("#s-name").value = S.name || "";
  $("#s-theme").value = S.theme || "dark";
  $("#s-personality").value = S.personality || "";
  $("#s-provider").value = S.provider || "auto";
  $("#s-ollama").value = S.ollama_url || "";
  $("#s-safe").checked = !!S.safe_mode;
  $("#s-online").checked = !!(S.online && S.online.enabled);
  $("#s-online-base").value = (S.online && S.online.base_url) || "";
  $("#s-online-model").value = (S.online && S.online.model) || "";
  $("#s-online-key").value = "";
  $("#s-online-key").placeholder = S.online && S.online.has_key ? "saved — leave blank to keep" : "not set";
  $("#s-tts").checked = !!(S.voice && S.voice.tts);
  $("#s-rate").value = (S.voice && S.voice.rate) || 0;
  $("#s-stt").value = (S.voice && S.voice.stt_model) || "base.en";
  $("#s-search").value = S.search_engine || "";
  $("#s-music").value = S.music_service || "youtube";
  renderModelOptions();
  updateRateLabel();
}

function renderModelOptions() {
  const select = $("#s-model");
  const models = (S && S.models) || [];
  const current = (S && S.model) || "";
  select.innerHTML = "";
  const names = models.slice();
  if (current && !names.includes(current)) names.unshift(current);
  if (!names.length) {
    const opt = document.createElement("option");
    opt.value = "";
    opt.textContent = "No local models found";
    select.appendChild(opt);
    return;
  }
  for (const name of names) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    select.appendChild(opt);
  }
  select.value = current || names[0];
}

function updateRateLabel() {
  const rate = Number($("#s-rate").value || 0);
  $("#rateV").textContent = rate === 0 ? "normal" : (rate > 0 ? `+${rate} fast` : `${rate} slow`);
}

async function saveSettings() {
  const patch = {
    name: $("#s-name").value.trim() || "Nova",
    theme: $("#s-theme").value,
    personality: $("#s-personality").value,
    provider: $("#s-provider").value,
    model: $("#s-model").value,
    ollama_url: $("#s-ollama").value.trim(),
    safe_mode: $("#s-safe").checked,
    online: {
      enabled: $("#s-online").checked,
      base_url: $("#s-online-base").value.trim(),
      model: $("#s-online-model").value.trim(),
    },
    voice: {
      tts: $("#s-tts").checked,
      rate: Number($("#s-rate").value),
      stt_model: $("#s-stt").value,
    },
    search_engine: $("#s-search").value.trim(),
    music_service: $("#s-music").value,
  };
  const key = $("#s-online-key").value.trim();
  if (key) patch.online.api_key = key;
  if (!patch.model) delete patch.model;
  if (!patch.ollama_url) patch.ollama_url = "http://127.0.0.1:11434";
  if (!patch.search_engine) patch.search_engine = "https://www.google.com/search?q=";
  try {
    const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch }) });
    S = r.state;
    applyTheme(S.theme);
    renderAll();
    toast("Settings saved");
  } catch (err) { toast(err.message); }
}

async function refreshModels() {
  try {
    const r = await api("/api/models");
    S.models = r.models || [];
    renderModelOptions();
    updateHeader();
    toast(`${S.models.length} local model${S.models.length === 1 ? "" : "s"}`);
  } catch (err) { toast(err.message); }
}

async function clearChats() {
  if (!window.confirm("Delete all chats? This cannot be undone.")) return;
  try {
    await api("/api/clear", { method: "POST", body: "{}" });
    S.history = [];
    renderHistory();
    toast("Chats deleted");
  } catch (err) { toast(err.message); }
}

/* ---------- tabs ---------- */
function switchTab(name) {
  $$(".view").forEach((v) => v.classList.add("hide"));
  const view = $("#v-" + name);
  if (view) view.classList.remove("hide");
  $$("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.t === name));
  if (name === "chat") scrollEnd();
  if (name === "voice") renderVoice();
  if (name === "notes") renderNotes();
  if (name === "settings") fillSettings();
}

/* ---------- boot ---------- */
function renderAll() {
  updateHeader();
  renderHistory();
  fillSettings();
  renderVoice();
  renderNotes();
  applyTheme(S.theme || "dark");
}

async function loadState() {
  try {
    S = await api("/api/state");
    renderAll();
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
      switchTab("voice");
      $("#vHeard").textContent = "";
      $("#vReply").textContent = "";
      listen(6);
    } else if (d.type === "settings") {
      loadState();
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
  $$("[data-icon]").forEach((el) => {
    const label = el.textContent.trim();
    el.innerHTML = icon(el.dataset.icon) + (label ? `<span>${esc(label)}</span>` : "");
  });
  $("#bigIcon").innerHTML = icon("speaker");

  $$("#tabs button").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.t)));
  $("#titleBtn").addEventListener("click", () => switchTab("settings"));
  $("#modelPick").addEventListener("click", () => { switchTab("settings"); $("#s-model").focus(); });
  $("#clearBtn").addEventListener("click", clearChats);
  $("#clearChatsBtn").addEventListener("click", clearChats);
  $("#quitBtn").addEventListener("click", async () => {
    if (!window.confirm("Quit Nova?")) return;
    try { await api("/api/shutdown", { method: "POST", body: "{}" }); } catch (_) { /* server already gone */ }
    document.body.innerHTML =
      '<div style="display:grid;place-items:center;height:100vh;color:#a3a3a3;font:16px system-ui;text-align:center">' +
      "Nova stopped.<br>You can close this window.</div>";
    setTimeout(() => window.close(), 800);
  });

  $("#sendBtn").addEventListener("click", () => send());
  $("#inp").addEventListener("input", autosize);
  $("#inp").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  });
  $$("#empty [data-q], #tryList [data-q]").forEach((b) =>
    b.addEventListener("click", () => { switchTab("chat"); send(b.dataset.q); })
  );

  $("#micBtn").addEventListener("click", () => listen(5));
  $("#bigPower").addEventListener("click", () => listen(6));
  $("#talkBtn").addEventListener("click", () => listen(6));
  $("#wakeBtn").addEventListener("click", async () => {
    const on = !(S && S.voice && S.voice.wake_on);
    try {
      const r = await api("/api/wake", { method: "POST", body: JSON.stringify({ on }) });
      if (r.ok) { S.voice.wake_on = on; renderVoice(); toast(on ? 'Listening for "Hey Nova"' : "Wake word off"); }
      else toast(r.message || "Wake word unavailable");
    } catch (err) { toast(err.message); }
  });

  $("#voiceSw").addEventListener("click", async () => {
    const on = !(S && S.voice && S.voice.tts);
    try {
      const r = await api("/api/settings", { method: "POST", body: JSON.stringify({ patch: { voice: { tts: on } } }) });
      S = r.state;
      updateHeader();
      toast(on ? "Spoken replies on" : "Spoken replies off");
    } catch (err) { toast(err.message); }
  });

  $("#saveBtn").addEventListener("click", saveSettings);
  $("#refreshModels").addEventListener("click", refreshModels);
  $("#s-rate").addEventListener("input", updateRateLabel);

  $("#addNoteBtn").addEventListener("click", addNote);
  $("#noteInp").addEventListener("keydown", (e) => { if (e.key === "Enter") addNote(); });
  $("#noteList").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-del]");
    if (btn) deleteNote(btn.dataset.del);
  });

  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (S && S.theme === "system") applyTheme("system");
  });
}

bind();
loadState();
connectEvents();
