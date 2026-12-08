/* Statistiche L'Antico Carro — interfaccia (dati in sola lettura da Easyfatt). */
(() => {
"use strict";

// ------------------------------------------------------------ utilità
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const eur0 = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const eur2 = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const int = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 });
const dec1 = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });
const pct0 = new Intl.NumberFormat("it-IT", { style: "percent", maximumFractionDigits: 0 });
const E = (v) => (v == null ? "—" : eur0.format(v));
const E2 = (v) => (v == null ? "—" : eur2.format(v));
const N = (v) => (v == null ? "—" : int.format(v));
const GIORNI = ["", "Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"];
const GG = ["", "Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"];
const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const parse = (s) => { const [y, m, d] = s.slice(0, 10).split("-").map(Number); return new Date(y, m - 1, d); };
const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
const fmtDay = (s, opt = {}) => parse(s).toLocaleDateString("it-IT", { weekday: opt.weekday === false ? undefined : (opt.weekday ?? "short"), day: "numeric", month: "short", year: opt.year ? "numeric" : undefined });
const fmtRange = (a, b) => (a === b ? fmtDay(a, { year: true }) : `${fmtDay(a, { weekday: false })} – ${fmtDay(b, { weekday: false, year: true })}`);
const imp = (v) => (v == null ? "" : ``);
const imp2 = (v) => (v == null ? "" : ``);
const plural = (n, one, many) => `${N(n)} ${n === 1 ? one : many}`;
const hhmm = (ts) => (ts ? ts.slice(11, 16) : "");

function delta(cur, prev, { invert = false, label = "", money = false, fmt = E } = {}) {
  if (cur == null || prev == null) return "";
  if (!prev) return cur ? `<span class="delta eq">nuovo${label ? " " + label : ""}</span>` : "";
  const r = cur / prev - 1;
  if (Math.abs(r) < 0.005) return `<span class="delta eq">= ${label}</span>`;
  const up = r > 0;
  const good = invert ? !up : up;
  const diff = money ? ` (${up ? "+" : "−"}${fmt(Math.abs(cur - prev))})` : "";
  return `<span class="delta ${good ? "up" : "down"}">${up ? "▲" : "▼"} ${up ? "+" : "−"}${pct0.format(Math.abs(r))}${diff}</span>${label ? " " + label : ""}`;
}

const store = {
  get(k, d) { try { const v = localStorage.getItem("ac." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("ac." + k, JSON.stringify(v)); } catch { /* storage non disponibile */ } },
};

async function api(path, params = {}) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== "")).toString();
  const r = await fetch(`/api/${path}${qs ? "?" + qs : ""}`, { credentials: "same-origin" });
  if (r.status === 401) { location.href = "/login"; throw new Error("login"); }
  if (!r.ok) { let j = {}; try { j = await r.json(); } catch { /* vuota */ } throw new Error(j.error || j.detail || `Errore ${r.status}`); }
  return r.json();
}

// ------------------------------------------------------------ periodo
const PRESETS = [
  ["7g", "7 giorni"], ["30g", "30 giorni"], ["mese", "Questo mese"], ["mesep", "Mese scorso"],
  ["anno", "Quest'anno"], ["annop", "Anno scorso"], ["12m", "12 mesi"], ["custom", "Scegli…"],
];
function presetRange(key) {
  const t = new Date(); t.setHours(0, 0, 0, 0);
  switch (key) {
    case "7g": return [addDays(t, -6), t];
    case "30g": return [addDays(t, -29), t];
    case "mese": return [new Date(t.getFullYear(), t.getMonth(), 1), t];
    case "mesep": return [new Date(t.getFullYear(), t.getMonth() - 1, 1), new Date(t.getFullYear(), t.getMonth(), 0)];
    case "anno": return [new Date(t.getFullYear(), 0, 1), t];
    case "annop": return [new Date(t.getFullYear() - 1, 0, 1), new Date(t.getFullYear() - 1, 11, 31)];
    case "12m": return [addDays(new Date(t.getFullYear() - 1, t.getMonth(), t.getDate()), 1), t];
    default: return null;
  }
}
const state = {
  tab: "oggi",
  repAnno: new Date().getFullYear(),
  preset: store.get("preset", "30g"),
  custom: store.get("custom", null),
  giorno: null,
  metric: "incasso",
  menuCat: null,
  menuSort: "incasso",
  fattSub: store.get("fattSub", "emesse"),
  emView: store.get("emView", "aziende"),
  venView: store.get("venView", "prodotti"),
  venPreset: "oggi",
  venCustom: null,
  venCat: null,
  riView: store.get("riView", "aziende"),
  fattPreset: store.get("fattPreset", "y" + new Date().getFullYear()),
  fattCustom: store.get("fattCustom", null),
  primoAnno: store.get("primoAnno", 2019),
  clientSort: "totale",
  clientAll: false,
};
function yearRange(y) {
  const t = new Date();
  return [`${y}-01-01`, y === t.getFullYear() ? iso(t) : `${y}-12-31`];
}
function venRange() {
  const t = new Date(); t.setHours(0, 0, 0, 0);
  const cy = t.getFullYear();
  switch (state.venPreset) {
    case "oggi": return [iso(t), iso(t)];
    case "ieri": return [iso(addDays(t, -1)), iso(addDays(t, -1))];
    case "7g": return [iso(addDays(t, -6)), iso(t)];
    case "mese": return [iso(new Date(cy, t.getMonth(), 1)), iso(t)];
    case "mesep": return [iso(new Date(cy, t.getMonth() - 1, 1)), iso(new Date(cy, t.getMonth(), 0))];
    case "custom": return state.venCustom || [iso(t), iso(t)];
    default: return yearRange(+String(state.venPreset).slice(1) || cy);
  }
}
function period() {
  if (state.tab === "vendite") return venRange();
  if (state.tab === "fatture") {
    if (state.fattPreset === "custom" && state.fattCustom) return state.fattCustom;
    const y = +String(state.fattPreset).slice(1) || new Date().getFullYear();
    return yearRange(y);
  }
  if (state.preset === "custom" && state.custom) return state.custom;
  const r = presetRange(state.preset === "custom" ? "30g" : state.preset);
  return [iso(r[0]), iso(r[1])];
}

function renderPeriodBar() {
  const bar = $("#periodbar");
  if (state.tab === "grafici" || state.tab === "notifiche" || (state.tab === "altro" && !hasSec("altro"))) { bar.innerHTML = ""; return; }
  if (state.tab === "oggi") {
    bar.innerHTML = `<div class="date-nav">
      <button id="dprev" aria-label="Giorno prima">‹</button>
      <div class="d"><span id="dlabel">${state.giorno ? esc(fmtDay(state.giorno, { weekday: "long", year: true })) : "…"}</span><input type="date" id="dpick" aria-label="Scegli il giorno"></div>
      <button id="dnext" aria-label="Giorno dopo">›</button>
      <button class="today" id="dtoday">Ultimo</button></div>`;
    $("#dprev").onclick = () => moveDay(-1);
    $("#dnext").onclick = () => moveDay(1);
    $("#dtoday").onclick = () => { state.giorno = null; show(); };
    $("#dpick").onchange = (e) => { if (e.target.value) { state.giorno = e.target.value; show(); } };
    return;
  }
  if (state.tab === "fatture") { renderYearBar(bar); return; }
  if (state.tab === "reparti") {
    const cy = new Date().getFullYear();
    const ys = [];
    for (let y = cy; y >= Math.min(cy, state.primoAnno || cy - 6); y--) ys.push(y);
    bar.innerHTML = `<div class="chips">${ys.map((y) => `<button class="chip ${state.repAnno === y ? "on" : ""}" data-ra="${y}">${y === cy ? `${y} · in corso` : y}</button>`).join("")}</div>`;
    bar.querySelectorAll("[data-ra]").forEach((b) => (b.onclick = () => { state.repAnno = +b.dataset.ra; show(); }));
    return;
  }
  if (state.tab === "vendite") { renderVenBar(bar); return; }
  const [dal, al] = period();
  bar.innerHTML = `<div class="chips">${PRESETS.map(([k, l]) => `<button class="chip ${state.preset === k ? "on" : ""}" data-p="${k}">${l}</button>`).join("")}</div>
    <div class="custom ${state.preset === "custom" ? "on" : ""}"><input type="date" id="cdal" value="${dal}"><input type="date" id="cal" value="${al}"><button id="cok">Vai</button></div>
    <div class="range-label"><b>${esc(fmtRange(dal, al))}</b> · confronto con lo stesso periodo dell'anno prima</div>`;
  bar.querySelectorAll(".chip").forEach((b) => (b.onclick = () => {
    state.preset = b.dataset.p; store.set("preset", state.preset);
    if (state.preset === "custom") { if (!state.custom) state.custom = period(); renderPeriodBar(); return; }
    show();
  }));
  const ok = $("#cok");
  if (ok) ok.onclick = () => {
    const a = $("#cdal").value, b = $("#cal").value;
    if (!a || !b) return;
    state.custom = a <= b ? [a, b] : [b, a]; store.set("custom", state.custom); show();
  };
}
function renderYearBar(bar) {
  const cy = new Date().getFullYear();
  const years = [];
  for (let y = cy; y >= Math.min(cy, state.primoAnno || cy); y--) years.push(y);
  const [dal, al] = period();
  bar.innerHTML = `<div class="chips">${years.map((y) => `<button class="chip ${state.fattPreset === "y" + y ? "on" : ""}" data-y="y${y}">${y === cy ? `${y} · in corso` : y}</button>`).join("")}
      <button class="chip ${state.fattPreset === "custom" ? "on" : ""}" data-y="custom">Scegli…</button></div>
    <div class="custom ${state.fattPreset === "custom" ? "on" : ""}"><input type="date" id="cdal" value="${dal}"><input type="date" id="cal" value="${al}"><button id="cok">Vai</button></div>
    <div class="range-label"><b>${esc(fmtRange(dal, al))}</b></div>`;
  bar.querySelectorAll(".chip").forEach((b) => (b.onclick = () => {
    state.fattPreset = b.dataset.y; store.set("fattPreset", state.fattPreset);
    if (state.fattPreset === "custom") { if (!state.fattCustom) state.fattCustom = yearRange(cy); renderYearBar(bar); return; }
    show();
  }));
  const ok = $("#cok");
  if (ok) ok.onclick = () => {
    const x = $("#cdal").value, y = $("#cal").value;
    if (!x || !y) return;
    state.fattCustom = x <= y ? [x, y] : [y, x]; store.set("fattCustom", state.fattCustom); show();
  };
}
function renderVenBar(bar) {
  const cy = new Date().getFullYear();
  const opts = [["oggi", "Oggi"], ["ieri", "Ieri"], ["7g", "7 giorni"], ["mese", "Questo mese"], ["mesep", "Mese scorso"], ["y" + cy, String(cy)], ["y" + (cy - 1), String(cy - 1)], ["custom", "Scegli…"]];
  const [dal, al] = period();
  const single = dal === al;
  bar.innerHTML = `<div class="chips">${opts.map(([k, l]) => `<button class="chip ${state.venPreset === k ? "on" : ""}" data-v="${k}">${l}</button>`).join("")}</div>
    <div class="custom ${state.venPreset === "custom" && !single ? "on" : ""}"><input type="date" id="cdal" value="${dal}"><input type="date" id="cal" value="${al}"><button id="cok">Vai</button></div>
    ${single ? `<div class="date-nav"><button id="vprev" aria-label="Giorno prima">‹</button><div class="d">${esc(fmtDay(dal, { weekday: "long", year: true }))}<input type="date" id="vpick" value="${dal}" aria-label="Scegli il giorno"></div><button id="vnext" aria-label="Giorno dopo">›</button></div>`
      : `<div class="range-label"><b>${esc(fmtRange(dal, al))}</b></div>`}`;
  bar.querySelectorAll(".chip").forEach((b) => (b.onclick = () => {
    state.venPreset = b.dataset.v;
    if (state.venPreset === "custom") { state.venCustom = state.venCustom && state.venCustom[0] !== state.venCustom[1] ? state.venCustom : [iso(addDays(new Date(), -29)), iso(new Date())]; renderVenBar(bar); return; }
    show();
  }));
  const ok = $("#cok");
  if (ok) ok.onclick = () => { const x = $("#cdal").value, y = $("#cal").value; if (!x || !y) return; state.venPreset = "custom"; state.venCustom = x <= y ? [x, y] : [y, x]; show(); };
  const setDay = (d) => { state.venPreset = "custom"; state.venCustom = [d, d]; show(); };
  if (single) {
    $("#vprev").onclick = () => setDay(iso(addDays(parse(dal), -1)));
    $("#vnext").onclick = () => setDay(iso(addDays(parse(dal), 1)));
    $("#vpick").onchange = (e) => { if (e.target.value) setDay(e.target.value); };
  }
}
function periodLabel() {
  if (state.tab === "vendite") { const [d, a] = period(); return d === a ? (state.venPreset === "oggi" ? "oggi" : "il " + fmtDay(d, { weekday: false, year: true })) : "nel periodo"; }
  if (state.tab === "fatture" && state.fattPreset !== "custom") return "nel " + String(state.fattPreset).slice(1);
  return "nel periodo scelto";
}
function moveDay(n) {
  const base = state.giorno ? parse(state.giorno) : new Date();
  state.giorno = iso(addDays(base, n)); show();
}

// ------------------------------------------------------------ grafici
Chart.defaults.font.family = getComputedStyle(document.documentElement).fontFamily;
Chart.defaults.font.size = 12;
Chart.defaults.color = "#6b665e";
Chart.defaults.animation.duration = 250;
Chart.defaults.plugins.legend.display = false;
Chart.defaults.plugins.tooltip.backgroundColor = "#2f2d2a";
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.plugins.tooltip.cornerRadius = 8;
Chart.defaults.plugins.tooltip.displayColors = true;
Chart.defaults.plugins.tooltip.boxPadding = 4;
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const charts = [];
function chart(canvas, cfg) {
  const c = new Chart(canvas, cfg);
  charts.push(c);
  return c;
}
function destroyCharts() { while (charts.length) charts.pop().destroy(); }
const gridY = { grid: { color: "#efe8da", drawTicks: false }, border: { display: false }, ticks: { padding: 6 } };
const noGridX = { grid: { display: false }, border: { color: "#d6c9ad" }, ticks: { maxRotation: 0, autoSkip: true, autoSkipPadding: 10 } };
const moneyTick = (v) => (Math.abs(v) >= 1000 ? `${dec1.format(v / 1000)}k` : int.format(v));

// ------------------------------------------------------------ componenti
const tile = (label, val, sub = "") => `<div class="tile"><div class="label">${label}</div><div class="val">${val}</div><div class="sub">${sub}</div></div>`;
const perCop = (r) => (r.coperti ? ` · ${N(r.coperti)} cop.` : "");
const perCopV = (r) => (r.coperti ? `<small class="pc">${E2(r.tot / r.coperti)} a coperto</small>` : "");
const sec = (title, hint = "") => `<div class="sec"><h2>${title}</h2>${hint ? `<span class="hint">${hint}</span>` : ""}</div>`;

function hbars(rows, { name = "k", val = "incasso", prev = "prev_incasso", fmt = E, meta = null, click = null } = {}) {
  if (!rows.length) return `<div class="empty">Nessun dato nel periodo</div>`;
  const max = Math.max(...rows.map((r) => Math.max(r[val] || 0, prev ? r[prev] || 0 : 0)), 1);
  const tot = rows.reduce((s, r) => s + (r[val] || 0), 0);
  return `<div class="bars">${rows.map((r, i) => {
    const w = Math.max(0, (r[val] || 0) / max * 100);
    const pv = prev && r[prev] ? `<span class="bar-prev" style="left:calc(${(r[prev] / max * 100).toFixed(2)}% - 1px)" title="anno prima: ${esc(fmt(r[prev]))}"></span>` : "";
    const share = tot ? pct0.format((r[val] || 0) / tot) : "";
    const impTxt = "";
    const extra = impTxt + (meta ? meta(r) : `<span>${share} del totale</span>${prev ? `<span>${delta(r[val], r[prev], { label: "vs anno prima" })}</span>` : ""}`);
    return `<div class="bar-row ${click ? "click" : ""}" data-i="${i}">
      <div class="bar-name">${esc(r[name])}</div><div class="bar-val">${fmt(r[val])}</div>
      <div class="bar-track"><span class="bar-fill" style="width:${w.toFixed(2)}%"></span>${pv}</div>
      <div class="bar-meta">${extra}</div></div>`;
  }).join("")}</div>`;
}
const prevLegend = `<div class="legend"><span><i class="box" style="background:var(--series-1)"></i>periodo scelto</span><span><i style="background:var(--text-2);width:2px;height:12px"></i>stesso periodo anno prima</span></div>`;

function contiList(rows, { limit = 30 } = {}) {
  if (!rows.length) return `<div class="empty">Nessun conto</div>`;
  const id = "cl" + Math.random().toString(36).slice(2, 7);
  const item = (r) => `<div class="li click" data-doc="${r.iddoc}">
      <div class="t">${esc(r.cliente || "Senza nome")}${r.in_corso ? '<span class="tag live">in corso</span>' : ""}${r.canale === "Eventi" ? '<span class="tag">evento</span>' : ""}${r.saldato === 0 && r.dasaldare > 0 ? '<span class="tag warn">da saldare</span>' : ""}</div>
      <div class="s">${r.ts ? hhmm(r.ts) + " · " : ""}${esc(r.pagamento)}${perCop(r)} · n. ${esc(r.num)}</div>
      <div class="v">${E2(r.tot)}${perCopV(r)}</div></div>`;
  setTimeout(() => {
    const box = document.getElementById(id);
    if (!box) return;
    const btn = box.querySelector(".more");
    if (btn) btn.onclick = () => { box.querySelector(".list").insertAdjacentHTML("beforeend", rows.slice(limit).map(item).join("")); btn.remove(); };
  });
  return `<div id="${id}"><div class="list">${rows.slice(0, limit).map(item).join("")}</div>${rows.length > limit ? `<button class="more">Mostra tutti (${rows.length})</button>` : ""}</div>`;
}

// apertura del dettaglio conto (delegata)
document.addEventListener("click", (e) => {
  const li = e.target.closest("[data-doc]");
  if (li) openConto(li.dataset.doc);
});
async function openConto(id) {
  openSheet(`<div class="empty">Carico il conto…</div>`);
  try {
    const { head: h, righe } = await api(`conto/${id}`);
    const sum = righe.reduce((s, r) => s + r.importo, 0);
    openSheet(`<h3>${esc(h.cliente || "Conto")}</h3>
      <div class="meta">${esc(fmtDay(h.giorno, { weekday: "long", year: true }))}${h.ts ? " · " + hhmm(h.ts) : ""} · ${esc(h.servizio)} · n. ${esc(h.num)}<br>${esc(h.pagamento)}${h.saldato === 0 && h.dasaldare > 0 ? ` · <b>da saldare ${E2(h.dasaldare)}</b>` : ""}</div>
      <table>${righe.map((r) => `<tr><td>${esc(r.piatto)}</td><td class="n">${r.qta ? `${dec1.format(r.qta)} × <small class="unit">${E2(r.importo / r.qta)}</small>` : ""}</td><td class="n">${E2(r.importo)}</td></tr>`).join("")}
      <tr class="tot"><td>Totale conto, IVA inclusa</td><td></td><td class="n">${E2(h.tot)}</td></tr></table>
      ${Math.abs(sum - h.tot) > 0.05 ? `<p class="note">Le righe sommano ${E2(sum)}: la differenza è uno sconto o un arrotondamento fatto sul conto.</p>` : ""}`);
  } catch (err) {
    openSheet(`<div class="err">${esc(err.message)}</div>`);
  }
}
function openSheet(html) {
  $("#sheetbody").innerHTML = html;
  $("#sheet").classList.add("on"); $("#sheetbg").classList.add("on");
}
function closeSheet() { $("#sheet").classList.remove("on"); $("#sheetbg").classList.remove("on"); }
$("#sheetbg").onclick = closeSheet;
$("#sheetclose").onclick = closeSheet;

// ------------------------------------------------------------ pagina: Oggi
// apre Vendite sul giorno indicato, sulla lista dei conti o dei prodotti
function openVenditeGiorno(giorno, vista) {
  state.venPreset = giorno === iso(new Date()) ? "oggi" : "custom";
  state.venCustom = [giorno, giorno];
  state.venCat = null;
  state.venView = vista;
  store.set("venView", vista);
  go("vendite");
}
async function viewOggi(v, alive) {
  const d = await api("oggi", { giorno: state.giorno });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  state.giorno = d.giorno;
  renderPeriodBar();
  const k = d.kpi, ws = d.settimana_scorsa, ly = d.anno_scorso, m = d.media_stesso_giorno;
  const dow = GIORNI[(parse(d.giorno).getDay() || 7)].toLowerCase();
  const nothing = !k.conti;
  const rp = d.ripartizione;
  const copOff = d.riduzioni && d.riduzioni.offerti ? Math.round(d.riduzioni.offerti.coperti || 0) : 0;
  const contiOff = d.riduzioni && d.riduzioni.offerti ? d.riduzioni.offerti.conti || 0 : 0;
  // anno prima, stesso giorno: periodo e valore accanto alla variazione
  const pg = parse(d.prev_giorno || d.giorno);
  const fmtPg = `${pg.getDate()} ${MESI[pg.getMonth()]} ${pg.getFullYear()}`;
  const prevLine = (dl, txt) => `${dl}<span class="was prevline">${txt}</span>`;
  v.innerHTML = `
  <div class="card hero" data-govendite="prodotti">
    <div class="label">Incasso pagante della giornata, IVA inclusa</div>
    <div class="big">${E2(k.incasso)} ${k.incasso ? imp2(k.netto) : ""}</div>
    ${alPosto(d.riduzioni, k.incasso)}
    ${payBox(d.pagamenti, d.riduzioni, k.incasso)}
    <div class="deltas">
      ${nothing ? "<span>Nessun conto registrato in questo giorno.</span>" : ""}
    </div>
  </div>
  <div class="tiles" data-govendite="conti">
    ${tile("Coperti", N(k.coperti), `${rp && (rp.pizzeria.coperti || rp.ristorante.coperti) ? `${N(rp.ristorante.coperti)} ristorante · ${N(rp.pizzeria.coperti)} pizzeria` : ""}${copOff ? `<span class="was prevline" style="color:var(--bad)">+ ${plural(copOff, "coperto offerto", "coperti offerti")} non conteggiati</span>` : ""}`)}
    ${tile("Conti", N(k.conti), (k.in_corso ? `<span class="was" style="color:var(--good)">di cui ${N(k.in_corso)} in corso (${E2(k.in_corso_tot)})</span>` : "") + (contiOff ? `<span class="was prevline" style="color:var(--bad)">+ ${plural(contiOff, "conto offerto", "conti offerti")} non conteggiati</span>` : ""))}
    ${tile("Media a tavolo", E2(k.media_tavolo), k.tavoli_cop ? `su ${plural(k.tavoli_cop, "tavolo", "tavoli")} con coperto` : "")}
    ${tile("Spesa per coperto", E2(k.per_coperto))}
  </div>
  <div class="split" data-govendite="conti">
    ${tile("Pranzo", E(k.pranzo), `${N(k.coperti_pranzo)} coperti`)}
    ${tile("Cena", E(k.cena), `${N(k.coperti_cena)} coperti`)}
  </div>
  ${rp && !nothing ? ripHtml(rp, { compatto: true }) : ""}

  ${sec("Il mese e l'anno", "confronto con l'anno prima fino allo stesso giorno")}
  <div class="tiles">
    ${tile(`Da inizio ${MESI[parse(d.giorno).getMonth()]}`, E(d.mtd.incasso), prevLine(delta(d.mtd.incasso, d.mtd_prev.incasso, { money: true }), `dal 1° ${MESI[pg.getMonth()]} al ${fmtPg}: ${E(d.mtd_prev.incasso)}`))}
    ${tile(`Da inizio ${parse(d.giorno).getFullYear()}`, E(d.ytd.incasso), prevLine(delta(d.ytd.incasso, d.ytd_prev.incasso, { money: true }), `dal 1° gen al ${fmtPg}: ${E(d.ytd_prev.incasso)}`))}
    ${tile("Coperti del mese", N(d.mtd.coperti), prevLine(delta(d.mtd.coperti, d.mtd_prev.coperti, { money: true, fmt: N }), `dal 1° ${MESI[pg.getMonth()]} al ${fmtPg}: ${N(d.mtd_prev.coperti)}`))}
    ${tile("Coperti dell'anno", N(d.ytd.coperti), prevLine(delta(d.ytd.coperti, d.ytd_prev.coperti, { money: true, fmt: N }), `dal 1° gen al ${fmtPg}: ${N(d.ytd_prev.coperti)}`))}
  </div>

  ${d.orari.length ? `${sec("Conti chiusi per ora")}<div class="card"><div class="chart-box small"><canvas id="cOre"></canvas></div></div>` : ""}

  ${d.top.length ? `${sec("Più venduti oggi")}<div class="card">${hbars(d.top.slice(0, 8), { prev: null, meta: (r) => `<span>${dec1.format(r.qta)} pz</span><span>${esc(r.categoria)}</span>` })}</div>` : ""}

  ${d.pagamenti.length ? `${sec("Pagamenti")}<div class="card">${hbars(d.pagamenti, { prev: null, meta: (r) => `<span>${plural(r.conti, "conto", "conti")}</span>` })}</div>` : ""}

  ${sec("Conti della giornata", plural(k.conti, "conto", "conti"))}
  <div class="card pad0">${contiList(d.conti, { limit: 25 })}</div>
  ${versionLine()}`;
  if (hasSec("vendite") && !nothing) {
    v.querySelectorAll("[data-govendite]").forEach((el) => {
      el.classList.add("golink");
      el.onclick = () => openVenditeGiorno(d.giorno, el.dataset.govendite);
    });
  }

  if (d.orari.length) {
    const hours = [];
    const order = (h) => (h < 5 ? h + 24 : h);
    const mn = Math.min(...d.orari.map((r) => order(r.ora))), mx = Math.max(...d.orari.map((r) => order(r.ora)));
    for (let h = mn; h <= mx; h++) hours.push(h);
    const map = Object.fromEntries(d.orari.map((r) => [order(r.ora), r]));
    chart($("#cOre"), {
      type: "bar",
      data: { labels: hours.map((h) => `${String(h % 24).padStart(2, "0")}`), datasets: [{ label: "Incasso", data: hours.map((h) => map[h]?.incasso || 0), backgroundColor: css("--series-1"), borderRadius: 4, maxBarThickness: 26 }] },
      options: { maintainAspectRatio: false, scales: { y: { ...gridY, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
        plugins: { tooltip: { callbacks: { title: (it) => `ore ${it[0].label}:00`, label: (c) => ` ${E(c.raw)} · ${map[hours[c.dataIndex]]?.conti || 0} conti` } } } },
    });
  }
}

// ------------------------------------------------------------ pagina: Andamento
// Vendite: riepilogo per categoria (tavoli, eventi, camere)
function ridHtml(rid) {
  if (!rid || !rid.per_giorno || !rid.per_giorno.length) return "";
  const g = rid.per_giorno;
  return `${sec("Conti offerti e arrotondamenti", "per giornata")}
  <div class="card pad0"><table class="ivat"><tr><th>Giorno</th><th>Conti offerti</th><th>Arrotondamenti</th></tr>
  ${g.slice(0, 62).map((r) => `<tr data-day="${r.giorno}" class="click"><td>${esc(fmtDay(r.giorno, { weekday: "short" }))}</td><td>${r.offerti ? E2(r.offerti) : "—"}</td><td>${r.arrotondamenti ? E2(r.arrotondamenti) : "—"}</td></tr>`).join("")}
  <tr class="tot"><td>Totale</td><td>${E2(rid.offerti.tot)}</td><td>${E2(rid.arrotondamenti.tot)}</td></tr></table></div>
  ${g.length > 62 ? `<p class="note">Mostro le ultime 62 giornate; i totali sono dell'intero periodo.</p>` : ""}`;
}

function catHtml(rp, periodo) {
  if (!rp) return "";
  const P = rp.pizzeria, R = rp.ristorante, Ev = rp.eventi;
  const riga = (nome, cop, tot, extra = "") => `<div class="ct-row"><span>${nome}${cop != null ? `<small>${plural(cop, "coperto", "coperti")}${extra}</small>` : extra ? `<small>${extra}</small>` : ""}</span><b>${E2(tot)}</b></div>`;
  const tavoli = P.tot || R.tot ? `<div class="card ct">
    <div class="ct-h">Tavoli</div>
    ${riga("Pizzeria", P.coperti, P.tot, ` · ${plural(P.pizze, "pizza", "pizze")}`)}
    ${riga("Ristorante", R.coperti, R.tot)}
    <div class="ct-row tot"><span>Totale tavoli<small>${plural(P.coperti + R.coperti, "coperto", "coperti")}</small></span><b>${E2(P.tot + R.tot)}</b></div>
    <p class="rip-note">Divisione forfettaria: pizze alla pizzeria, primi, secondi e menù al ristorante; coperti pizzeria = numero di pizze; bevande, antipasti, contorni, dolci e coperto in proporzione ai coperti. Il totale è quello esatto dei conti.</p>
  </div>` : "";
  const As = rp.asporto;
  const asporto = As && As.tot ? `<div class="card ct">
    <div class="ct-h">Asporto</div>
    ${As.sub.map((x) => riga(x.nome, null, x.tot, x.conti ? plural(x.conti, "conto", "conti") : "")).join("")}
    <div class="ct-row tot"><span>Totale asporto<small>${plural(As.conti, "conto", "conti")} · ${plural(As.pizze, "pizza", "pizze")}</small></span><b>${E2(As.tot)}</b></div>
  </div>` : "";
  const Fe = rp.feste;
  const fmtG = (gs) => gs.map((g) => fmtDay(g, { weekday: false, year: periodo })).join(", ");
  const feste = Fe && Fe.tot ? `<div class="card ct">
    <div class="ct-h">Eventi a grosso numero</div>
    ${(rp.feste_lista || []).map((f) => riga(f.nome, null, f.tot, `${esc(fmtG(f.giorni))} · ${plural(f.conti, "conto", "conti")} · ${plural(f.coperti, "persona", "persone")}${f.adulti || f.bambini ? ` (${[f.adulti ? plural(f.adulti, "adulto", "adulti") : "", f.bambini ? plural(f.bambini, "bambino", "bambini") : ""].filter(Boolean).join(", ")})` : ""}${f.coperti ? ` · ${E2(f.tot / f.coperti)} a persona` : ""}`)).join("")}
    <div class="ct-row tot"><span>Totale feste<small>${plural(Fe.conti, "conto", "conti")} · ${plural(Fe.coperti, "persona", "persone")}</small></span><b>${E2(Fe.tot)}</b></div>
    <p class="rip-note">Conti con il menù della festa, o con un menù fisso nel giorno della festa (San Valentino, Pasqua, Pasquetta, 25 Aprile, 1° Maggio, 2 Giugno, Ferragosto, Natale…). Le pizze e la carta di quei giorni restano in pizzeria e ristorante.</p>
  </div>` : "";
  const ev = rp.eventi_lista || [];
  const evRow = (e) => {
    const chi = e.adulti || e.bambini ? [e.adulti ? plural(e.adulti, "adulto", "adulti") : "", e.bambini ? plural(e.bambini, "bambino", "bambini") : ""].filter(Boolean).join(" · ") : e.coperti ? plural(e.coperti, "persona", "persone") : "persone non indicate";
    const split = e.pizzeria && e.ristorante ? `pizzeria ${E2(e.pizzeria)} (${N(e.coperti_pizzeria)} cop.) · ristorante ${E2(e.ristorante)} (${N(e.coperti_ristorante)} cop.)` : e.pizzeria ? "pizzeria" : "ristorante";
    return `<div class="li click" data-doc="${e.iddoc}"><div class="t">${esc(e.nome)}<span class="tag">${esc(e.gruppo)}</span></div>
      <div class="s wrap">${esc(fmtDay(e.giorno, { weekday: "short", year: periodo }))} · ${chi}${e.menu ? " · menù" : ""}${e.pizze ? ` · ${plural(e.pizze, "pizza", "pizze")}` : ""} · ${split}</div>
      <div class="v">${E2(e.tot)}${e.coperti ? `<small class="pc">${E2(e.tot / e.coperti)} a persona</small>` : ""}</div></div>`;
  };
  const eventi = Ev.tot ? `<div class="card ct">
    <div class="ct-h">Banchetti</div>
    ${riga("Totale eventi", null, Ev.tot, `${plural(Ev.conti, "evento", "eventi")} · ${plural(Ev.coperti, "persona", "persone")}${Ev.adulti || Ev.bambini ? ` (${[Ev.adulti ? plural(Ev.adulti, "adulto", "adulti") : "", Ev.bambini ? plural(Ev.bambini, "bambino", "bambini") : ""].filter(Boolean).join(", ")})` : ""}`)}
    ${Ev.pizzeria ? riga("di cui pizzeria", Ev.coperti_pizzeria, Ev.pizzeria) : ""}
    ${Ev.ristorante ? riga("di cui ristorante", Ev.coperti_ristorante, Ev.ristorante) : ""}
    <div class="ct-sub">${Ev.sub.map((x) => `<div><span>${esc(x.nome)}<small>${plural(x.conti, "evento", "eventi")} · ${plural(x.coperti, "persona", "persone")}</small></span><b>${E2(x.tot)}</b></div>`).join("")}</div>
  </div>
  <div class="card pad0"><div class="list" id="evlist">${ev.slice(0, 15).map(evRow).join("")}</div>${ev.length > 15 ? `<button class="more" id="evmore">Mostra tutti gli eventi (${ev.length})</button>` : ""}</div>` : "";
  const cam = rp.camere_lista || [];
  const C = rp.camere;
  const camere = C.tot ? `<div class="card ct">
    <div class="ct-h">Camere privati</div>
    ${C.sub.map((x) => riga(x.nome, null, x.tot, plural(x.conti, "conto", "conti"))).join("")}
    <div class="ct-row tot"><span>Totale camere<small>${plural(C.conti, "conto", "conti")}</small></span><b>${E2(C.tot)}</b></div>
  </div>
  <div class="card pad0"><div class="list">${cam.map((c) => `<div class="li"><div class="t">${esc(c.nome)}<span class="tag">${esc(c.struttura)}</span></div>
    <div class="s wrap">${plural(c.conti, "conto", "conti")} · ${plural(Math.round(c.qta), "notte o persona", "notti o persone")}${c.mezza_pensione ? ` · mezza pensione ${E2(c.mezza_pensione)}` : ""}${c.extra ? ` · consumi ${E2(c.extra)} (vanno a ristorante/pizzeria)` : ""}${periodo ? ` · ${esc(fmtDay(c.dal, { weekday: false }))} – ${esc(fmtDay(c.al, { weekday: false }))}` : ""}</div>
    <div class="v">${E2(c.tot)}</div></div>`).join("")}</div></div>` : "";
  const dt = rp.ditte || {};
  const ditte = dt.banco_n ? `<p class="note">Non contati qui: ${plural(dt.banco_n, "conto", "conti")} di ditte (${E2(dt.banco_tot)}), che sono nelle fatture.</p>` : "";
  if (!tavoli && !asporto && !feste && !eventi && !camere) return "";
  window.__evRow = evRow; window.__evAll = ev;
  return `${sec("Riepilogo per categoria")}${tavoli}${asporto}${feste}${eventi}${camere}${ditte}`;
}

// incasso diviso per pagamento + nota dei conti offerti (che non sono nell'incasso)
// nota rossa sotto l'incasso pagante: quanto sarebbe stato senza conti offerti e arrotondamenti
function alPosto(rid, incasso) {
  if (!rid) return "";
  const meno = ((rid.offerti && rid.offerti.tot) || 0) + ((rid.arrotondamenti && rid.arrotondamenti.tot) || 0);
  if (meno < 0.005) return "";
  const pct = incasso ? new Intl.NumberFormat("it-IT", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(meno / incasso) : "";
  return `<div class="alposto">al posto di <b>${E2(incasso + meno)}</b> · −${E2(meno)} tra conti offerti e arrotondamenti${pct ? `<span class="tot">Hai scontato in tutto il <b>${pct}</b> dell'incasso</span>` : ""}</div>`;
}

function payBox(pag, rid, incasso) {
  const righe = (pag || []).filter((r) => Math.abs(r.incasso) >= 0.005);
  const of = rid && rid.offerti && rid.offerti.conti ? rid.offerti : null;
  const ar = rid && rid.arrotondamenti && rid.arrotondamenti.tot ? rid.arrotondamenti : null;
  if (!righe.length && !of && !ar) return "";
  const pct = (x) => new Intl.NumberFormat("it-IT", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(x / incasso);
  const frasi = incasso ? [of && of.tot ? `offerto il <b>${pct(of.tot)}</b>` : "", ar ? `arrotondato il <b>${pct(ar.tot)}</b>` : ""].filter(Boolean) : [];
  return `<div class="paybox">${righe.map((r) => `<div><span>${esc(r.k)}</span><b>${E2(r.incasso)}</b></div>`).join("")}
    ${of ? `<div class="off"><span>Conti offerti: ${plural(of.conti, "conto", "conti")}${of.coperti ? ` · ${plural(of.coperti, "coperto", "coperti")}` : ""}<small>valore pieno, non conteggiato nell'incasso</small></span><b>${E2(of.tot)}</b></div>` : ""}
    ${ar ? `<div class="off arr"><span>Arrotondamenti: ${plural(ar.righe, "riga", "righe")} su ${plural(ar.conti, "conto", "conti")}<small>sconti e arrotondamenti di riga, già tolti dall'incasso</small></span><b>−${E2(ar.tot)}</b></div>` : ""}
    ${frasi.length ? `<div class="off pct"><span>Hai ${frasi.join(", ")} dell'incasso</span></div>` : ""}</div>`;
}

// da dove arriva l'incasso: ristorante, pizzeria, eventi, camere (+ ditte a parte)
function ripHtml(rp, { compatto = false } = {}) {
  if (!rp) return "";
  const tot = rp.totale || 0;
  const pc = (x) => (tot ? pct0.format(x / tot) : "");
  const aree = [
    ["ristorante", "Ristorante", (a) => `${plural(a.coperti, "coperto", "coperti")} · ${plural(a.conti, "conto", "conti")}`],
    ["pizzeria", "Pizzeria", (a) => `${plural(a.coperti, "coperto", "coperti")} · ${plural(a.pizze, "pizza", "pizze")}`],
    ["asporto", "Asporto", (a) => `${plural(a.conti, "conto", "conti")} · ${plural(a.pizze, "pizza", "pizze")}`],
    ["feste", "Eventi a grosso numero", (a) => `${plural(a.conti, "conto", "conti")} · ${plural(a.coperti, "persona", "persone")}${a.adulti || a.bambini ? ` (${[a.adulti ? plural(a.adulti, "adulto", "adulti") : "", a.bambini ? plural(a.bambini, "bambino", "bambini") : ""].filter(Boolean).join(", ")})` : ""}`],
    ["eventi", "Banchetti", (a) => `${plural(a.conti, "evento", "eventi")} · ${plural(a.coperti, "persona", "persone")}`],
    ["camere", "Camere privati", (a) => plural(a.conti, "conto", "conti")],
  ].filter(([k]) => rp[k] && Math.abs(rp[k].tot) >= 0.01);
  const subMeta = (k, s) => (k === "feste" ? `${plural(s.conti, "conto", "conti")} · ${plural(s.coperti, "persona", "persone")}` : k === "asporto" ? (s.conti ? plural(s.conti, "conto", "conti") : "") : k === "eventi" ? `${plural(s.conti, "evento", "eventi")} · ${plural(s.coperti, "persona", "persone")}`
    : k === "camere" ? plural(s.conti, "conto", "conti")
    : s.coperti ? plural(s.coperti, "coperto", "coperti") : (k === "pizzeria" || k === "ristorante") && /proporzione/.test(s.nome) ? "" : plural(s.conti, "conto", "conti"));
  const blocco = ([k, nome, meta]) => {
    const a = rp[k];
    const subs = compatto && k !== "eventi" && k !== "feste" ? [] : a.sub;
    return `<div class="rip">
      <div class="rip-h"><div><b>${nome}</b><small>${meta(a)}</small></div><div class="n">${E2(a.tot)}<small>${pc(a.tot)}</small></div></div>
      <div class="rip-bar"><i style="width:${tot ? Math.max(0, Math.min(100, (a.tot / tot) * 100)) : 0}%"></i></div>
      ${subs.length ? `<div class="rip-sub">${subs.map((s) => `<div><span>${esc(s.nome)}<small>${subMeta(k, s)}</small></span><span class="n">${E2(s.tot)}</span></div>`).join("")}</div>` : ""}
      ${!compatto && a.proporzione && k === "ristorante" ? `<p class="rip-note">di cui ${E2(a.proporzione)} di bevande, antipasti, contorni, dolci e coperto attribuiti in proporzione ai coperti</p>` : ""}
    </div>`;
  };
  const dt = rp.ditte || {};
  const ditte = compatto
    ? (dt.banco_n ? `<p class="note">Esclusi ${plural(dt.banco_n, "conto", "conti")} di ditte (${E2(dt.banco_tot)}): contano nelle fatture.</p>` : "")
    : `<div class="card rip-ditte"><div class="rip-h"><div><b>Ditte (fatture /A)</b><small>${plural(dt.fatture_n || 0, "fattura", "fatture")} · ${plural(dt.clienti || 0, "cliente", "clienti")}</small></div><div class="n">${E2(dt.fatture_tot || 0)}</div></div>
      ${dt.banco_n ? `<p class="rip-note">${plural(dt.banco_n, "conto", "conti")} di ditte registrati anche al banco (${E2(dt.banco_tot)}: «Z - Ditta…», operai a mezza pensione) sono tolti dalle vendite al banco per non contarli due volte.</p>` : ""}</div>`;
  return `${sec(compatto ? "Com'è andata" : "Da dove arriva l'incasso", compatto ? "" : `al banco ${E(tot)}`)}
  <div class="card">${aree.map(blocco).join("") || '<div class="empty">Nessuna vendita</div>'}</div>
  ${ditte}
  ${compatto ? "" : `<p class="note">Al tavolo le pizze vanno alla pizzeria e primi, secondi e menù al ristorante; i coperti della pizzeria sono tanti quante le pizze (es. 1 pizza su 6 coperti = 1 pizzeria e 5 ristorante). Bevande, antipasti, contorni, dolci, coperto e sconti si dividono in proporzione ai coperti: i totali tornano sempre al centesimo.</p>`}`;
}

// riepilogo IVA del periodo: banco, fatture emesse, fatture ricevute
function ivaHtml(iv) {
  if (!iv || !iv.mesi || !iv.mesi.length) return "";
  const t = iv.tot;
  const saldo = t.banco + t.fatture - t.ricevute;
  const row = (nome, val, sub) => `<div class="li"><div class="t">${nome}</div><div class="s wrap">${sub}</div><div class="v">${E2(val)}</div></div>`;
  const mesi = iv.mesi.length > 1 ? `<div class="card pad0" style="margin-top:10px"><table class="ivat"><tr><th>Mese</th><th>Banco</th><th>Fatture</th><th>Ricevute</th><th>Saldo</th></tr>
    ${iv.mesi.map((m) => { const dd = parse(m.mese); const sl = m.banco + m.fatture - m.ricevute; return `<tr><td>${MESI[dd.getMonth()]} ${String(dd.getFullYear()).slice(2)}</td><td>${E(m.banco)}</td><td>${E(m.fatture)}</td><td>${E(m.ricevute)}</td><td class="${sl < 0 ? "good" : ""}">${E(sl)}</td></tr>`; }).join("")}</table></div>` : "";
  return `${sec("Riepilogo IVA", "nel periodo scelto")}
  <div class="card pad0"><div class="list">
    ${row("IVA vendite al banco", t.banco, `su ${E(t.banco_tot)} incassati · ${plural(t.banco_n, "conto", "conti")}`)}
    ${row("IVA fatture emesse", t.fatture, `su ${E(t.fatture_tot)} · ${plural(t.fatture_n, "fattura", "fatture")} /A${t.fatture_stimate ? ` · ${N(t.fatture_stimate)} stimate al 10%` : ""}`)}
    ${row("IVA fatture ricevute", t.ricevute, `su ${E(t.ricevute_tot)} · ${plural(t.ricevute_n, "fattura", "fatture")}${t.ricevute_senza ? ` · ${N(t.ricevute_senza)} senza importo IVA, escluse` : ""}`)}
    <div class="li ivasaldo"><div class="t">${saldo >= 0 ? "Saldo IVA a debito" : "Saldo IVA a credito"}</div><div class="s wrap">banco + fatture emesse − fatture ricevute</div><div class="v">${E2(Math.abs(saldo))}</div></div>
  </div></div>${mesi}
  <p class="note">Cifre indicative dai dati di Easyfatt e del registro SdI, note di credito sottratte: per la liquidazione fa fede il commercialista.</p>`;
}
// Reparti per anno: quanto ha incassato ogni reparto, con lo stesso periodo dell'anno prima
async function viewReparti(v, alive) {
  const d = await api("reparti", { anno: state.repAnno });
  if (!alive()) return;
  destroyCharts();
  const C = d.cur, P = d.prev;
  const pctF = (x, t) => (t ? pct0.format(x / t) : "");
  const dl = (a, b) => (b ? delta(a, b) : `<span class="was">—</span>`);
  const annoP = d.anno - 1;
  const righe = [
    ["Pizzeria (al tavolo)", "pizzeria", (r) => plural(r.coperti, "coperto", "coperti")],
    ["Asporto", "asporto", (r) => plural(r.conti, "conto", "conti")],
    ["Ristorante", "ristorante", (r) => plural(r.coperti, "coperto", "coperti")],
    ["Banchetti", "eventi", (r) => `${plural(r.conti, "evento", "eventi")} · ${plural(r.coperti, "persona", "persone")}`],
    ["Eventi a grosso numero", "feste", (r) => plural(r.coperti, "persona", "persone")],
    ["Camere privati", "camere", (r) => plural(r.conti, "conto", "conti")],
  ];
  const totAnno = C.totale + (C.ditte.fatture_tot || 0), totPrev = P.totale + (P.ditte.fatture_tot || 0);
  const row = (nome, meta, a, b, tot, cls = "") => `<tr class="${cls}"><td>${nome}${meta ? `<small>${meta}</small>` : ""}</td><td>${E(a)}<small>${pctF(a, tot)}</small></td><td>${dl(a, b)}<small>${E(b)} nel ${annoP}</small></td></tr>`;
  const feste = (C.feste_lista || []);
  const festeP = Object.fromEntries((P.feste_lista || []).map((f) => [f.nome, f]));
  const banch = C.eventi.sub || [];
  const banchP = Object.fromEntries((P.eventi.sub || []).map((x) => [x.nome, x]));
  v.innerHTML = `
  <div class="card hero">
    <div class="label">Totale ${d.anno}${d.al.slice(5) !== "12-31" ? ` fino al ${esc(fmtDay(d.al, { weekday: false }))}` : ""}, IVA inclusa</div>
    <div class="big">${E(totAnno)}</div>
    <div class="deltas"><span>${dl(totAnno, totPrev)} vs ${E(totPrev)} nello stesso periodo del ${annoP}</span>
    <span>banco pagato ${E(C.totale)} + ditte ${E(C.ditte.fatture_tot)}</span></div>
  </div>

  ${sec("Per reparto", `confronto con ${esc(fmtRange(d.prev_dal, d.prev_al))}`)}
  <div class="card pad0"><table class="reptab">
    <tr><th>Reparto</th><th>${d.anno}</th><th>vs ${annoP}</th></tr>
    ${righe.map(([nome, k, meta]) => row(nome, meta(C[k]), C[k].tot, P[k].tot, totAnno)).join("")}
    ${row("Totale al banco", "incasso pagato", C.totale, P.totale, totAnno, "sub")}
    ${row("Ditte (fatture /A)", `${plural(C.ditte.fatture_n, "fattura", "fatture")} · ${plural(C.ditte.clienti, "cliente", "clienti")}`, C.ditte.fatture_tot, P.ditte.fatture_tot, totAnno)}
    ${row(`Totale ${d.anno}`, "", totAnno, totPrev, totAnno, "tot")}
  </table></div>

  ${feste.length ? `${sec("Eventi a grosso numero", "festa per festa")}
  <div class="card pad0"><table class="reptab">
    <tr><th>Festa</th><th>${d.anno}</th><th>vs ${annoP}</th></tr>
    ${feste.map((f) => { const q = festeP[f.nome]; return `<tr><td>${esc(f.nome)}<small>${esc(f.giorni.map((g) => fmtDay(g, { weekday: false })).join(", "))} · ${plural(f.coperti, "persona", "persone")}${f.adulti || f.bambini ? ` (${N(f.adulti)} adulti, ${N(f.bambini)} bambini)` : ""}${f.coperti ? ` · ${E2(f.tot / f.coperti)} a persona` : ""}</small></td><td>${E(f.tot)}</td><td>${q ? dl(f.tot, q.tot) : '<span class="was">—</span>'}<small>${q ? `${E(q.tot)} · ${plural(q.coperti, "persona", "persone")}` : "non c'era"}</small></td></tr>`; }).join("")}
    ${row("Totale feste", plural(C.feste.coperti, "persona", "persone"), C.feste.tot, P.feste.tot, 0, "tot")}
  </table></div>` : ""}

  ${banch.length ? `${sec("Banchetti", "per tipo")}
  <div class="card pad0"><table class="reptab">
    <tr><th>Tipo</th><th>${d.anno}</th><th>vs ${annoP}</th></tr>
    ${banch.map((x) => { const q = banchP[x.nome]; return `<tr><td>${esc(x.nome)}<small>${plural(x.conti, "evento", "eventi")} · ${plural(x.coperti, "persona", "persone")}</small></td><td>${E(x.tot)}</td><td>${q ? dl(x.tot, q.tot) : '<span class="was">—</span>'}<small>${q ? E(q.tot) : "—"}</small></td></tr>`; }).join("")}
  </table></div>` : ""}

  <p class="note">Pizzeria e ristorante con la divisione forfettaria per coperti; banchetti = conti «Z - …»; feste = menù della festa o menù fisso nel giorno della festa; conti offerti e conti di ditte esclusi dal banco. ${d.anno === new Date().getFullYear() ? "Anno in corso: il confronto è con lo stesso periodo dell'anno prima." : ""}</p>
  ${versionLine()}`;
}

async function viewAndamento(v, alive) {
  const [dal, al] = period();
  const d = await api("andamento", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const c = d.kpi.cur, p = d.kpi.prev;
  // ogni riquadro dice con cosa si confronta: valore dell'anno prima e anno
  const pd = parse(d.kpi.prev_dal), pa = parse(d.kpi.prev_al);
  const annoPrima = pd.getFullYear() === pa.getFullYear() ? String(pd.getFullYear()) : `${pd.getFullYear()}/${String(pa.getFullYear()).slice(2)}`;
  const fmtR = (x) => `${x.getDate()} ${MESI[x.getMonth()]}`;
  const prevLabel = `${fmtR(pd)} – ${fmtR(pa)} ${pa.getFullYear()}`;
  const vs = (a, b, o = {}) => `${delta(a, b, { ...o, money: false })}<span class="was"> vs ${(o.fmt || N)(b)} nel ${annoPrima}</span>`;
  const copGiorno = (k) => (k.giorni ? k.coperti / k.giorni : 0);
  v.innerHTML = `
  <div class="card hero">
    <div class="label">Incasso pagante al banco del periodo, IVA inclusa (ditte escluse)</div>
    <div class="big">${E(c.incasso)} ${imp(c.netto)}</div>
    ${alPosto(d.riduzioni, c.incasso)}
    ${payBox(d.pagamenti, d.riduzioni, c.incasso)}
    <div class="deltas"><span>${delta(c.incasso, p.incasso, { money: true })} vs ${E(p.incasso)} nel ${annoPrima}</span><span>confronto con ${prevLabel}${(al && parse(al) - parse(dal) <= 31 * 864e5) ? ", stessi giorni della settimana" : ""}</span></div>
  </div>
  <div class="tiles four">
    ${tile("Coperti", N(c.coperti), vs(c.coperti, p.coperti))}
    ${tile("Conti", N(c.conti), vs(c.conti, p.conti))}
    ${tile("Media a tavolo", E(c.media_tavolo), vs(c.media_tavolo, p.media_tavolo, { fmt: E }))}
    ${tile("Spesa per coperto", E2(c.per_coperto), vs(c.per_coperto, p.per_coperto, { fmt: E2 }))}
    ${tile("Media al giorno", E(c.media_giorno), vs(c.media_giorno, p.media_giorno, { fmt: E }))}
    ${tile("Coperti al giorno", N(Math.round(copGiorno(c))), vs(copGiorno(c), copGiorno(p), { fmt: (x) => N(Math.round(x)) }))}
    ${tile("Giorni con vendite", N(c.giorni), `<span class="was">${N(p.giorni)} nel ${annoPrima}</span>`)}
    ${tile("Pizze", N(c.pizze), vs(c.pizze, p.pizze))}
  </div>

  <button class="linkcard" id="goReparti"><b>Reparti per anno</b><span>pizzeria, ristorante, banchetti, feste e ditte, anno per anno ›</span></button>
  ${ripHtml(d.ripartizione)}
  ${ridHtml(d.riduzioni)}

  ${sec("Andamento", { day: "per giorno", week: "per settimana", month: "per mese" }[d.serie.granularity])}
  <div class="card">
    <div class="seg" id="metric">${[["incasso", "Incasso"], ["coperti", "Coperti"], ["conti", "Conti"]].map(([k, l]) => `<button data-m="${k}" class="${state.metric === k ? "on" : ""}">${l}</button>`).join("")}</div>
    <div class="chart-box" style="margin-top:10px"><canvas id="cSerie"></canvas></div>
    <div class="legend"><span><i style="background:var(--series-1)"></i>periodo scelto</span><span><i style="background:var(--prev)"></i>anno prima</span></div>
  </div>

  ${sec("Giorni della settimana", "media per giorno di apertura")}
  <div class="card"><div class="chart-box small"><canvas id="cDow"></canvas></div></div>

  ${sec("Quando arrivano i conti", "giorno × ora di chiusura")}
  <div class="card">${heatmapHtml(d.heatmap)}</div>

  ${sec("Pranzo e cena")}
  <div class="card">${hbars(d.servizi.map((r) => ({ ...r, k: r.k === "n.d." ? "Senza orario" : r.k })), { meta: (r) => `<span>${plural(r.conti, "conto", "conti")}</span><span>${delta(r.incasso, r.prev_incasso, { label: "vs anno prima" })}</span>` })}${prevLegend}</div>

  ${sec("Tavoli, asporto ed eventi")}
  <div class="card">${hbars(d.canali, { meta: (r) => `<span>${plural(r.conti, "conto", "conti")}</span><span>${delta(r.incasso, r.prev_incasso, { label: "vs anno prima" })}</span>` })}${prevLegend}</div>

  ${sec("Come pagano i clienti")}
  <div class="card">${hbars(d.pagamenti, { meta: (r) => `<span>${plural(r.conti, "conto", "conti")}</span><span>${delta(r.incasso, r.prev_incasso, { label: "vs anno prima" })}</span>` })}${prevLegend}</div>

  ${sec("Giornate migliori")}
  <div class="card pad0"><div class="list">${d.top_giorni.map((r) => `<div class="li click" data-day="${r.giorno}"><div class="t">${esc(fmtDay(r.giorno, { weekday: "long", year: true }))}</div><div class="s">${N(r.coperti)} coperti · ${N(r.conti)} conti</div><div class="v">${E(r.incasso)}</div></div>`).join("") || '<div class="empty">Nessun dato</div>'}</div></div>
  ${hasSec("fatture") ? ivaHtml(d.iva) : ""}`;

  v.querySelectorAll("[data-day]").forEach((el) => (el.onclick = () => { state.giorno = el.dataset.day; go("oggi"); }));
  v.querySelectorAll("#metric button").forEach((b) => (b.onclick = () => { state.metric = b.dataset.m; v.querySelectorAll("#metric button").forEach((x) => x.classList.toggle("on", x === b)); drawSerie(d.serie); }));
  bindHeat(v, d.heatmap);
  drawSerie(d.serie);

  const dow = Object.fromEntries(d.settimana.map((r) => [r.dow, r]));
  chart($("#cDow"), {
    type: "bar",
    data: { labels: [1, 2, 3, 4, 5, 6, 7].map((i) => GG[i]), datasets: [{ data: [1, 2, 3, 4, 5, 6, 7].map((i) => dow[i]?.incasso_medio || 0), backgroundColor: css("--series-1"), borderRadius: 4, maxBarThickness: 34 }] },
    options: { maintainAspectRatio: false, scales: { y: { ...gridY, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
      plugins: { tooltip: { callbacks: { title: (it) => GIORNI[it[0].dataIndex + 1], label: (c) => { const r = dow[c.dataIndex + 1]; return r ? [` ${E(r.incasso_medio)} in media`, ` ${dec1.format(r.coperti_medi)} coperti in media`, ` ${r.giorni_aperti} giorni con vendite`] : " nessuna vendita"; } } } } },
  });
}
let serieChart = null;
function drawSerie(s) {
  const m = state.metric;
  const labels = s.points.map((p) => {
    const dd = parse(p.b);
    if (s.granularity === "month") return `${MESI[dd.getMonth()]} ${String(dd.getFullYear()).slice(2)}`;
    if (s.granularity === "week") return `${dd.getDate()} ${MESI[dd.getMonth()]}`;
    return `${dd.getDate()}/${dd.getMonth() + 1}`;
  });
  const fmt = m === "incasso" ? E : N;
  if (serieChart) { charts.splice(charts.indexOf(serieChart), 1); serieChart.destroy(); }
  const bar = s.granularity !== "day" || s.points.length <= 14;
  serieChart = chart($("#cSerie"), {
    type: bar ? "bar" : "line",
    data: { labels, datasets: [
      { label: "Periodo scelto", data: s.points.map((p) => p[m]), backgroundColor: css("--series-1"), borderColor: css("--series-1"), borderWidth: 2, borderRadius: 4, pointRadius: 0, pointHoverRadius: 5, tension: .25, maxBarThickness: 28, order: 1 },
      { label: "Anno prima", data: s.points.map((p) => p["prev_" + m]), backgroundColor: css("--prev"), borderColor: css("--prev"), borderWidth: 2, borderRadius: 4, pointRadius: 0, pointHoverRadius: 4, tension: .25, maxBarThickness: 28, order: 2, ...(bar ? {} : { borderDash: [5, 4] }) },
    ] },
    options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      scales: { y: { ...gridY, beginAtZero: true, ticks: { ...gridY.ticks, callback: m === "incasso" ? moneyTick : (x) => int.format(x) } }, x: noGridX },
      plugins: { tooltip: { callbacks: {
        title: (it) => { const p = s.points[it[0].dataIndex]; const dd = parse(p.b); return s.granularity === "month" ? dd.toLocaleDateString("it-IT", { month: "long", year: "numeric" }) : s.granularity === "week" ? `settimana dal ${fmtDay(p.b, { weekday: false })}` : fmtDay(p.b, { weekday: "long" }); },
        label: (c) => ` ${c.dataset.label}: ${fmt(c.raw)}`,
      } } } },
  });
}

function heatmapHtml(rows) {
  const order = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1];
  const map = {};
  rows.forEach((r) => (map[`${r.dow}-${r.ora}`] = r));
  const max = Math.max(1, ...rows.filter((r) => order.includes(r.ora)).map((r) => r.conti));
  const ramp = ["#f6ecd6", "#efdcae", "#e6c784", "#d6a33a", "#b88a2a", "#a8740f", "#8c6414", "#5e430b"];
  let h = `<div class="heat" style="grid-template-columns: 30px repeat(${order.length}, 1fr)"><div></div>${order.map((o) => `<div class="hl">${o % 3 === 0 || o === 0 ? String(o).padStart(2, "0") : ""}</div>`).join("")}`;
  for (let dw = 1; dw <= 7; dw++) {
    h += `<div class="hl row">${GG[dw]}</div>`;
    for (const o of order) {
      const r = map[`${dw}-${o}`];
      const bg = r ? ramp[Math.min(ramp.length - 1, Math.floor((r.conti / max) * (ramp.length - 1) + 0.0001))] : "";
      h += `<div class="hc" data-k="${dw}-${o}" ${bg ? `style="background:${bg}"` : ""} title="${GIORNI[dw]} ore ${o}: ${r ? r.conti + " conti" : "nessun conto"}"></div>`;
    }
  }
  return `${h}</div><div class="scale">meno <span class="g"></span> più conti</div><div class="heat-info" id="heatinfo">Tocca un quadratino per vedere i dettagli.</div>`;
}
function bindHeat(v, rows) {
  const map = {};
  rows.forEach((r) => (map[`${r.dow}-${r.ora}`] = r));
  v.querySelectorAll(".hc").forEach((c) => (c.onclick = () => {
    const [dw, o] = c.dataset.k.split("-").map(Number);
    const r = map[c.dataset.k];
    $("#heatinfo").innerHTML = `<b>${GIORNI[dw]}, ore ${String(o).padStart(2, "0")}–${String((o + 1) % 24).padStart(2, "0")}</b>: ${r ? `${N(r.conti)} conti, ${E(r.incasso)}` : "nessun conto"}`;
  }));
}

// ------------------------------------------------------------ pagina: Menù
async function viewMenu(v, alive) {
  const [dal, al] = period();
  const d = await api("menu", { dal, al, categoria: state.menuCat });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const cats = d.categorie;
  const piatti = [...d.piatti];
  const sorters = {
    incasso: (a, b) => b.incasso - a.incasso,
    qta: (a, b) => b.qta - a.qta,
    crescita: (a, b) => (b.qta - b.prev_qta) - (a.qta - a.prev_qta),
    calo: (a, b) => (a.qta - a.prev_qta) - (b.qta - b.prev_qta),
  };
  const real = piatti.filter((p) => !["Coperto", "Sconti e importi liberi"].includes(p.categoria));
  const sconti = cats.find((c) => c.k === "Sconti e importi liberi");
  piatti.sort(sorters[state.menuSort]);
  v.innerHTML = `
  ${sec("Categorie", "incasso IVA inclusa")}
  <div class="card">${hbars(cats.filter((c) => c.incasso > 0), { click: true, meta: (r) => `<span>${dec1.format(r.qta)} pz</span><span>${delta(r.incasso, r.prev_incasso, { label: "vs anno prima" })}</span>` })}${prevLegend}</div>
  ${sconti && sconti.incasso < 0 ? `<p class="note">Sconti e arrotondamenti fatti sui conti nel periodo: ${E(sconti.incasso)}.</p>` : ""}

  ${sec("Piatti e prodotti")}
  <div class="chips" id="cats" style="padding-top:0">${[[null, "Tutti"], ...cats.map((c) => [c.k, c.k])].map(([k, l]) => `<button class="chip ${state.menuCat === k ? "on" : ""}" data-c="${esc(k ?? "")}">${esc(l)}</button>`).join("")}</div>
  <div class="seg" id="msort" style="margin:6px 0 10px">${[["incasso", "Incasso"], ["qta", "Quantità"], ["crescita", "In crescita"], ["calo", "In calo"]].map(([k, l]) => `<button data-s="${k}" class="${state.menuSort === k ? "on" : ""}">${l}</button>`).join("")}</div>
  <div class="card pad0" id="plist"></div>

  ${sec("Matrice del menù", state.menuCat ? esc(state.menuCat) : "per categoria")}
  <p class="note">Ogni piatto è messo a confronto con gli altri della sua categoria: quanto si vende (quantità) e quanto rende (prezzo medio incassato).</p>
  <div class="quad">${quadrants(real)}</div>

  ${sec("Mai venduti nel periodo", `${d.non_venduti.length} articoli`)}
  <p class="note">Articoli visibili sul touch, con un prezzo, che nel periodo non sono mai stati battuti.</p>
  <div class="card pad0"><div class="list">${d.non_venduti.map((r) => `<div class="li"><div class="t">${esc(r.piatto)}</div><div class="s">${esc(r.categoria || "")}</div><div class="v">${E2(r.prezzo)}</div></div>`).join("") || '<div class="empty">Tutti gli articoli sono stati venduti almeno una volta</div>'}</div></div>`;

  const renderList = (limit) => {
    const rows = piatti.filter((r) => r.qta || r.prev_qta);
    $("#plist").innerHTML = `<div class="list">${rows.slice(0, limit).map((r) => `<div class="li"><div class="t">${esc(r.k)}</div>
      <div class="s">${dec1.format(r.qta)} pz${r.prezzo_medio ? ` · ${E2(r.prezzo_medio)} medi` : ""} · ${delta(r.qta, r.prev_qta, { label: "pz vs anno prima" }) || "anno prima: 0"}</div>
      <div class="v">${E(r.incasso)}<small>${esc(r.categoria)}</small></div></div>`).join("") || '<div class="empty">Nessuna vendita</div>'}</div>${rows.length > limit ? `<button class="more">Mostra tutti (${rows.length})</button>` : ""}`;
    const m = $("#plist .more");
    if (m) m.onclick = () => renderList(1000);
  };
  renderList(20);

  v.querySelectorAll(".bar-row.click").forEach((el) => (el.onclick = () => { state.menuCat = cats.filter((c) => c.incasso > 0)[+el.dataset.i].k; show(); }));
  v.querySelectorAll("#cats .chip").forEach((b) => (b.onclick = () => { state.menuCat = b.dataset.c || null; show(); }));
  v.querySelectorAll("#msort button").forEach((b) => (b.onclick = () => { state.menuSort = b.dataset.s; piatti.sort(sorters[state.menuSort]); v.querySelectorAll("#msort button").forEach((x) => x.classList.toggle("on", x === b)); renderList(20); }));
}
function quadrants(rows) {
  const byCat = {};
  rows.filter((r) => r.qta > 0 && r.prezzo_medio > 0).forEach((r) => (byCat[r.categoria] ||= []).push(r));
  const q = { star: [], horse: [], puzzle: [], dog: [] };
  Object.values(byCat).forEach((list) => {
    if (list.length < 3) return;
    const avgQ = list.reduce((s, r) => s + r.qta, 0) / list.length;
    const avgP = list.reduce((s, r) => s + r.incasso, 0) / list.reduce((s, r) => s + r.qta, 0);
    list.forEach((r) => {
      const pop = r.qta >= avgQ * 0.7, ric = r.prezzo_medio >= avgP;
      q[pop && ric ? "star" : pop ? "horse" : ric ? "puzzle" : "dog"].push(r);
    });
  });
  const box = (title, desc, list) => `<div class="card"><h3>${title}</h3><p>${desc}</p><ul>${list.sort((a, b) => b.incasso - a.incasso).slice(0, 8).map((r) => `<li>${esc(r.k.replace(/^[A-ZÀ-Ü ]+ - /, ""))}</li>`).join("") || "<li>—</li>"}</ul></div>`;
  return box("⭐ Stelle", "si vendono tanto e rendono bene: da tenere in vista", q.star)
    + box("🐴 Cavalli da tiro", "si vendono tanto ma rendono meno: valuta il prezzo", q.horse)
    + box("❓ Enigmi", "rendono bene ma si vendono poco: da proporre di più", q.puzzle)
    + box("🐢 Da ripensare", "si vendono poco e rendono poco", q.dog);
}

// ------------------------------------------------------------ pagina: Costi
async function viewCosti(v, alive, inFatture = false) {
  const [dal, al] = period();
  const d = await api("costi", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const ratio = d.incassi_netto ? d.cur.netto / d.incassi_netto : null;
  v.innerHTML = `
  ${inFatture ? fattSubnav() : ""}
  <div class="card hero">
    <div class="label">Fatture fornitori registrate, IVA inclusa</div>
    <div class="big">${E(d.cur.tot)} ${imp(d.cur.netto)}</div>
    <div class="deltas"><span>${delta(d.cur.tot, d.prev.tot, { invert: true, money: true })} vs anno prima</span><span>${N(d.cur.fatture)} fatture</span></div>
  </div>
  <div class="tiles">
    ${tile("Incassi al banco", `${E(d.incassi_tot)}`)}
    ${tile("Costi su incassi", ratio == null ? "—" : pct0.format(ratio), "calcolato sugli imponibili")}
    ${tile("Differenza indicativa", E(d.incassi_tot - d.cur.tot))}
    ${tile("Fatture registrate", N(d.cur.fatture), delta(d.cur.fatture, d.prev.fatture, { invert: true }))}
  </div>
  <p class="note">Conta solo le fatture registrate in Easyfatt: stipendi, contributi, F24 e spese non registrate non ci sono. La differenza è un'indicazione, non un bilancio.</p>

  ${sec("Incassi e costi per mese", "ultimi 12 mesi, IVA inclusa")}
  <div class="card"><div class="chart-box"><canvas id="cMesi"></canvas></div>
    <div class="legend"><span><i class="box" style="background:var(--series-1)"></i>incassi al banco</span><span><i class="box" style="background:var(--series-2)"></i>fatture fornitori</span></div></div>

  ${sec("Fornitori", `${d.fornitori.length} nel periodo · tocca per lo storico`)}
  <div class="card" id="fornbars">${hbars(d.fornitori.slice(0, 15), { click: true, val: "tot", prev: "prev_tot", meta: (r) => `<span>${N(r.fatture)} fatture</span><span>${delta(r.tot, r.prev_tot, { invert: true, label: "vs anno prima" })}</span>` })}${prevLegend}</div>

  ${sec("Fatture non saldate",  d.da_pagare.length ? E(d.da_pagare.reduce((s, r) => s + r.dasaldare, 0)) : "")}
  <div class="card pad0"><div class="list">${d.da_pagare.map((r) => `<div class="li click forn-row" data-forn="${r.idanagr ?? ""}" data-fnome="${esc(r.fornitore)}"><div class="t">${esc(r.fornitore)}</div><div class="s">${esc(fmtDay(r.data, { weekday: false, year: true }))} · n. ${esc(r.numdoc || "")} · ${esc(r.pagamento || "")}</div><div class="v">${E2(r.dasaldare)}</div></div>`).join("") || '<div class="empty">Nessuna fattura del periodo risulta da saldare in Easyfatt</div>'}</div></div>

  ${sec("Ultime fatture")}
  <div class="card pad0"><div class="list">${d.ultime.map((r) => `<div class="li click forn-row" data-forn="${r.idanagr ?? ""}" data-fnome="${esc(r.fornitore)}"><div class="t">${esc(r.fornitore)}</div><div class="s">${esc(fmtDay(r.data, { weekday: false, year: true }))} · n. ${esc(r.numdoc || "")} · ${esc(r.pagamento || "")}</div><div class="v">${E2(r.tot)}</div></div>`).join("") || '<div class="empty">Nessuna fattura nel periodo</div>'}</div></div>`;

  if (inFatture) bindFattSubnav(v);
  v.querySelectorAll("#fornbars .bar-row.click").forEach((el) => (el.onclick = () => { const f = d.fornitori[+el.dataset.i]; openFornitore(f.idanagr, f.k); }));
  chart($("#cMesi"), {
    type: "bar",
    data: { labels: d.mesi.map((r) => { const x = parse(r.mese); return `${MESI[x.getMonth()]} ${String(x.getFullYear()).slice(2)}`; }), datasets: [
      { label: "Incassi al banco", data: d.mesi.map((r) => r.incassi_tot), backgroundColor: css("--series-1"), borderRadius: 4, maxBarThickness: 22 },
      { label: "Fatture fornitori", data: d.mesi.map((r) => r.costi_tot), backgroundColor: css("--series-2"), borderRadius: 4, maxBarThickness: 22 },
    ] },
    options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false }, datasets: { bar: { categoryPercentage: .7, barPercentage: .9 } },
      scales: { y: { ...gridY, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
      plugins: { tooltip: { callbacks: { label: (c) => { const r = d.mesi[c.dataIndex]; return ` ${c.dataset.label}: ${E(c.raw)}`; }, footer: (it) => { const r = d.mesi[it[0].dataIndex]; return r.incassi_netto ? `Costi = ${pct0.format(r.costi_netto / r.incassi_netto)} degli incassi (imponibili)` : ""; } } } } },
  });
}



// ------------------------------------------------------------ pagina: Fatture (emesse /A e fornitori)
async function viewFatture(v, alive) {
  if (state.fattSub === "fornitori") return viewRicevute(v, alive);
  const [dal, al] = period();
  const d = await api("fatture", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const c = d.cur;
  v.innerHTML = `
  ${fattSubnav()}
  <div class="card hero">
    <div class="label">Fatturato emesso (serie /A) ${esc(periodLabel())}, IVA inclusa</div>
    <div class="big">${E(c.totale)} </div>
  </div>

  ${sec("Fatturato per mese", "IVA inclusa")}
  <div class="card"><div class="chart-box"><canvas id="cFattMesi"></canvas></div></div>

  ${listSwitch("emView", [["aziende", `Per azienda · ${N(d.clienti.length)}`], ["elenco", `Elenco · ${N(d.elenco.length)}`]])}
  <div id="emAziende" ${state.emView === "elenco" ? "hidden" : ""}>
    <input class="search" id="cq" type="search" placeholder="Cerca una ditta…" autocomplete="off">
    <div class="card pad0" id="clist"></div>
    <p class="note">Le aziende sono raggruppate per partita IVA (o codice fiscale): la stessa ditta scritta in modi diversi conta una volta sola. Tocca un'azienda per il report delle sue fatture.</p>
  </div>
  <div id="emElenco" ${state.emView === "elenco" ? "" : "hidden"}>
    <input class="search" id="fq" type="search" placeholder="Cerca per ditta o numero…" autocomplete="off">
    <div class="card pad0" id="flist"></div>
  </div>

  ${d.scartate.length ? `${sec("Scartate dallo SdI, da reinviare", `${d.scartate.length}`)}
  <div class="card pad0"><div class="list">${d.scartate.map((r) => `<div class="li"><div class="t">${esc(r.numdoc)} · ${esc(r.nome || "")}</div><div class="s">${esc(fmtDay(r.datadoc, { weekday: false, year: true }))} · ${esc(r.descstato || "scartata")}</div><div class="v">${E2(r.totale)}</div></div>`).join("")}</div></div>
  <p class="note">Fatture dell'ultimo anno che nel registro risultano solo scartate (per quel numero e quel cliente). Quelle scartate per "fattura duplicata" vanno riemesse con un numero nuovo. Se lo avete già fatto, ignoratele.</p>` : ""}
  <p class="note">Fonte: registro delle fatture elettroniche inviate allo SdI (serie /A). Per ogni numero conta l'ultimo invio valido; le scartate non sono sommate.</p>`;

  const renderInvoices = (limit) => {
    const q = ($("#fq").value || "").trim().toLowerCase();
    const rows = d.elenco.filter((r) => !q || r.nome.toLowerCase().includes(q) || r.numdoc.toLowerCase().includes(q));
    $("#flist").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `<div class="li click client-row" data-key="${esc(r.key)}">
      <div class="t">${esc(r.nome)}${r.tipo !== "Fattura" ? '<span class="tag">nota di credito</span>' : ""}</div>
      <div class="s">n. ${esc(r.numdoc)} · ${esc(fmtDay(r.datadoc, { year: true }))}</div>
      <div class="v">${E2(r.totale)}</div></div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="fmore">Mostra tutte (${rows.length})</button>` : ""}` : `<div class="empty">Nessuna fattura</div>`;
    const m = $("#fmore");
    if (m) m.onclick = () => renderInvoices(5000);
  };
  const renderClients = (limit) => {
    const q = ($("#cq").value || "").trim().toLowerCase();
    const rows = d.clienti.filter((r) => !q || r.k.toLowerCase().includes(q) || (r.piva || "").includes(q));
    const max = Math.max(1, ...rows.map((r) => r.totale));
    $("#clist").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `
      <div class="li click client-row" data-key="${esc(r.key)}">
        <div class="t">${esc(r.k)}</div>
        <div class="s">${r.piva ? `P.IVA ${esc(r.piva)} · ` : ""}ultima ${esc(fmtDay(r.ultima, { weekday: false, year: true }))}</div>
        <div class="v">${E(r.totale)}</div>
        <div style="grid-column:1/-1;height:4px;background:var(--heat-0);border-radius:2px;overflow:hidden;margin-top:4px"><div style="height:100%;width:${(r.totale / max * 100).toFixed(1)}%;background:var(--series-1)"></div></div>
      </div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="cmore">Mostra tutte (${rows.length})</button>` : ""}` : `<div class="empty">Nessuna azienda</div>`;
    const m = $("#cmore");
    if (m) m.onclick = () => renderClients(5000);
  };
  renderInvoices(20); renderClients(20);
  $("#fq").oninput = () => renderInvoices(20);
  $("#cq").oninput = () => renderClients(20);
  bindListSwitch(v, "emView", { aziende: "#emAziende", elenco: "#emElenco" });
  bindFattSubnav(v);
  monthChart("cFattMesi", d.mesi, "totale", "Fatturato");
}

async function viewRicevute(v, alive) {
  const [dal, al] = period();
  const d = await api("ricevute", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const c = d.cur;
  v.innerHTML = `
  ${fattSubnav()}
  <div class="card hero">
    <div class="label">Fatture ricevute dai fornitori ${esc(periodLabel())}, IVA inclusa</div>
    <div class="big">${E(c.totale)} </div>
  </div>

  ${sec("Fatture ricevute per mese", "IVA inclusa")}
  <div class="card"><div class="chart-box"><canvas id="cRicMesi"></canvas></div></div>

  ${listSwitch("riView", [["aziende", `Per fornitore · ${N(d.fornitori.length)}`], ["elenco", `Elenco · ${N(d.elenco.length)}`]])}
  <div id="riAziende" ${state.riView === "elenco" ? "hidden" : ""}>
    <input class="search" id="pq" type="search" placeholder="Cerca un fornitore…" autocomplete="off">
    <div class="card pad0" id="plist2"></div>
    <p class="note">Fornitori raggruppati per partita IVA. Tocca un fornitore per il report delle sue fatture.</p>
  </div>
  <div id="riElenco" ${state.riView === "elenco" ? "" : "hidden"}>
    <input class="search" id="rq" type="search" placeholder="Cerca per fornitore o numero…" autocomplete="off">
    <div class="card pad0" id="rlist"></div>
  </div>
  <p class="note">Fonte: registro delle fatture elettroniche ricevute dallo SdI, tutte, anche quelle non registrate in Easyfatt.</p>`;

  const renderList = (limit) => {
    const q = ($("#rq").value || "").trim().toLowerCase();
    const rows = d.elenco.filter((r) => !q || r.nome.toLowerCase().includes(q) || r.numdoc.toLowerCase().includes(q));
    $("#rlist").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `<div class="li click forn-ric" data-key="${esc(r.key)}">
      <div class="t">${esc(r.nome)}${r.tipo !== "Fattura" ? '<span class="tag">nota di credito</span>' : ""}</div>
      <div class="s">n. ${esc(r.numdoc)} · ${esc(fmtDay(r.datadoc, { year: true }))}</div>
      <div class="v">${E2(r.totale)}<small></small></div></div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="rmore">Mostra tutte (${rows.length})</button>` : ""}` : `<div class="empty">Nessuna fattura</div>`;
    const m = $("#rmore");
    if (m) m.onclick = () => renderList(5000);
  };
  const renderForn = (limit) => {
    const q = ($("#pq").value || "").trim().toLowerCase();
    const rows = d.fornitori.filter((r) => !q || r.k.toLowerCase().includes(q) || (r.piva || "").includes(q));
    const max = Math.max(1, ...rows.map((r) => r.totale));
    $("#plist2").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `
      <div class="li click forn-ric" data-key="${esc(r.key)}">
        <div class="t">${esc(r.k)}</div>
        <div class="s">${r.piva ? `P.IVA ${esc(r.piva)} · ` : ""}ultima ${esc(fmtDay(r.ultima, { weekday: false, year: true }))}</div>
        <div class="v">${E(r.totale)}</div>
        <div style="grid-column:1/-1;height:4px;background:var(--heat-0);border-radius:2px;overflow:hidden;margin-top:4px"><div style="height:100%;width:${(r.totale / max * 100).toFixed(1)}%;background:var(--series-2)"></div></div>
      </div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="pmore">Mostra tutti (${rows.length})</button>` : ""}` : `<div class="empty">Nessun fornitore</div>`;
    const m = $("#pmore");
    if (m) m.onclick = () => renderForn(5000);
  };
  renderList(20); renderForn(20);
  $("#rq").oninput = () => renderList(20);
  $("#pq").oninput = () => renderForn(20);
  bindListSwitch(v, "riView", { aziende: "#riAziende", elenco: "#riElenco" });
  bindFattSubnav(v);
  monthChart("cRicMesi", d.mesi, "totale", "Fatture ricevute", css("--series-2"));
}

function listSwitch(key, opts) {
  return `<div class="subnav" style="margin-top:18px"><div class="seg" data-switch="${key}">${opts.map(([k, l]) => `<button data-v="${k}" class="${(state[key] || "aziende") === k ? "on" : ""}">${l}</button>`).join("")}</div></div>`;
}
function bindListSwitch(v, key, panes) {
  v.querySelectorAll(`[data-switch="${key}"] button`).forEach((b) => (b.onclick = () => {
    state[key] = b.dataset.v; store.set(key, state[key]);
    v.querySelectorAll(`[data-switch="${key}"] button`).forEach((x) => x.classList.toggle("on", x === b));
    Object.entries(panes).forEach(([k, sel]) => { $(sel).hidden = k !== state[key]; });
  }));
}
function monthChart(id, mesi, field, label, color) {
  chart($("#" + id), {
    type: "bar",
    data: { labels: mesi.map((r) => { const x = parse(r.mese); return `${MESI[x.getMonth()]} ${String(x.getFullYear()).slice(2)}`; }), datasets: [
      { label, data: mesi.map((r) => r[field]), backgroundColor: color || css("--series-1"), borderRadius: 4, maxBarThickness: 26 },
    ] },
    options: { maintainAspectRatio: false, scales: { y: { ...gridY, beginAtZero: true, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
      plugins: { tooltip: { callbacks: { label: (x) => ` ${label}: ${E(x.raw)}` } } } },
  });
}

document.addEventListener("click", (e) => {
  const row = e.target.closest(".forn-ric[data-key]");
  if (row) openFornitoreRic(row.dataset.key);
});
async function openFornitoreRic(key) {
  openSheet(`<div class="empty">Carico le fatture…</div>`);
  try {
    const d = await api("ricevute/fornitore", { key });
    const f = d.fatture;
    if (!f.length) { openSheet(`<div class="empty">Nessuna fattura</div>`); return; }
    const tot = f.reduce((s, r) => s + r.totale, 0);
    const max = Math.max(1, ...d.anni.map((a) => a.totale));
    const follow = await followToggleHtml(key);
    openSheet(`<h3>${esc(f[0].nome)}</h3>
      <div class="meta">${f[0].piva ? `P.IVA ${esc(f[0].piva)}` : ""}${d.citta ? ` · ${esc(d.citta)}` : ""}<br>${N(f.length)} fatture dal ${esc(fmtDay(f[f.length - 1].datadoc, { weekday: false, year: true }))} · in tutto <b>${E(tot)}</b></div>
      ${follow}
      <div class="minibars">${d.anni.map((a) => `<div style="height:${Math.max(2, a.totale / max * 100)}%;background:var(--series-2)"><b>${moneyTick(a.totale)}</b><span>${a.anno}</span></div>`).join("")}</div>
      <div style="height:22px"></div>
      <table>${f.map((r) => `<tr><td>n. ${esc(r.numdoc)}<br><small style="color:var(--text-3)">${esc(fmtDay(r.datadoc, { year: true }))}${r.tipo !== "Fattura" ? " · nota di credito" : ""}</small></td><td class="n">${E2(r.totale)}<br><small style="color:var(--text-3)"></small></td></tr>`).join("")}
      <tr class="tot"><td>Totale IVA inclusa</td><td class="n">${E2(tot)}</td></tr></table>`);
    bindFollow(key);
  } catch (err) {
    openSheet(`<div class="err">${esc(err.message)}</div>`);
  }
}

const fattSubnav = () => `<div class="subnav"><div class="seg" id="fsub"><button data-f="emesse" class="${state.fattSub !== "fornitori" ? "on" : ""}">Emesse ai clienti</button><button data-f="fornitori" class="${state.fattSub === "fornitori" ? "on" : ""}">Fornitori</button></div></div>`;
function bindFattSubnav(v) {
  v.querySelectorAll("#fsub button").forEach((b) => (b.onclick = () => { state.fattSub = b.dataset.f; store.set("fattSub", state.fattSub); show(); }));
}
document.addEventListener("click", (e) => {
  const row = e.target.closest(".client-row[data-key]");
  if (row) openCliente(row.dataset.key);
});
async function openCliente(key) {
  openSheet(`<div class="empty">Carico le fatture…</div>`);
  try {
    const d = await api("fatture/cliente", { key });
    const f = d.fatture;
    if (!f.length) { openSheet(`<div class="empty">Nessuna fattura</div>`); return; }
    const tot = f.reduce((s, r) => s + r.totale, 0);
    const max = Math.max(1, ...d.anni.map((a) => a.totale));
    openSheet(`<h3>${esc(f[0].nome)}</h3>
      <div class="meta">${f[0].piva ? `P.IVA / CF ${esc(f[0].piva)} · ` : ""}${N(f.length)} documenti dal ${esc(fmtDay(f[f.length - 1].datadoc, { weekday: false, year: true }))} · in tutto <b>${E(tot)}</b></div>
      <div class="minibars">${d.anni.map((a) => `<div style="height:${Math.max(2, a.totale / max * 100)}%"><b>${moneyTick(a.totale)}</b><span>${a.anno}</span></div>`).join("")}</div>
      <div style="height:22px"></div>
      <table>${f.map((r) => `<tr><td>n. ${esc(r.numdoc)}<br><small style="color:var(--text-3)">${esc(fmtDay(r.datadoc, { year: true }))}${r.tipo !== "Fattura" ? " · nota di credito" : ""}</small></td><td class="n">${E2(r.totale)}</td></tr>`).join("")}
      <tr class="tot"><td>Totale IVA inclusa</td><td class="n">${E2(tot)}</td></tr></table>`);
  } catch (err) {
    openSheet(`<div class="err">${esc(err.message)}</div>`);
  }
}


document.addEventListener("click", (e) => {
  const row = e.target.closest(".forn-row");
  if (row) openFornitore(row.dataset.forn ? +row.dataset.forn : null, row.dataset.fnome);
});
async function openFornitore(id, nome) {
  openSheet(`<div class="empty">Carico lo storico…</div>`);
  try {
    const d = await api("fornitore", { id, nome: id ? null : nome });
    const an = d.anag || {};
    const regTot = d.registrate.reduce((s, r) => s + (r.tot || 0), 0);
    const sdiTot = d.sdi.reduce((s, r) => s + (r.tot || 0), 0);
    const daSaldare = d.registrate.filter((r) => r.saldato === 0 && r.dasaldare > 0);
    const useSdi = d.sdi.length > 0;
    const max = Math.max(1, ...d.anni.map((a) => (useSdi ? a.sdi : a.registrate)));
    const fattRow = (r, reg) => `<tr><td>n. ${esc(r.numdoc || "—")}<br><small style="color:var(--text-3)">${esc(fmtDay(reg ? r.data : r.datadoc, { year: true }))}${reg ? ` · ${esc(r.pagamento || "")}` : ""}</small>
      ${reg ? (r.saldato === 0 && r.dasaldare > 0 ? '<span class="tag warn">da saldare</span>' : "") : (r.registrata ? '<span class="tag">registrata</span>' : "")}</td>
      <td class="n">${E2(r.tot)}</td></tr>`;
    openSheet(`<h3>${esc(d.nome || "Fornitore")}</h3>
      <div class="meta">${an.piva ? `P.IVA ${esc(an.piva)}` : an.cf ? `CF ${esc(an.cf)}` : ""}${an.citta ? ` · ${esc(an.citta)}` : ""}<br>
        ${useSdi ? `${N(d.sdi.length)} fatture ricevute dallo SdI per <b>${E(sdiTot)}</b> · ` : ""}${N(d.registrate.length)} registrate in Easyfatt per <b>${E(regTot)}</b>
        ${daSaldare.length ? `<br><b style="color:var(--bad)">Da saldare: ${E2(daSaldare.reduce((s, r) => s + r.dasaldare, 0))}</b> (${daSaldare.length} fatture)` : ""}</div>
      ${d.anni.length ? `<div class="minibars">${d.anni.map((a) => { const val = useSdi ? a.sdi : a.registrate; return `<div style="height:${Math.max(2, val / max * 100)}%"><b>${moneyTick(val)}</b><span>${a.anno}</span></div>`; }).join("")}</div><div style="height:22px"></div>` : ""}
      ${d.registrate.length ? `<div class="sec" style="margin:10px 0 4px"><h2 style="font-size:18px">Registrate in Easyfatt</h2></div>
      <table>${d.registrate.slice(0, 200).map((r) => fattRow(r, true)).join("")}</table>` : ""}
      ${useSdi ? `<div class="sec" style="margin:16px 0 4px"><h2 style="font-size:18px">Ricevute dallo SdI</h2><span class="hint">tutte, anche non registrate</span></div>
      <table>${d.sdi.slice(0, 300).map((r) => fattRow(r, false)).join("")}</table>` : `<p class="note">Nessuna fattura elettronica ricevuta trovata per questo fornitore (manca la partita IVA in anagrafica?).</p>`}`);
  } catch (err) {
    openSheet(`<div class="err">${esc(err.message)}</div>`);
  }
}


// ------------------------------------------------------------ pagina: Vendite al banco
async function viewVendite(v, alive) {
  const [dal, al] = period();
  const d = await api("vendite", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const k = d.kpi;
  const cats = d.categorie.filter((c) => c.totale > 0 || c.qta > 0);
  // nell'elenco ci sono anche i conti offerti (fuori dall'incasso), così si possono aprire
  const offConti = ((d.riduzioni && d.riduzioni.conti_offerti) || []).map((r) => ({ ...r, offerto: true }));
  const tuttiConti = d.conti.concat(offConti).sort((a, b) => (String(b.giorno) + (b.ts || "")).localeCompare(String(a.giorno) + (a.ts || "")));
  if (state.venCat && !cats.find((c) => c.k === state.venCat)) state.venCat = null;
  v.innerHTML = `
  <div class="card hero">
    <div class="label">Venduto pagante al banco ${esc(periodLabel())}, IVA inclusa</div>
    <div class="big">${E(k.incasso)} ${k.incasso ? imp(k.netto) : ""}</div>
    <div class="deltas"><span>${plural(k.conti, "conto", "conti")}</span><span>${N(k.coperti)} coperti</span><span>media a tavolo ${E(k.media_tavolo)}</span>${k.coperti ? `<span>${E2(k.per_coperto)} a coperto</span>` : ""}</div>
    ${alPosto(d.riduzioni, k.incasso)}
    ${payBox(null, d.riduzioni, k.incasso)}
  </div>
  ${k.conti ? `${sec(d.granularity === "hour" ? "Venduto per ora" : "Venduto nel tempo", { hour: "ora di chiusura del conto", day: "per giorno", week: "per settimana", month: "per mese" }[d.granularity])}
  <div class="card"><div class="chart-box small"><canvas id="cVen"></canvas></div></div>` : `<div class="empty">Nessun conto in questo periodo.</div>`}

  ${catHtml(d.ripartizione, dal !== al)}

  ${listSwitch("venView", [["prodotti", `Prodotti · ${N(d.prodotti.length)}`], ["conti", `Elenco conti · ${N(tuttiConti.length)}`]])}
  <div id="vProd" ${state.venView === "conti" ? "hidden" : ""}>
    <input class="search" id="vq" type="search" placeholder="Cerca un prodotto…" autocomplete="off">
    <div class="chips" id="vcats" style="padding-top:0;margin-bottom:8px">${[[null, "Tutte", d.prodotti.length], ...cats.map((c) => [c.k, c.k, d.prodotti.filter((r) => r.categoria === c.k).length])].filter(([key, , n]) => !key || n).map(([key, l, n]) => `<button class="chip ${state.venCat === key ? "on" : ""}" data-c="${esc(key ?? "")}">${esc(l)} · ${N(n)}</button>`).join("")}</div>
    <div class="card pad0" id="vlist"></div>
    <p class="note">Tocca un prodotto per vedere in quali conti è stato venduto. <a href="#menu" id="toMenu">Analisi del menù</a>: matrice dei piatti e articoli mai venduti.</p>
  </div>
  <div id="vConti" ${state.venView === "conti" ? "" : "hidden"}>
    <input class="search" id="vcq" type="search" placeholder="Tavolo, cliente o numero…" autocomplete="off">
    <div class="card pad0" id="vclist"></div>
  </div>`;

  const renderProd = (limit) => {
    const q = ($("#vq").value || "").trim().toLowerCase();
    const rows = d.prodotti.filter((r) => (!state.venCat || r.categoria === state.venCat) && (!q || r.k.toLowerCase().includes(q)));
    const max = Math.max(1, ...rows.map((r) => Math.abs(r.totale)));
    $("#vlist").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `<div class="li click prod-row" data-p="${esc(r.k)}">
      <div class="t">${esc(r.k)}</div>
      <div class="s">${dec1.format(r.qta)} pz${r.prezzo_medio ? ` · ${E2(r.prezzo_medio)} cad.` : ""} · ${esc(r.categoria)}</div>
      <div class="v">${E2(r.totale)}</div>
      <div style="grid-column:1/-1;height:4px;background:var(--heat-0);border-radius:2px;overflow:hidden;margin-top:4px"><div style="height:100%;width:${(Math.abs(r.totale) / max * 100).toFixed(1)}%;background:var(--series-1)"></div></div></div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="vmore">Mostra tutti (${rows.length})</button>` : ""}` : `<div class="empty">Nessun prodotto</div>`;
    const m = $("#vmore");
    if (m) m.onclick = () => renderProd(5000);
  };
  const renderConti = (limit) => {
    const q = ($("#vcq").value || "").trim().toLowerCase();
    const rows = tuttiConti.filter((r) => !q || (r.cliente || "").toLowerCase().includes(q) || String(r.num) === q || (q === "offerto" && r.offerto));
    $("#vclist").innerHTML = rows.length ? `<div class="list">${rows.slice(0, limit).map((r) => `<div class="li click" data-doc="${r.iddoc}">
      <div class="t">${esc(r.cliente || "Senza nome")}${r.in_corso ? '<span class="tag live">in corso</span>' : ""}${r.canale === "Eventi" ? '<span class="tag">evento</span>' : ""}${r.offerto ? `<span class="tag warn">offerto</span>` : ""}</div>
      <div class="s">${dal === al ? "" : esc(fmtDay(r.giorno, { weekday: "short" })) + " · "}${r.ts ? hhmm(r.ts) : r.in_corso ? "ancora aperto" : "senza orario"}${r.in_corso ? "" : ` · ${esc(r.pagamento)}`}${perCop(r)} · n. ${esc(r.num)}</div>
      <div class="v">${E2(r.tot)}${r.offerto ? `<small class="off-v">valeva ${E2(r.lordo)}, non incassato</small>` : perCopV(r)}</div></div>`).join("")}</div>${rows.length > limit ? `<button class="more" id="vcmore">Mostra tutti (${rows.length})</button>` : ""}` : `<div class="empty">Nessun conto</div>`;
    const m = $("#vcmore");
    if (m) m.onclick = () => renderConti(10000);
  };
  renderProd(30); renderConti(30);
  $("#vq").oninput = () => renderProd(30);
  $("#vcq").oninput = () => renderConti(30);
  v.querySelectorAll("#vcats .chip").forEach((b) => (b.onclick = () => { state.venCat = b.dataset.c || null; v.querySelectorAll("#vcats .chip").forEach((x) => x.classList.toggle("on", x === b)); renderProd(30); }));
  bindListSwitch(v, "venView", { prodotti: "#vProd", conti: "#vConti" });
  const evm = $("#evmore");
  if (evm) evm.onclick = () => { $("#evlist").innerHTML = window.__evAll.map(window.__evRow).join(""); evm.remove(); };
  $("#toMenu").onclick = (e) => { e.preventDefault(); go("menu"); };
  v.querySelectorAll("#vlist").forEach((el) => (el.onclick = (e) => { const row = e.target.closest(".prod-row"); if (row) openProdotto(row.dataset.p, dal, al); }));

  if (k.conti) {
    const g = d.granularity;
    const labels = d.serie.map((r) => {
      if (g === "hour") return String(r.b).padStart(2, "0");
      const x = parse(r.b);
      return g === "month" ? `${MESI[x.getMonth()]} ${String(x.getFullYear()).slice(2)}` : `${x.getDate()}/${x.getMonth() + 1}`;
    });
    chart($("#cVen"), {
      type: "bar",
      data: { labels, datasets: [{ label: "Venduto", data: d.serie.map((r) => r.totale), backgroundColor: css("--series-1"), borderRadius: 4, maxBarThickness: 26 }] },
      options: { maintainAspectRatio: false, scales: { y: { ...gridY, beginAtZero: true, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
        plugins: { tooltip: { callbacks: {
          title: (it) => { const r = d.serie[it[0].dataIndex]; return g === "hour" ? `ore ${String(r.b).padStart(2, "0")}:00` : g === "month" ? parse(r.b).toLocaleDateString("it-IT", { month: "long", year: "numeric" }) : g === "week" ? `settimana dal ${fmtDay(r.b, { weekday: false })}` : fmtDay(r.b, { weekday: "long" }); },
          label: (c) => { const r = d.serie[c.dataIndex]; return [` ${E(r.totale)}`, ` ${plural(r.conti, "conto", "conti")}`]; },
        } } } },
    });
  }
}
async function openProdotto(nome, dal, al) {
  openSheet(`<div class="empty">Carico i conti…</div>`);
  try {
    const rows = await api("vendite/prodotto", { nome, dal, al });
    const q = rows.reduce((s, r) => s + r.qta, 0), t = rows.reduce((s, r) => s + r.importo, 0);
    openSheet(`<h3>${esc(nome)}</h3>
      <div class="meta">${esc(fmtRange(dal, al))} · ${dec1.format(q)} pz in ${plural(rows.length, "conto", "conti")} · <b>${E2(t)}</b> IVA inclusa</div>
      <table>${rows.map((r) => `<tr data-doc="${r.iddoc}" style="cursor:pointer"><td>${esc(r.cliente || "Senza nome")}${r.in_corso ? '<span class="tag live">in corso</span>' : ""}<br><small style="color:var(--text-3)">${esc(fmtDay(r.giorno, { year: dal.slice(0, 4) !== al.slice(0, 4) }))}${r.ts ? " · " + hhmm(r.ts) : ""} · n. ${esc(r.num)}</small></td>
        <td class="n">${dec1.format(r.qta)} × <small class="unit">${r.qta ? E2(r.importo / r.qta) : ""}</small></td><td class="n">${E2(r.importo)}</td></tr>`).join("")}</table>
      <p class="note">Tocca un conto per aprirlo.</p>`);
  } catch (err) {
    openSheet(`<div class="err">${esc(err.message)}</div>`);
  }
}

// ------------------------------------------------------------ pagina: Grafici
const YEAR_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const yearColor = (y) => YEAR_COLORS[((y - 2019) % 8 + 8) % 8];
async function viewGrafici(v, alive) {
  const d = await api("grafici");
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const anni = d.anni;
  const completi = anni.filter((a) => a.completo);
  const corrente = anni.find((a) => a.in_corso);
  const prec = corrente && anni.find((a) => a.anno === corrente.anno - 1);
  const oggi = parse(d.oggi);
  const finoA = oggi.toLocaleDateString("it-IT", { day: "numeric", month: "long" });
  const media = completi.length ? completi.reduce((s, a) => s + a.coperti, 0) / completi.length : null;
  const best = completi.reduce((b, a) => (!b || a.coperti > b.coperti ? a : b), null);
  const mostrati = anni.filter((a) => a.completo || a.in_corso);
  const lineYears = mostrati.slice(-5).map((a) => a.anno);

  v.innerHTML = `
  ${sec("Coperti per anno", "anni completi")}
  <div class="card">
    <div class="chart-box"><canvas id="cAnni"></canvas></div>
    <div class="legend"><span><i class="box" style="background:var(--series-1)"></i>anno completo</span>${corrente ? `<span><i class="box" style="background:#e6c784"></i>${corrente.anno}, fino al ${esc(finoA)}</span>` : ""}</div>
  </div>
  <div class="tiles">
    ${tile("Media anni completi", N(media), `${completi.length === 1 ? "solo il" : completi.length + " anni:"} ${completi.map((a) => a.anno).join(", ")}`)}
    ${tile("Anno migliore", best ? String(best.anno) : "—", best ? `${N(best.coperti)} coperti` : "")}
    ${corrente ? tile(`${corrente.anno} fino al ${esc(finoA)}`, N(corrente.coperti_ytd), prec ? `${delta(corrente.coperti_ytd, prec.coperti_ytd)} vs ${prec.anno} stesso periodo` : "") : ""}
    ${prec && prec.completo ? tile(`${prec.anno} intero`, N(prec.coperti), media ? delta(prec.coperti, media, { label: "vs media" }) : "") : ""}
  </div>

  ${sec("Coperti mese per mese", "un colore per anno")}
  <div class="card">
    <div class="chart-box" style="height:260px"><canvas id="cMesiAnni"></canvas></div>
    <div class="legend">${lineYears.map((y) => `<span><i style="background:${yearColor(y)};height:${y === oggi.getFullYear() ? 4 : 3}px"></i>${y}${y === oggi.getFullYear() ? " (in corso, tratteggio = mese non finito)" : ""}</span>`).join("")}</div>
  </div>

  ${sec("Anno per anno", "coperti, conti e incassi")}
  <div class="card table-scroll"><table class="ytable">
    <tr><th>Anno</th><th>Coperti</th><th>Conti</th><th>Incasso</th><th>€ a coperto</th><th>Giorni</th></tr>
    ${anni.slice().reverse().map((a) => `<tr class="${a.completo ? "" : "cur"}"><td>${a.anno}${a.in_corso ? "*" : !a.completo ? "°" : ""}</td><td>${N(a.coperti)}</td><td>${N(a.conti)}</td><td>${E(a.incasso)}</td><td>${a.coperti ? E2(a.incasso / a.coperti) : "—"}</td><td>${N(a.giorni)}</td></tr>`).join("")}
  </table></div>
  <p class="note">* anno in corso, fino a oggi. ° anno incompleto: i dati in Easyfatt partono dal ${esc(fmtDay(d.primo_giorno, { weekday: false, year: true }))}.
  I coperti sono stimati dalle righe COPERTO e dai menù a persona: ${completi.length ? `negli anni completi li ha il ${pct0.format(completi.reduce((s, a) => s + a.conti_con_coperti, 0) / Math.max(1, completi.reduce((s, a) => s + a.conti, 0)))} dei conti` : ""}. Il resto (asporto, camere, conti senza coperto) non conta coperti.</p>`;

  chart($("#cAnni"), {
    type: "bar",
    data: { labels: mostrati.map((a) => (a.in_corso ? `${a.anno}*` : String(a.anno))), datasets: [{
      data: mostrati.map((a) => a.coperti),
      backgroundColor: mostrati.map((a) => (a.in_corso ? "#e6c784" : css("--series-1"))),
      borderRadius: 4, maxBarThickness: 46,
    }] },
    options: { maintainAspectRatio: false, scales: { y: { ...gridY, beginAtZero: true, ticks: { ...gridY.ticks, callback: (x) => int.format(x) } }, x: noGridX },
      plugins: { tooltip: { callbacks: {
        title: (it) => { const a = mostrati[it[0].dataIndex]; return a.in_corso ? `${a.anno} fino al ${finoA}` : String(a.anno); },
        label: (c) => { const a = mostrati[c.dataIndex]; return [` ${N(a.coperti)} coperti`, ` ${N(a.conti)} conti · ${E(a.incasso)}`, a.coperti ? ` ${E2(a.incasso / a.coperti)} a coperto` : ""].filter(Boolean); },
      } } } },
  });

  const byYM = {};
  d.mesi.forEach((r) => (byYM[`${r.anno}-${r.mese}`] = r));
  chart($("#cMesiAnni"), {
    type: "line",
    data: { labels: MESI, datasets: lineYears.map((y) => {
      const cur = y === oggi.getFullYear();
      return {
        label: String(y),
        data: MESI.map((_, i) => (cur && i > oggi.getMonth() ? null : (byYM[`${y}-${i + 1}`]?.coperti || 0))),
        borderColor: yearColor(y), backgroundColor: yearColor(y),
        borderWidth: cur ? 3 : 2, pointRadius: cur ? 3 : 0, pointHoverRadius: 5, tension: .25, spanGaps: false,
        segment: cur ? { borderDash: (ctx) => (ctx.p1DataIndex === oggi.getMonth() ? [5, 4] : undefined) } : undefined,
      };
    }) },
    options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      scales: { y: { ...gridY, beginAtZero: true, ticks: { ...gridY.ticks, callback: (x) => int.format(x) } }, x: noGridX },
      plugins: { tooltip: { itemSort: (a, b) => b.datasetIndex - a.datasetIndex, callbacks: {
        title: (it) => MESI[it[0].dataIndex],
        label: (c) => (c.raw == null ? null : ` ${c.dataset.label}: ${N(c.raw)} coperti${+c.dataset.label === oggi.getFullYear() && c.dataIndex === oggi.getMonth() ? " (mese in corso)" : ""}`),
      } } } },
  });
}

// ------------------------------------------------------------ pagina: Altro
async function viewAltro(v, alive) {
  await loadPushSub();
  if (!hasSec("altro")) {
    if (!alive()) return;
    destroyCharts(); serieChart = null;
    v.innerHTML = `${settingsMenu()}${versionLine()}`;
    bindSettings(v);
    return;
  }
  const [dal, al] = period();
  const d = await api("altro", { dal, al });
  if (!alive()) return;
  destroyCharts(); serieChart = null;
  const m = d.meta || {};
  const totCred = d.crediti.reduce((s, r) => s + (r.dasaldare || 0), 0);
  v.innerHTML = `
  ${settingsMenu()}
  ${sec("Cerca un conto", "nel periodo scelto")}
  <input class="search" id="q" type="search" placeholder="Tavolo, cliente, evento o numero…" autocomplete="off">
  <div class="card pad0" id="qres"><div class="empty">Scrivi per cercare, oppure lascia vuoto e premi invio per vedere tutti i conti del periodo.</div></div>

  ${sec("Eventi e ricorrenze", `${d.eventi.length} nel periodo`)}
  <div class="card pad0"><div class="list">${d.eventi.map((r) => `<div class="li click" data-doc="${r.iddoc}"><div class="t">${esc(r.cliente.replace(/^z ?- ?/i, ""))}</div><div class="s">${esc(fmtDay(r.giorno, { year: true }))}${r.coperti ? ` · ${N(r.coperti)} persone` : ""}${r.coperti ? ` · ${E2(r.tot / r.coperti)} a persona` : ""}</div><div class="v">${E(r.tot)}</div></div>`).join("") || '<div class="empty">Nessun evento nel periodo</div>'}</div></div>
  <p class="note">Sono eventi i conti intestati a un nome che inizia con “Z -”, come fate già in Easyfatt.</p>

  ${d.camere.length ? `${sec("Camere", "incasso per mese")}<div class="card"><div class="chart-box small"><canvas id="cCamere"></canvas></div></div>` : ""}

  ${sec("Conti da saldare", d.crediti.length ? E(totCred) : "")}
  <div class="card pad0">${d.crediti.length ? contiListWithDay(d.crediti) : '<div class="empty">Nessun conto risulta da saldare</div>'}</div>

  ${sec("Aggiornamento dei dati")}
  <div class="card">
    <div class="li" style="padding:0 0 8px;border:0"><div class="t">Ultima copia dell'archivio</div><div class="s">${m.versione_archivio ? esc(new Date(m.versione_archivio).toLocaleString("it-IT")) : "—"} (caricata da Easyfatt su Drive)</div></div>
    <div class="li" style="padding:8px 0;"><div class="t">Ultimo aggiornamento della webapp</div><div class="s">${m.ultimo_sync ? esc(new Date(m.ultimo_sync).toLocaleString("it-IT")) : "—"} · controllo ogni 5 minuti</div></div>
    <div class="li" style="padding:8px 0 0;"><div class="t">Dati disponibili</div><div class="s">dal ${m.primo_giorno ? esc(fmtDay(m.primo_giorno, { weekday: false, year: true })) : "—"} al ${m.ultimo_giorno ? esc(fmtDay(m.ultimo_giorno, { weekday: false, year: true })) : "—"}</div></div>
  </div>

  ${sec("Come leggere i numeri")}
  <div class="card" style="font-size:13.5px;color:var(--text-2)">
    <p style="margin-top:0"><b>Incasso</b>: totale dei conti di vendita al banco, IVA inclusa.</p>
    <p><b>Giornata</b>: i conti chiusi dopo mezzanotte (fino alle 5) contano per la sera prima.</p>
    <p><b>Pranzo / cena</b>: in base all'ora di stampa del conto (prima delle 17 = pranzo).</p>
    <p><b>Coperti</b>: stima dalle righe “COPERTO” e dai menù a persona. Se un conto non ha né coperto né menù, non conta coperti.</p>
    <p><b>Confronto</b>: sempre con lo stesso periodo dell'anno prima; per periodi fino a un mese si confrontano gli stessi giorni della settimana.</p>
    <p style="margin-bottom:0">I dati sono in sola lettura: la webapp non modifica mai l'archivio di Easyfatt.</p>
  </div>
  <p style="text-align:center;margin:18px 0"><button class="btn" id="logout">Esci</button></p>
  ${versionLine()}`;
  bindSettings(v);
  $("#logout").onclick = doLogout;

  const q = $("#q");
  let timer;
  const search = async () => {
    const term = q.value.trim();
    $("#qres").classList.add("loading");
    try {
      const rows = await api("conti", { dal, al, q: term });
      $("#qres").innerHTML = contiListWithDay(rows);
    } catch (e) { $("#qres").innerHTML = `<div class="err">${esc(e.message)}</div>`; }
    $("#qres").classList.remove("loading");
  };
  q.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { if (q.value.trim().length >= 2) search(); }, 300); };
  q.onkeydown = (e) => { if (e.key === "Enter") { clearTimeout(timer); search(); q.blur(); } };

  if (d.camere.length) {
    chart($("#cCamere"), {
      type: "bar",
      data: { labels: d.camere.map((r) => { const x = parse(r.mese); return `${MESI[x.getMonth()]} ${String(x.getFullYear()).slice(2)}`; }), datasets: [{ data: d.camere.map((r) => r.incasso), backgroundColor: css("--series-1"), borderRadius: 4, maxBarThickness: 28 }] },
      options: { maintainAspectRatio: false, scales: { y: { ...gridY, ticks: { ...gridY.ticks, callback: moneyTick } }, x: noGridX },
        plugins: { tooltip: { callbacks: { label: (c) => ` ${E(c.raw)} · ${dec1.format(d.camere[c.dataIndex].qta)} notti/righe` } } } },
    });
  }
}
function contiListWithDay(rows) {
  if (!rows.length) return `<div class="empty">Nessun conto trovato</div>`;
  return `<div class="list">${rows.map((r) => `<div class="li click" data-doc="${r.iddoc}">
    <div class="t">${esc(r.cliente || "Senza nome")}${r.in_corso ? '<span class="tag live">in corso</span>' : ""}</div>
    <div class="s">${esc(fmtDay(r.giorno, { year: true }))}${r.ts ? " · " + hhmm(r.ts) : ""} · ${esc(r.pagamento)}${perCop(r)}</div>
    <div class="v">${E2(r.tot)}${perCopV(r)}</div></div>`).join("")}</div>${rows.length >= 200 ? '<div class="empty">Mostro i 200 conti più recenti: restringi la ricerca o il periodo.</div>' : ""}`;
}


// ------------------------------------------------------------ utente, permessi e azioni
let ME = { user: { ruolo: "owner", sezioni: [] } };
const isOwner = () => ME.user.ruolo === "owner" && !ME.impersonator;
const canManage = () => ["owner", "admin"].includes(ME.user.ruolo);
const hasSec = (s) => (ME.user.sezioni || []).includes(s);
const RUOLI = { owner: "Proprietario", admin: "Amministratore", reader: "Lettura (tutto)", viewer: "Solo sezioni scelte" };
const CANALI_DESC = { comande: "ogni nuova comanda e ogni conto chiuso", riepilogo: "ogni mattina, la giornata di ieri", fatture: "fatture /A scartate dallo SdI", fornitori: "nuove fatture dei fornitori seguiti", sistema: "archivio di Easyfatt fermo da più di 30 ore", app: "cosa cambia a ogni aggiornamento" };

async function post(path, data) {
  const r = await fetch(`/api/${path}`, { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(data || {}) });
  let j = {};
  try { j = await r.json(); } catch { /* vuota */ }
  if (r.status === 401 && j.error === "login") { location.href = "/login"; throw new Error("login"); }
  if (!r.ok) throw new Error(j.detail || j.error || `Errore ${r.status}`);
  return j;
}
const flash = (msg) => { toast(msg); setTimeout(() => $("#toast").classList.remove("on"), 2200); };
const when = (ts) => (ts ? new Date(ts).toLocaleString("it-IT", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "mai");

function settingsMenu() {
  const rows = [
    ["notifiche-imp", "Notifiche", pushStatusText()],
    ["account", "Account e sicurezza", `${esc(ME.user.nome || ME.user.email)} · ${ME.user.passkeys ? plural(ME.user.passkeys, "passkey", "passkey") : "nessuna passkey"}${ME.user.totp ? " · codice attivo" : ""}`],
    ...(isStandalone() ? [] : [["installa", "Installa l'app", "icona sulla schermata Home"]]),
    ...(hasSec("andamento") ? [["reparti", "Reparti per anno", "pizzeria, ristorante, banchetti, feste, ditte"]] : []),
    ...(isOwner() ? [["utenti", "Utenti e permessi", "famiglia e collaboratori"], ["registro", "Registro accessi", "chi è entrato e quando"]] : []),
  ];
  return `${sec("Impostazioni")}<div class="card pad0"><div class="list">${rows.map(([k, t, s]) => `<div class="li click" data-set="${k}"><div class="t">${t}</div><div class="s">${s}</div><div class="v chev">›</div></div>`).join("")}</div></div>`;
}
function bindSettings(v) {
  v.querySelectorAll("[data-set]").forEach((el) => (el.onclick = () => ({ reparti: () => go("reparti"), "notifiche-imp": openPushSettings, account: openAccount, installa: openInstall, utenti: openUsers, registro: openLog })[el.dataset.set]()));
}

// ---- account: password, passkey, codice
async function refreshMe() {
  try { const s = await (await fetch("/api/auth/state", { credentials: "same-origin" })).json(); if (s.stage === "full") ME = s; } catch { /* offline */ }
}
async function openAccount() {
  openSheet(`<div class="empty">Carico…</div>`);
  let pk = [];
  try { pk = ME.impersonator ? [] : await api("auth/passkeys"); } catch (e) { openSheet(`<div class="err">${esc(e.message)}</div>`); return; }
  const u = ME.user;
  openSheet(`<h3>${esc(u.nome || u.email)}</h3><div class="meta">${esc(u.email)} · ${esc(RUOLI[u.ruolo] || u.ruolo)}</div>
    ${ME.impersonator ? `<p class="note">Stai vedendo l'app come ${esc(u.nome)}: le impostazioni dell'account non si possono cambiare.</p>` : `
    <h4 class="sh">Passkey</h4>
    <p class="note" style="margin-top:0">Entri con Face ID, impronta o PIN del telefono. Puoi averne una per ogni dispositivo.</p>
    <div class="list boxed">${pk.map((p) => `<div class="li"><div class="t">${esc(p.nome)}</div><div class="s">aggiunta ${esc(when(p.created_at))} · usata ${esc(when(p.last_used_at))}</div><div class="v"><button class="mini" data-delpk="${p.id}">Togli</button></div></div>`).join("") || '<div class="empty">Nessuna passkey</div>'}</div>
    <button class="btn wide" id="addpk">+ Aggiungi una passkey su questo dispositivo</button>
    <h4 class="sh">Codice a 6 cifre</h4>
    <p class="note" style="margin-top:0">${u.totp ? "Attivo: puoi entrare anche con il codice dell'app Authenticator." : "Alternativa alla passkey, con un'app come Google Authenticator."}</p>
    <div id="totpbox">${u.totp ? '<button class="btn wide" id="totpoff">Disattiva il codice</button>' : '<button class="btn wide" id="totpon">Attiva il codice</button>'}</div>
    <h4 class="sh">Password</h4>
    <form id="pwf" class="form"><input type="text" autocomplete="username" value="${esc(u.email)}" hidden>
      <input type="password" id="pw0" placeholder="Password attuale" autocomplete="current-password" required>
      <input type="password" id="pw1" placeholder="Password nuova (almeno 10 caratteri)" autocomplete="new-password" minlength="10" required>
      <button class="btn wide" type="submit">Cambia la password</button></form>`}
    <p style="text-align:center;margin:20px 0 4px"><button class="btn" id="esci">Esci da questo dispositivo</button></p>`);
  const b = $("#sheetbody");
  $("#esci", b).onclick = doLogout;
  if (ME.impersonator) return;
  $("#addpk", b).onclick = async () => { try { await Passkey.register(); await refreshMe(); flash("Passkey aggiunta"); openAccount(); } catch (e) { flash(e.message); } };
  b.querySelectorAll("[data-delpk]").forEach((x) => (x.onclick = async () => { if (!confirm("Togliere questa passkey?")) return; try { await post("auth/passkeys/delete", { id: +x.dataset.delpk }); await refreshMe(); openAccount(); } catch (e) { flash(e.message); } }));
  if ($("#totpoff", b)) $("#totpoff", b).onclick = async () => { if (!confirm("Disattivare il codice a 6 cifre?")) return; try { await post("auth/totp/disable"); await refreshMe(); openAccount(); } catch (e) { flash(e.message); } };
  if ($("#totpon", b)) $("#totpon", b).onclick = async () => {
    try {
      const t = await post("auth/totp/setup");
      $("#totpbox", b).innerHTML = `<div style="text-align:center"><div class="qr">${t.qr}</div><div class="secret">${esc(t.secret)}</div></div>
        <form id="tf" class="form"><input id="tc" class="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="000000"><button class="btn wide" type="submit">Conferma il codice</button></form>`;
      $("#tf", b).onsubmit = async (e) => { e.preventDefault(); try { await post("auth/totp/enable", { code: $("#tc", b).value }); await refreshMe(); flash("Codice attivato"); openAccount(); } catch (err) { flash(err.message); } };
    } catch (e) { flash(e.message); }
  };
  $("#pwf", b).onsubmit = async (e) => { e.preventDefault(); try { await post("auth/password", { attuale: $("#pw0", b).value, nuova: $("#pw1", b).value }); flash("Password cambiata"); openAccount(); } catch (err) { flash(err.message); } };
}
async function doLogout() { try { await post("auth/logout"); } catch { /* già fuori */ } location.href = "/login"; }

// ---- notifiche push
const pushSupported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
let pushSub = null;
function pushStatusText() {
  if (!pushSupported()) return isIOS() && !isStandalone() ? "su iPhone: prima installa l'app" : "non supportate da questo browser";
  if (Notification.permission === "denied") return "bloccate nelle impostazioni del telefono";
  return pushSub ? "attive su questo dispositivo" : "non attive su questo dispositivo";
}
async function loadPushSub() {
  if (!pushSupported()) return null;
  try { const reg = await navigator.serviceWorker.ready; pushSub = await reg.pushManager.getSubscription(); } catch { pushSub = null; }
  return pushSub;
}
const keyToBytes = (s) => { s = s.replace(/-/g, "+").replace(/_/g, "/"); s += "=".repeat((4 - (s.length % 4)) % 4); return Uint8Array.from(atob(s), (c) => c.charCodeAt(0)); };
async function enablePush() {
  const perm = await Notification.requestPermission();
  if (perm !== "granted") throw new Error("Permesso negato: attivalo dalle impostazioni del telefono.");
  const reg = await navigator.serviceWorker.ready;
  const { key } = await api("push/key");
  let sub = await reg.pushManager.getSubscription();
  if (sub) {
    const cur = sub.options && sub.options.applicationServerKey ? new Uint8Array(sub.options.applicationServerKey) : null;
    const want = keyToBytes(key);
    if (cur && (cur.length !== want.length || cur.some((x, i) => x !== want[i]))) { await sub.unsubscribe(); sub = null; }
  }
  if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyToBytes(key) });
  await post("push/subscribe", sub.toJSON());
  pushSub = sub;
}
// riallineamento: a ogni apertura rimando al server l'iscrizione che il telefono ha davvero
let pushSynced = false;
async function syncPush(force) {
  if ((pushSynced && !force) || !pushSupported() || Notification.permission !== "granted" || ME.impersonator) return false;
  const sub = await loadPushSub();
  if (!sub) return false;
  await post("push/subscribe", sub.toJSON());
  pushSynced = true;
  return true;
}
async function resetPush() {
  await disablePush().catch(() => {});
  await enablePush();
  pushSynced = true;
}
async function disablePush() {
  if (pushSub) { try { await post("push/unsubscribe", { endpoint: pushSub.endpoint }); } catch { /* ok */ } await pushSub.unsubscribe(); }
  pushSub = null;
}
async function openPushSettings() {
  await loadPushSub();
  syncPush(true).catch(() => {});
  let d = { canali: [], muted: [] };
  try { d = await api("notifiche", { limit: 1 }); } catch { /* ok */ }
  const muted = new Set(d.muted || []);
  const iosHint = isIOS() && !isStandalone();
  openSheet(`<h3>Notifiche</h3><div class="meta">${esc(pushStatusText())}</div>
    ${iosHint ? `<p class="note">Su iPhone le notifiche arrivano solo all'app installata: tocca <b>Condividi</b> e poi <b>Aggiungi alla schermata Home</b>, apri l'app dall'icona e torna qui.</p>` : ""}
    ${pushSupported() && !ME.impersonator ? `<div class="row2">${pushSub ? '<button class="btn" id="poff">Disattiva</button><button class="btn" id="preset">Riattiva</button><button class="btn gold" id="ptest">Prova</button>' : '<button class="btn gold wide" id="pon">Attiva le notifiche su questo dispositivo</button>'}</div>
    ${pushSub ? '<p class="note" style="margin-top:0">Se le notifiche non arrivano più tocca <b>Riattiva</b>: rifà l\'iscrizione e manda subito una prova.</p>' : ""}` : ""}
    <h4 class="sh">Cosa ricevere</h4>
    <div class="list boxed">${(d.canali || []).map((c) => `<label class="li toggle"><div class="t">${esc(c.nome)}</div><div class="s">${esc(CANALI_DESC[c.k] || "")}</div><div class="v"><input type="checkbox" data-ch="${c.k}" ${muted.has(c.k) ? "" : "checked"} ${ME.impersonator ? "disabled" : ""}></div></label>`).join("") || '<div class="empty">Nessun avviso disponibile per il tuo utente</div>'}</div>
    ${canManage() ? `<p class="note">Le fatture dei fornitori arrivano solo per i fornitori che segui: apri un fornitore in <b>Fatture › Fornitori</b> e attiva «Avvisami».</p>` : ""}`);
  const b = $("#sheetbody");
  if ($("#pon", b)) $("#pon", b).onclick = async () => { try { await enablePush(); flash("Notifiche attive"); openPushSettings(); } catch (e) { flash(e.message); } };
  if ($("#poff", b)) $("#poff", b).onclick = async () => { await disablePush(); openPushSettings(); };
  if ($("#preset", b)) $("#preset", b).onclick = async () => {
    try { await resetPush(); await post("push/test"); flash("Riattivate: ti ho mandato una prova"); openPushSettings(); } catch (e) { flash(e.message); }
  };
  if ($("#ptest", b)) $("#ptest", b).onclick = async () => { try { await post("push/test"); flash("Prova inviata"); } catch (e) { flash(e.message); } };
  b.querySelectorAll("[data-ch]").forEach((x) => (x.onchange = async () => {
    const m = [...b.querySelectorAll("[data-ch]")].filter((c) => !c.checked).map((c) => c.dataset.ch);
    try { const r = await post("notifiche/silenzia", { muted: m }); ME.user.muted = r.muted; } catch (e) { flash(e.message); }
  }));
}

// ---- centro notifiche
let unread = 0;
function setBell(n) {
  unread = n;
  const b = $("#bellcount");
  if (b) { b.textContent = n > 99 ? "99+" : String(n); b.hidden = !n; }
  try { if (navigator.setAppBadge) n ? navigator.setAppBadge(n) : navigator.clearAppBadge(); } catch { /* non supportato */ }
}
async function refreshBell() { try { const d = await api("notifiche", { limit: 1 }); setBell(d.non_letti); } catch { /* ok */ } }
const CH_ICON = { comande: "✎", riepilogo: "☀", fatture: "!", fornitori: "€", sistema: "⟳", app: "★" };
async function viewNotifiche(v, alive) {
  const d = await api("notifiche", { limit: 100 });
  if (!alive()) return;
  destroyCharts();
  setBell(d.non_letti);
  await loadPushSub();
  const askPush = pushSupported() && Notification.permission !== "granted" && !ME.impersonator && !sessionStorage.getItem("pushLater");
  v.innerHTML = `${askPush ? `<div class="card pushask"><b>Ricevi le notifiche su questo dispositivo</b><div class="row2"><button class="btn gold" id="pushyes">Attiva</button><button class="btn" id="pushno">Non ora</button></div></div>` : ""}
    ${isIOS() && !isStandalone() && !pushSupported() ? `<div class="card pushask"><b>Notifiche su iPhone</b><p class="note" style="margin:4px 0 0">Arrivano solo all'app installata: Condividi › Aggiungi alla schermata Home, poi apri l'app dall'icona.</p></div>` : ""}
    <div class="sec"><h2>Avvisi</h2>${d.non_letti ? '<button class="mini" id="allread">Segna tutti come letti</button>' : ""}</div>
    <div class="card pad0"><div class="list">${d.eventi.map((e) => `<div class="li click notif ${e.letto ? "" : "unread"}" data-ev="${e.id}" data-url="${esc(e.url || "")}">
      <div class="t"><span class="nico ch-${e.channel}">${CH_ICON[e.channel] || "•"}</span>${esc(e.title)}</div>
      <div class="s wrap">${esc(e.body)}</div><div class="s">${esc(when(e.created_at))}</div></div>`).join("") || '<div class="empty">Nessun avviso per ora. Qui arrivano riepiloghi, fatture scartate, fatture dei fornitori seguiti e problemi di aggiornamento.</div>'}</div></div>
    <p style="text-align:center"><button class="btn" id="pset">Impostazioni notifiche</button></p>`;
  $("#pset").onclick = openPushSettings;
  if ($("#pushyes")) $("#pushyes").onclick = async () => { try { await enablePush(); flash("Notifiche attive"); show(); } catch (e) { flash(e.message); } };
  if ($("#pushno")) $("#pushno").onclick = () => { sessionStorage.setItem("pushLater", "1"); show(); };
  if ($("#allread")) $("#allread").onclick = async () => { await post("notifiche/letto", { tutte: true }); show(); };
  v.querySelectorAll("[data-ev]").forEach((el) => (el.onclick = async () => {
    post("notifiche/letto", { ids: [+el.dataset.ev] }).then(refreshBell).catch(() => {});
    const h = (el.dataset.url || "").split("#")[1];
    if (h && VIEWS[h] && allowedTab(h)) go(h); else { el.classList.remove("unread"); }
  }));
}

// ---- fornitori seguiti
let seguiti = null;
async function followToggleHtml(key) {
  if (!canManage()) return "";
  if (!seguiti) { try { seguiti = new Set((await api("fornitori/seguiti")).seguiti); } catch { seguiti = new Set(); } }
  return `<label class="follow"><input type="checkbox" id="follow" ${seguiti.has(key) ? "checked" : ""}><span><b>Avvisami delle nuove fatture</b><br><small>notifica a ogni fattura ricevuta da questo fornitore</small></span></label>`;
}
function bindFollow(key) {
  const c = $("#follow");
  if (!c) return;
  c.onchange = async () => {
    try { const r = await post("fornitori/segui", { key, on: c.checked }); seguiti = new Set(r.seguiti); flash(c.checked ? "Ti avviso alle prossime fatture" : "Avvisi tolti"); } catch (e) { c.checked = !c.checked; flash(e.message); }
  };
}

// ---- utenti e permessi (solo proprietario)
let usersData = null;
async function openUsers() {
  openSheet(`<div class="empty">Carico…</div>`);
  try { usersData = await api("users"); } catch (e) { openSheet(`<div class="err">${esc(e.message)}</div>`); return; }
  const secName = Object.fromEntries(usersData.sezioni.map((s) => [s.k, s.nome]));
  openSheet(`<h3>Utenti e permessi</h3><div class="meta">Ognuno entra con la sua email; al primo accesso cambia la password provvisoria.</div>
    <div class="list boxed">${usersData.utenti.map((u) => `<div class="li click" data-user="${u.id}">
      <div class="t">${esc(u.nome || u.email)}${u.attivo ? "" : " · <span class='off'>disattivato</span>"}</div>
      <div class="s">${esc(RUOLI[u.ruolo] || u.ruolo)}${u.ruolo === "viewer" ? ": " + esc(u.sezioni.map((s) => secName[s]).join(", ") || "nessuna sezione") : ""}</div>
      <div class="s">ultimo accesso ${esc(when(u.ultimo_accesso))}${u.passkeys ? " · passkey" : ""}${u.must_change ? " · deve ancora entrare" : ""}</div>
      <div class="v chev">${u.ruolo === "owner" ? "" : "›"}</div></div>`).join("")}</div>
    <button class="btn gold wide" id="adduser">+ Aggiungi una persona</button>
    <p class="note"><b>Amministratore</b>: vede tutto e riceve gli avvisi tecnici. <b>Lettura</b>: vede tutte le sezioni. <b>Solo sezioni scelte</b>: vede solo le sezioni che spunti. Il riepilogo della giornata arriva solo a te.</p>`);
  $("#adduser").onclick = () => editUser(null);
  $("#sheetbody").querySelectorAll("[data-user]").forEach((el) => (el.onclick = () => { const u = usersData.utenti.find((x) => x.id === +el.dataset.user); if (u.ruolo !== "owner") editUser(u); }));
}
function editUser(u) {
  const ruolo = u ? u.ruolo : "viewer";
  const scelte = new Set(u ? u.sezioni_scelte : ["oggi", "vendite"]);
  openSheet(`<h3>${u ? esc(u.nome || u.email) : "Nuova persona"}</h3>
    <form id="uf" class="form">
      <label>Nome<input id="un" value="${esc(u ? u.nome : "")}" required></label>
      <label>Email<input id="ue" type="email" value="${esc(u ? u.email : "")}" autocapitalize="off" required></label>
      <label>Ruolo<select id="ur">${usersData.ruoli.map((r) => `<option value="${r}" ${r === ruolo ? "selected" : ""}>${RUOLI[r]}</option>`).join("")}</select></label>
      <div id="usec" ${ruolo === "viewer" ? "" : "hidden"}><div class="lbl">Sezioni che può vedere</div>
        <div class="checks">${usersData.sezioni.map((s) => `<label><input type="checkbox" value="${s.k}" ${scelte.has(s.k) ? "checked" : ""}> ${esc(s.nome)}</label>`).join("")}</div></div>
      ${u ? `<label class="inline"><input type="checkbox" id="ua" ${u.attivo ? "checked" : ""}> Accesso attivo</label>` : ""}
      <button class="btn gold wide" type="submit">${u ? "Salva" : "Crea e genera la password"}</button>
    </form>
    ${u ? `<div class="row2"><button class="btn" id="imp">Accedi come ${esc(u.nome || "")}</button><button class="btn" id="reset">Nuova password</button></div>` : ""}
    <div id="pwout"></div>
    <p style="text-align:center"><button class="mini" id="backu">‹ Tutti gli utenti</button></p>`);
  const b = $("#sheetbody");
  $("#ur", b).onchange = () => ($("#usec", b).hidden = $("#ur", b).value !== "viewer");
  $("#backu", b).onclick = openUsers;
  const showPw = (p, email) => { $("#pwout", b).innerHTML = `<div class="pwbox">Password provvisoria per <b>${esc(email)}</b>:<div class="pw">${esc(p)}</div><small>Comunicala a voce o di persona: al primo accesso dovrà sceglierne una sua. Non la mostro più.</small></div>`; };
  $("#uf", b).onsubmit = async (e) => {
    e.preventDefault();
    const data = { id: u ? u.id : null, nome: $("#un", b).value, email: $("#ue", b).value, ruolo: $("#ur", b).value, sezioni: [...b.querySelectorAll(".checks input:checked")].map((c) => c.value), attivo: u ? $("#ua", b).checked : true };
    try { const r = await post("users/save", data); if (r.password) { usersData = await api("users"); showPw(r.password, data.email); $("#uf", b).hidden = true; } else { flash("Salvato"); openUsers(); } } catch (err) { flash(err.message); }
  };
  if (u) {
    $("#reset", b).onclick = async () => { if (!confirm(`Generare una nuova password per ${u.nome || u.email}? Le sue passkey verranno tolte.`)) return; try { const r = await post("users/reset", { id: u.id }); showPw(r.password, u.email); } catch (err) { flash(err.message); } };
    $("#imp", b).onclick = async () => { try { await post("users/impersonate", { id: u.id }); location.href = "/#oggi"; location.reload(); } catch (err) { flash(err.message); } };
  }
}
async function openLog() {
  openSheet(`<div class="empty">Carico…</div>`);
  const L = { login: "accesso", login_passkey: "accesso con passkey", login_codice: "accesso con codice", password_ok: "password giusta", login_ko: "password sbagliata", logout: "uscita", passkey_aggiunta: "passkey aggiunta", passkey_tolta: "passkey tolta", passkey_ko: "passkey rifiutata", passkey_sconosciuta: "passkey sconosciuta", codice_ko: "codice sbagliato", codice_attivato: "codice attivato", codice_disattivato: "codice disattivato", password_cambiata: "password cambiata", utente_creato: "utente creato", utente_modificato: "utente modificato", utente_reset: "nuova password a", accedi_come: "accedi come", accedi_come_fine: "fine accedi come", owner_creato: "proprietario creato", owner_reset: "accesso proprietario reimpostato", fornitore_seguito: "segue fornitore", fornitore_non_seguito: "non segue più" };
  try {
    const rows = await api("access-log");
    openSheet(`<h3>Registro accessi</h3><div class="meta">ultimi 200 movimenti</div><div class="list boxed">${rows.map((r) => `<div class="li"><div class="t ${/ko|sconosciuta/.test(r.action) ? "bad" : ""}">${esc(L[r.action] || r.action)}${r.detail ? ` · ${esc(r.detail)}` : ""}</div><div class="s">${esc(r.chi || "—")} · ${esc(when(r.created_at))} · ${esc(uaShort(r.ua))}</div></div>`).join("") || '<div class="empty">Vuoto</div>'}</div>`);
  } catch (e) { openSheet(`<div class="err">${esc(e.message)}</div>`); }
}
const uaShort = (ua) => { ua = ua || ""; for (const [k, n] of [["iPhone", "iPhone"], ["iPad", "iPad"], ["Android", "Android"], ["Macintosh", "Mac"], ["Windows", "Windows"]]) if (ua.includes(k)) return n; return ua ? "browser" : ""; };

// ---- «Accedi come»: fascia in alto
function impersonationBanner() {
  const el = $("#impbar");
  if (!ME.impersonator) { el.hidden = true; return; }
  el.hidden = false;
  el.innerHTML = `<span>Stai vedendo l'app come <b>${esc(ME.user.nome || ME.user.email)}</b></span><button id="impstop">Torna a ${esc(ME.impersonator)}</button>`;
  $("#impstop").onclick = async () => { const r = await post("users/impersonate/stop"); location.href = r.login ? "/login" : "/#altro"; if (!r.login) location.reload(); };
}

// ---- installazione
let installEvt = null;
window.addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); installEvt = e; });
window.addEventListener("appinstalled", () => { installEvt = null; flash("App installata"); });
const isStandalone = () => window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const isIOS = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
function openInstall() {
  if (installEvt) {
    openSheet(`<h3>Installa l'app</h3><p class="note">Aggiunge l'icona dell'Antico Carro sulla schermata Home: si apre a tutto schermo e può ricevere le notifiche.</p><button class="btn gold wide" id="inst">Installa</button>`);
    $("#inst").onclick = async () => { installEvt.prompt(); const r = await installEvt.userChoice; installEvt = null; closeSheet(); if (r.outcome === "accepted") flash("Installata"); };
    return;
  }
  openSheet(`<h3>Installa l'app</h3>${isIOS() ? `<ol class="steps-ios">
      <li>Apri questa pagina con <b>Safari</b>.</li>
      <li>Tocca <b>Condividi</b> <span class="ios-ico">⬆︎</span> in basso.</li>
      <li>Scorri e scegli <b>Aggiungi alla schermata Home</b>, poi <b>Aggiungi</b>.</li>
      <li>Apri l'app dalla nuova icona e attiva le notifiche da <b>Altro › Notifiche</b>.</li></ol>`
    : `<p class="note">Dal menu del browser (⋮) scegli <b>Installa app</b> o <b>Aggiungi a schermata Home</b>.</p>`}`);
}

// ------------------------------------------------------------ versione e aggiornamento forzato
const versionLine = () => `<div class="version">Versione <b>${esc(window.APP_VERSION_LABEL || "?")}</b> · build ${esc(window.APP_BUILD || "?")}</div>`;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); }
let updating = false;
const typing = () => { const a = document.activeElement; return a && (a.tagName === "INPUT" || a.tagName === "TEXTAREA" || a.tagName === "SELECT" || a.isContentEditable); };
async function checkVersion() {
  if (updating) return;
  try {
    const r = await fetch("/api/version", { cache: "no-store" });
    if (!r.ok) return;
    const v = await r.json();
    if (!(v.id && window.APP_VERSION && v.id !== window.APP_VERSION)) return;
    if (typing() || $("#sheet").classList.contains("on") && $("#sheetbody form")) { setTimeout(checkVersion, 20000); return; }   // non interrompo chi sta scrivendo
    updating = true;
    toast(`Nuova versione ${v.version}: aggiorno…`);
    try {
      if ("caches" in window) await Promise.all((await caches.keys()).map((k) => caches.delete(k)));
      const regs = navigator.serviceWorker ? await navigator.serviceWorker.getRegistrations() : [];
      await Promise.all(regs.map((g) => g.update().catch(() => {})));
    } catch { /* niente da pulire */ }
    setTimeout(() => { history.replaceState(null, "", "/#oggi"); location.reload(); }, 900);
  } catch { /* offline: riprovo più tardi */ }
}

// ------------------------------------------------------------ navigazione
const VIEWS = { reparti: ["Reparti per anno", viewReparti], oggi: ["Oggi", viewOggi], andamento: ["Andamento", viewAndamento], grafici: ["Grafici", viewGrafici], vendite: ["Vendite", viewVendite], menu: ["Analisi del menù", viewMenu], fatture: ["Fatture", viewFatture], altro: ["Altro", viewAltro], notifiche: ["Avvisi", viewNotifiche] };
const allowedTab = (t) => (t === "altro" || t === "notifiche" ? true : hasSec(t === "menu" ? "vendite" : t === "reparti" ? "andamento" : t));
const firstTab = () => ["oggi", "andamento", "grafici", "vendite", "fatture"].find(allowedTab) || "altro";
let seq = 0;
async function show() {
  if (!allowedTab(state.tab)) state.tab = firstTab();
  const my = ++seq;
  const [title, fn] = VIEWS[state.tab];
  $("#title").textContent = title;
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("on", t.dataset.tab === (state.tab === "menu" ? "vendite" : state.tab === "reparti" ? "andamento" : state.tab)));
  $("#bell").classList.toggle("on", state.tab === "notifiche");
  renderPeriodBar();
  const v = $("#view");
  v.classList.add("loading");
  if (!v.innerHTML.trim()) v.innerHTML = `<div class="empty">Carico i dati…</div>`;
  try {
    await fn(v, () => my === seq);
  } catch (e) {
    if (my !== seq) return;
    if (e.message !== "login") v.innerHTML = `<div class="err">Non riesco a caricare i dati (${esc(e.message)}). Riprova tra poco.</div>`;
  } finally {
    if (my === seq) v.classList.remove("loading");
  }
}
function go(tab) {
  state.tab = tab;
  if (location.hash !== "#" + tab) history.replaceState(null, "", "#" + tab);
  window.scrollTo(0, 0);
  closeSheet();
  show();
}
document.querySelectorAll(".tab").forEach((t) => (t.onclick = () => go(t.dataset.tab)));
$("#bell").onclick = () => go("notifiche");
document.addEventListener("click", (e) => { if (e.target.closest("#goReparti")) go("reparti"); });
window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (VIEWS[h] && h !== state.tab) go(h); });

async function loadSync() {
  try {
    const m = await api("meta");
    if (m.primo_anno && m.primo_anno !== state.primoAnno) { state.primoAnno = m.primo_anno; store.set("primoAnno", m.primo_anno); if (state.tab === "fatture") renderPeriodBar(); }
    if (m.ultimo_sync) {
      const d = new Date(m.ultimo_sync);
      const mins = Math.round((Date.now() - d) / 60000);
      $("#sync").innerHTML = `aggiornato<br>${mins < 60 ? `${Math.max(mins, 0)} min fa` : d.toLocaleString("it-IT", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}`;
    }
  } catch { /* non bloccante */ }
  refreshBell();
}

async function boot() {
  try {
    const s = await (await fetch("/api/auth/state", { credentials: "same-origin" })).json();
    if (s.stage !== "full") { location.href = "/login"; return; }
    ME = s;
  } catch { /* offline: provo comunque */ }
  document.querySelectorAll(".tab").forEach((t) => (t.hidden = !allowedTab(t.dataset.tab)));
  impersonationBanner();
  const start = location.hash.slice(1) === "costi" ? "fatture" : location.hash.slice(1);
  state.tab = VIEWS[start] ? start : firstTab();
  show();
  loadSync();
  setInterval(loadSync, 120000);
  checkVersion();
  setInterval(checkVersion, 180000);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") { loadSync(); checkVersion(); } });
  window.addEventListener("pageshow", (e) => { if (e.persisted) checkVersion(); });
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js?v=" + encodeURIComponent(window.APP_VERSION || ""), { scope: "/", updateViaCache: "none" }).then(() => syncPush()).catch(() => {});
    navigator.serviceWorker.addEventListener("message", (e) => {
      if (e.data && e.data.type === "push") { refreshBell(); if (state.tab === "notifiche") show(); }
      if (e.data && e.data.type === "open") { const h = new URL(e.data.url).hash.slice(1); if (VIEWS[h]) go(h); }
    });
  }
}
boot();
})();
