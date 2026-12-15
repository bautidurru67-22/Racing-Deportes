"use strict";
const C = window.RD_CONFIG || {};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SPORT = { futbol: "Fútbol", basquet: "Básquet", futsal: "Futsal", voley: "Vóley", hockey: "Hockey", handball: "Handball", tenis: "Tenis", boxeo: "Boxeo" };
const TABS = [["hoy", "Hoy"], ["agenda", "Agenda"], ["resultados", "Resultados"], ["tablas", "Tablas"], ["planteles", "Planteles"], ["stats", "Estadísticas"]];
const state = { tab: "hoy", sport: "", gender: "", category: "", comp: "", year: String(new Date().getFullYear()), comps: [], years: [], scopeAll: false };
const tzNow = () => new Date(Date.now() - 3 * 3600e3);                // America/Argentina/Buenos_Aires (UTC-3, sin DST)
const todayStr = () => tzNow().toISOString().slice(0, 10);

async function api(table, qs = "") {
  if (!C.SUPABASE_ANON_KEY) throw new Error("config");
  const r = await fetch(`${C.SUPABASE_URL}/rest/v1/${table}?${qs}`, { cache:"no-store", headers: { apikey: C.SUPABASE_ANON_KEY } });
  if (!r.ok) throw new Error(`${table}: HTTP ${r.status}`);
  return r.json();
}
const inList = a => `in.(${a.map(x => `"${String(x).replace(/"/g, "")}"`).join(",")})`;

function filteredComps() {
  return state.comps.filter(c => (!state.sport || c.sport === state.sport) && (!state.gender || c.gender === state.gender) &&
    (!state.category || c.category === state.category) && (!state.year || String(c.season_year) === state.year));
}
function filterBox(showComp = true) {
  const base = state.comps.filter(c => !state.sport || c.sport === state.sport);
  const opt = (arr, cur, all) => `<option value="">${all}</option>` + arr.map(v => `<option value="${esc(v)}"${String(v) === cur ? " selected" : ""}>${esc(v)}</option>`).join("");
  const cats = [...new Set(base.map(c => c.category).filter(Boolean))].sort();
  const comps = filteredComps().sort((a, b) => a.name.localeCompare(b.name));
  return `<div class="filterbox"><div class="filtergrid">
   <label>Género<select id="f-gender">${opt(["F", "M"], state.gender, "Todos")}</select></label>
   <label>Categoría<select id="f-category">${opt(cats, state.category, "Todas")}</select></label>
   ${showComp ? `<label>Competencia<select id="f-comp"><option value="">Todas</option>${comps.map(c => `<option value="${esc(c.competition_id)}"${c.competition_id === state.comp ? " selected" : ""}>${esc(c.name)} (${esc(c.season_label)})</option>`).join("")}</select></label>` : ""}
   <label>Temporada<select id="f-year">${opt(state.years, state.year, "Todas")}</select></label></div></div>`;
}
function bindFilters() {
  for (const [id, k] of [["f-gender", "gender"], ["f-category", "category"], ["f-comp", "comp"], ["f-year", "year"]]) {
    const el = document.getElementById(id); if (el) el.onchange = () => { state[k] = el.value; if (k !== "comp") state.comp = ""; render(); };
  }
}
function matchRow(e, comps) {
  const c = comps[e.competition_id] || {};
  const score = e.home_score != null ? `${e.home_score} - ${e.away_score}` : "vs";
  const when = e.event_date ? `${e.event_date.slice(8, 10)}/${e.event_date.slice(5, 7)}${e.event_time ? "<br>" + esc(e.event_time) : ""}` : "A confirmar";
  const flag = ["postponed", "suspended", "rescheduled", "result_pending"].includes(e.status) ? `<span class="badge warn">${esc({ postponed: "Postergado", suspended: "Suspendido", rescheduled: "Reprogramado", result_pending: "Resultado pendiente" }[e.status])}</span>` : "";
  const sets = e.detail && e.detail.sets ? ` · sets ${e.detail.sets.map(s => `${s.homeScore}-${s.awayScore}`).join(" ")}` : "";
  return `<div class="match"><div class="when">${when}</div><div class="t ${e.racing_side === "home" ? "r" : ""}">${esc(e.home_label)}</div><div class="sc">${score}</div><div class="t ${e.racing_side === "away" ? "r" : ""}">${esc(e.away_label)}</div>
   <div class="meta">${esc(SPORT[e.sport] || e.sport)} · ${esc(c.name || "")} ${e.round ? "· " + esc(e.round) : ""} ${e.venue ? "· " + esc(e.venue) : ""}${sets} ${flag}<span class="badge" title="${esc(e.source_url || "")}">fuente: ${esc(e.source_provider || "?")}</span></div></div>`;
}
async function loadEvents(extra, order, limit = 300) {
  const f = [];
  if (!state.scopeAll) f.push("racing_side=not.is.null");
  if (state.sport) f.push(`sport=eq.${state.sport}`);
  if (state.gender) f.push(`gender=eq.${state.gender}`);
  if (state.category) f.push(`category=eq.${encodeURIComponent(state.category)}`);
  if (state.year) f.push(`season_year=eq.${state.year}`);
  const ids = state.comp ? [state.comp] : filteredComps().map(c => c.competition_id);
  if (state.comp) f.push(`competition_id=eq.${encodeURIComponent(state.comp)}`);
  return api("rd_events", `${f.join("&")}&${extra}&order=${order}&limit=${limit}&select=*`);
}
const compMap = () => Object.fromEntries(state.comps.map(c => [c.competition_id, c]));
const list = (rows, cm) => rows.length ? rows.map(e => matchRow(e, cm)).join("") : `<div class="empty">Sin datos para este filtro. Lo que no está cargado figura como pendiente; no se completa con suposiciones.</div>`;

const VIEWS = {
  async hoy() {
    const t = todayStr(); const cm = compMap();
    const [hoy, prox, ult, pendientes] = await Promise.all([
      loadEvents(`event_date=eq.${t}`, "event_time.asc", 100),
      loadEvents(`event_date=gt.${t}&status=in.(scheduled,postponed,rescheduled)`, "event_date.asc,event_time.asc", 15),
      loadEvents(`event_date=lt.${t}&status=eq.finished`, "event_date.desc", 10),
      loadEvents("event_date=is.null&status=eq.scheduled&round=eq.Final", "competition_id.asc", 100)]);
    return `${filterBox(false)}<h2>Hoy</h2>${list(hoy, cm)}<h2>Próximos partidos</h2>${list(prox, cm)}${pendientes.length ? `<h2>Finales con fecha a confirmar</h2>${list(pendientes, cm)}` : ""}<h2>Últimos resultados</h2>${list(ult, cm)}`;
  },
  async agenda() { const cm = compMap(); return `${filterBox()}<h2>Agenda</h2>${list(await loadEvents(`or=(event_date.gte.${todayStr()},and(event_date.is.null,round.eq.Final,status.eq.scheduled))&status=neq.finished`, "event_date.asc,event_time.asc"), cm)}`; },
  async resultados() { const cm = compMap(); return `${filterBox()}<h2>Resultados</h2>${list(await loadEvents("status=eq.finished", "event_date.desc"), cm)}`; },
  async tablas() {
    const ids = state.comp ? [state.comp] : filteredComps().map(c => c.competition_id).slice(0, 40);
    if (!ids.length) return `${filterBox()}<div class="empty">Elegí una competencia.</div>`;
    const rows = await api("rd_standings", `competition_id=${inList(ids)}&order=competition_id.asc,group_label.asc,position.asc&limit=2000&select=*`);
    const cm = compMap(), groups = {};
    rows.forEach(r => (groups[r.competition_id + "|" + (r.group_label || "")] ||= []).push(r));
    const html = Object.entries(groups).map(([k, rs]) => {
      const cols = [...new Set(rs.flatMap(r => Object.keys(r.stats || {})))];
      return `<h3>${esc((cm[rs[0].competition_id] || {}).name)} ${rs[0].group_label ? "· " + esc(rs[0].group_label) : ""}</h3><div class="scroll"><table class="tbl"><tr><th>#</th><th>Equipo</th>${cols.map(c => `<th>${esc(c)}</th>`).join("")}</tr>
      ${rs.map(r => `<tr><td>${r.position ?? ""}</td><td>${esc(r.club_label)}</td>${cols.map(c => `<td>${esc((r.stats || {})[c] ?? "")}</td>`).join("")}</tr>`).join("")}</table></div>`;
    }).join("");
    return `${filterBox()}<h2>Tablas</h2>${html || '<div class="empty">Sin tablas cargadas para este filtro (pendiente).</div>'}`;
  },
  async planteles() {
    const rows = await api("rd_roster_entries", "order=branch.asc&limit=1000&select=*,rd_athletes(full_name)");
    const by = {}; rows.forEach(r => (by[r.branch || "s/d"] ||= []).push(r));
    return `<h2>Planteles</h2>` + Object.entries(by).map(([b, rs]) => `<h3>${esc(b)}</h3><div class="filterbox">${rs.map(r => `<div>${esc(r.shirt || "")} ${esc(r.rd_athletes?.full_name || "")}</div>`).join("")}<div style="font-size:11px;color:#64748b;margin-top:6px">${esc(rs[0].source_note || "")}</div></div>`).join("");
  },
  async stats() {
    const rows = await api("rd_athlete_stats", "order=branch.asc&limit=1000&select=*");
    const by = {}; rows.forEach(r => (by[r.branch || "s/d"] ||= []).push(r));
    return `<h2>Estadísticas individuales</h2><p style="font-size:12px;color:#64748b">Algunas filas todavía no están vinculadas a una ficha única de deportista (aparecen como “sin vincular”).</p>` +
      Object.entries(by).map(([b, rs]) => { const cols = [...new Set(rs.flatMap(r => Object.keys(r.stats || {})))];
        return `<h3>${esc(b)}</h3><div class="scroll"><table class="tbl"><tr><th>#</th><th>Deportista</th>${cols.map(c => `<th>${esc(c)}</th>`).join("")}</tr>${rs.map((r, i) => `<tr><td>${i + 1}</td><td>${esc(r.athlete_label)}${r.link_status !== "vinculado" ? ' <span class="badge">sin vincular</span>' : ""}</td>${cols.map(c => `<td>${esc((r.stats || {})[c] ?? "")}</td>`).join("")}</tr>`).join("")}</table></div>`; }).join("");
  },
};

function renderTabs() {
  $("#tabs").innerHTML = `<div class="tabs">${TABS.map(([k, l]) => `<button class="${state.tab === k ? "active" : ""}" data-t="${k}">${l}</button>`).join("")}</div>`;
  document.querySelectorAll("#tabs button").forEach(b => b.onclick = () => { state.tab = b.dataset.t; location.hash = state.tab; render(); });
}
function sportBar() {
  const sports = [...new Set(state.comps.map(c => c.sport))].sort();
  return `<div class="sportbar"><button class="${state.sport ? "" : "active"}" data-s="">Todos</button>${sports.map(s => `<button class="${state.sport === s ? "active" : ""}" data-s="${s}">${esc(SPORT[s] || s)}</button>`).join("")}</div>`;
}
async function render() {
  renderTabs();
  const main = $("#main"); main.innerHTML = '<div class="empty">Cargando…</div>';
  try {
    const body = await VIEWS[state.tab]();
    main.innerHTML = sportBar() + body;
    main.querySelectorAll(".sportbar button").forEach(b => b.onclick = () => { state.sport = b.dataset.s; state.category = ""; state.comp = ""; render(); });
    bindFilters();
  } catch (e) {
    main.innerHTML = e.message === "config"
      ? `<div class="empty"><b>Falta configurar la conexión.</b><br>Completá <code>SUPABASE_ANON_KEY</code> en <code>config.js</code> (clave pública anon; nunca la service_role).</div>`
      : `<div class="empty">No se pudo cargar (${esc(e.message)}). Si estás sin conexión, se muestran los últimos datos guardados cuando existen.</div>`;
  }
}
async function freshness() {
  const bar = $("#status .wrap");
  try {
    const [u] = await api("rd_last_update", "select=*");
    const t = u && (u.last_ok_run || u.last_run);
    if (!t) { bar.textContent = "Sin actualizaciones automáticas registradas todavía."; return; }
    const h = (Date.now() - new Date(t)) / 3600e3;
    bar.textContent = `Última actualización automática: ${new Date(t).toLocaleString("es-AR", { timeZone: "America/Argentina/Buenos_Aires" })} (hace ${h < 1 ? "menos de 1 h" : Math.round(h) + " h"})${h > 36 ? " — ATENCIÓN: datos desactualizados" : ""}`;
    $("#status").classList.toggle("stale", h > 36);
  } catch { bar.textContent = "Estado de actualización no disponible."; }
}
(async function init() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => { });
  const h = location.hash.slice(1); if (VIEWS[h]) state.tab = h;
  try {
    state.comps = await api("rd_competitions", "select=competition_id,sport,gender,category,name,season_label,season_year&order=sport.asc&limit=2000");
    state.years = [...new Set(state.comps.map(c => String(c.season_year)).filter(x => x !== "null"))].sort().reverse();
    if (!state.years.includes(state.year)) state.year = state.years[0] || "";
  } catch (e) { /* render mostrará el aviso */ }
  freshness(); render();
})();
async function refreshData(){
  if(document.hidden || !C.SUPABASE_ANON_KEY) return;
  try{
    const latest=await api("rd_competitions","select=competition_id,sport,gender,category,name,season_label,season_year&order=sport.asc&limit=1000");
    if(!latest.length)return;
    state.comps=latest;
    state.years=[...new Set(latest.map(c=>String(c.season_year)))].sort().reverse();
    await render(); await freshness();
  }catch { $("#status").textContent="No se pudo actualizar. Se conserva la última vista."; }
}
document.addEventListener("visibilitychange",refreshData);
setInterval(refreshData,1800000);
