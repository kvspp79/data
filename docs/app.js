"use strict";
/* Zippto Night Owl dashboard — self-contained, no libraries.
   Loads data.json (same folder). Every section degrades to a clear
   empty state if its key is missing, so the shell is safe to publish
   before the real data lands. */

const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
const C = { plum: "#2E151B", rose: "#DA7B93", roseDark: "#9E4259", teal: "#376E6F", deep: "#1C3334" };
let DATA = {};

/* ---------------- formatting (Indian numbering) ---------------- */
const num = v => (v === null || v === undefined || v === "" || isNaN(Number(v)) ? null : Number(v));
const intIN = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const fmtInt = v => (num(v) === null ? "—" : intIN.format(Math.round(num(v))));
function fmtINR(v, opts) {
  const n = num(v); if (n === null) return "—";
  const o = opts || {};
  if (o.compact && Math.abs(n) >= 100000) {
    const c = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 2 }).format(Math.abs(n));
    return (n < 0 ? "−₹" : "₹") + c;
  }
  const dec = o.decimals !== undefined ? o.decimals : (Math.abs(n) < 1000 ? 2 : 0);
  return (n < 0 ? "−₹" : "₹") + new Intl.NumberFormat("en-IN",
    { minimumFractionDigits: dec, maximumFractionDigits: dec }).format(Math.abs(n));
}
const fmtPct = (v, dec) => (num(v) === null ? "—" : num(v).toFixed(dec === undefined ? 1 : dec) + "%");
const fmtSignedPct = v => (num(v) === null ? "—" : (num(v) > 0 ? "+" : num(v) < 0 ? "−" : "") + Math.abs(num(v)).toFixed(1) + "%");
const fmtNum = (v, dec) => (num(v) === null ? "—" : num(v).toFixed(dec === undefined ? 2 : dec));
function fmtDate(v) {
  if (!v) return "—";
  const d = new Date(v);
  if (isNaN(d)) return String(v);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}
function fmtDateShort(v) {
  if (!v) return "—";
  const d = new Date(v);
  if (isNaN(d)) return String(v);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "UTC" }).replace("Sept", "Sep");
}
const esc = s => String(s === null || s === undefined ? "" : s)
  .replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
const emptyState = msg => `<div class="empty">${esc(msg)}</div>`;
const signClass = v => (num(v) === null ? "" : num(v) < 0 ? "neg" : num(v) > 0 ? "pos" : "");
const arr = v => (Array.isArray(v) ? v : []);

/* ---------------- tabs ---------------- */
function initTabs() {
  const tabs = $$('[role="tab"]');
  function select(tab, focus, scroll) {
    tabs.forEach(t => {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
    if (scroll) {
      const panel = document.getElementById(tab.getAttribute("aria-controls"));
      // Wait two frames so the unhidden panel has its final layout, then jump
      // instantly (smooth scrolling was landing mid-panel on long panels).
      requestAnimationFrame(() => requestAnimationFrame(() => {
        const nav = document.querySelector(".tabs");
        const offset = nav ? nav.getBoundingClientRect().height + 10 : 84;
        const y = panel.getBoundingClientRect().top + window.scrollY - offset;
        window.scrollTo({ top: Math.max(0, y), behavior: "auto" });
      }));
    }
    try { history.replaceState(null, "", "#" + tab.id.replace("tab-", "")); } catch (e) { /* file:// */ }
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab, false, true));
    tab.addEventListener("keydown", e => {
      let j = null;
      if (e.key === "ArrowRight") j = (i + 1) % tabs.length;
      if (e.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
      if (e.key === "Home") j = 0;
      if (e.key === "End") j = tabs.length - 1;
      if (j !== null) { e.preventDefault(); select(tabs[j], true); }
    });
  });
  const fromHash = tabs.find(t => t.id === "tab-" + location.hash.replace("#", ""));
  if (fromHash) select(fromHash, false);
}

/* ---------------- hero & definitions ---------------- */
const DEFAULT_DEFS = {
  "Night": "Orders placed 00:00–04:00 IST. Everything else is day.",
  "Since launch": "Orders placed on or after 28 September 2026, 00:00 IST, when night delivery launched.",
  "Net GMV": "Gross merchandise value minus refunded GMV (refunds are separate negative rows linked by order_id).",
  "AOV": "Average order value — GMV divided by delivered orders.",
  "On-time %": "Delivered within promised minutes (delivered \u2264 promised). Note the promise itself differs: 15 min at night vs 10 min in the day, so night/day on-time is not a like-for-like service comparison.",
  "Contribution margin / order": "Net revenue (goods margin on GMV after discount, plus delivery fee) minus rider cost, packaging and night store cost, divided by orders. Night store cost is charged for every night-enabled store-night since launch, including any store-nights with no orders (in this data all 896 enabled store-nights had at least 10 orders).",
  "Refund rate": "Refunded GMV as a percentage of GMV.",
  "Night repeat rate": "Of customers with at least one night order since launch, the share who placed two or more.",
  "Experiment lift": "Night orders per assigned user in the free-delivery group versus control, since launch. Denominator is assigned users, not only buyers, so it captures conversion and frequency together."
};
function renderHero() {
  const meta = DATA.meta || {};
  if (meta.title) document.title = meta.title + " — Decision Dashboard";
  const decision = meta.decision || meta.decision_headline || meta.headline;
  if (decision) {
    const el = $("#hero-decision");
    el.innerHTML = "<strong>Decision:</strong> " + esc(decision);
    el.hidden = false;
  }
  if (meta.launch_date) $("#fact-launch").textContent = fmtDate(meta.launch_date);
  const cities = arr(DATA.city).map(c => c.city).filter(Boolean);
  if (cities.length) $("#fact-cities").textContent = cities.length + " — " + cities.join(", ");
  const bits = [];
  if (meta.period) bits.push(String(meta.period));
  if (meta.generated_at) bits.push("Data generated " + fmtDate(meta.generated_at));
  if (meta.source) bits.push(String(meta.source));
  $("#hero-meta").textContent = bits.length ? bits.join(" · ")
    : "Cleaned, delivered orders only · timestamps in IST · see Methods at the foot of the page.";
}
function renderDefinitions() {
  const defs = Object.assign({}, DEFAULT_DEFS);
  const md = (DATA.meta || {}).definitions;
  if (md && !Array.isArray(md)) Object.assign(defs, md);
  if (Array.isArray(md)) md.forEach(d => { if (d && (d.term || d.label)) defs[d.term || d.label] = d.definition || d.value || ""; });
  $("#definitions").innerHTML = '<dl class="def-grid">' + Object.entries(defs)
    .map(([k, v]) => `<div class="def"><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("") + "</dl>";
}

/* ---------------- KPI cards ---------------- */
function kpiCard(label, value, sub, rose) {
  return `<article class="kpi${rose ? " rose" : ""}"><div class="label">${esc(label)}</div>` +
    `<div class="value">${esc(value)}</div><div class="sub">${sub || ""}</div></article>`;
}
function vsDay(night, day, fmt, lowerBetter) {
  const n = num(night), d = num(day);
  if (n === null || d === null) return "Day: " + fmt(day);
  const better = lowerBetter ? n < d : n > d;
  const cls = n === d ? "" : better ? "up" : "down";
  return `Day: ${esc(fmt(day))} · <span class="${cls}">${n > d ? "▲" : n < d ? "▼" : "="} vs day</span>`;
}
function renderHeadlineKpis() {
  const k = DATA.kpis || {};
  $("#kpi-mode").textContent = "Since launch · night vs day";
  if (!Object.keys(k).length) {
    $("#kpi-grid").innerHTML = emptyState("Headline KPIs will appear here once data.json is generated.");
    return;
  }
  $("#kpi-grid").innerHTML = [
    kpiCard("Night orders", fmtInt(k.night_orders),
      num(k.night_share_pct) !== null ? fmtPct(k.night_share_pct) + " of all orders since launch"
        : "Day orders: " + fmtInt(k.day_orders), true),
    kpiCard("Night AOV", fmtINR(k.night_aov), vsDay(k.night_aov, k.day_aov, v => fmtINR(v))),
    kpiCard("Night margin / order", fmtINR(k.night_margin_per_order),
      vsDay(k.night_margin_per_order, k.day_margin_per_order, v => fmtINR(v)), true),
    kpiCard("Night on-time", fmtPct(k.night_ontime_pct),
      vsDay(k.night_ontime_pct, k.day_ontime_pct, v => fmtPct(v))),
    kpiCard("Night refund rate", fmtPct(k.night_refund_rate_pct, 2),
      vsDay(k.night_refund_rate_pct, k.day_refund_rate_pct, v => fmtPct(v, 2), true)),
    kpiCard("Night repeat rate", fmtPct(k.night_repeat_rate_pct), "Customers with 2+ night orders", true),
    kpiCard("Net GMV (total)", fmtINR(k.net_gmv_total, { compact: true }),
      num(k.net_gmv_total) !== null ? fmtINR(k.net_gmv_total, { decimals: 0 }) + " since launch" : "")
  ].join("");
}

/* ---------------- filtering over aggregated cells ----------------
   filters_data rows are aggregated cells. group may be 'all',
   'free_delivery' or 'control': when "All customers" is chosen we use
   the 'all' cells if they exist (never all + free + control, which
   would double-count); a specific group uses only its own cells.
   The same guard applies to any dimension carrying an 'all' roll-up. */
const FILTER_DIMS = [
  { id: "f-city", key: "city", allLabel: "All cities" },
  { id: "f-band", key: "hour_band", allLabel: "All hour bands" },
  { id: "f-week", key: "week_start", allLabel: "All weeks" },
  { id: "f-group", key: "group", allLabel: "All customers" }
];
const GROUP_LABELS = { free_delivery: "Free delivery", control: "Control" };
const isAll = v => String(v).trim().toLowerCase() === "all";
function distinctValues(rows, key) {
  const seen = [];
  rows.forEach(r => { const v = r[key]; if (v !== undefined && v !== null && !isAll(v) && !seen.includes(String(v))) seen.push(String(v)); });
  if (key === "week_start") seen.sort();
  else if (key === "hour_band") seen.sort((a, b) => (parseInt(a, 10) || 99) - (parseInt(b, 10) || 99) || a.localeCompare(b));
  else seen.sort((a, b) => a.localeCompare(b));
  return seen;
}
function optionLabel(key, v) {
  if (key === "group") return GROUP_LABELS[v] || v;
  if (key === "week_start") return fmtDate(v);
  return v;
}
function initFilters() {
  const rows = arr(DATA.filters_data);
  const has = rows.length > 0;
  FILTER_DIMS.forEach(dim => {
    const sel = document.getElementById(dim.id);
    sel.innerHTML = `<option value="all">${esc(dim.allLabel)}</option>` +
      (has ? distinctValues(rows, dim.key).map(v =>
        `<option value="${esc(v)}">${esc(optionLabel(dim.key, v))}</option>`).join("") : "");
    sel.disabled = !has;
    sel.addEventListener("change", applyFilters);
  });
  $("#f-reset").disabled = !has;
  $("#f-reset").addEventListener("click", () => {
    FILTER_DIMS.forEach(d => { document.getElementById(d.id).value = "all"; });
    renderHeadlineKpis();
    renderOverview(ALL_SEL);
    $("#filter-status").innerHTML = has
      ? "Showing <strong>headline KPIs</strong> (since launch). Pick a filter to recompute KPIs and overview charts for that exact slice."
      : "";
  });
  if (!has) {
    $("#filter-hint").textContent = "Filtering switches on when data.json includes aggregated filter cells; headline KPIs below are unaffected.";
    $("#filter-status").textContent = "";
  } else {
    $("#filter-status").innerHTML = "Showing <strong>headline KPIs</strong> (since launch). Pick a filter to recompute KPIs and overview charts for that exact slice.";
  }
}
function selectCells(sel) {
  // filters_data holds every combination incl. 'all' roll-ups: exactly one
  // row matches a selection, so distinct customers/repeat are exact.
  return arr(DATA.filters_data).filter(r =>
    FILTER_DIMS.every(d => String(r[d.key]) === String(sel[d.key])));
}
function cellFor(sel) {
  const rows = selectCells(sel);
  return rows.length === 1 ? rows[0] : null;
}
const ALL_SEL = { city: "all", hour_band: "all", week_start: "all", group: "all" };
function currentSel() {
  const sel = {};
  FILTER_DIMS.forEach(d => { sel[d.key] = document.getElementById(d.id).value; });
  return sel;
}
function applyFilters() {
  const sel = currentSel();
  if (FILTER_DIMS.every(d => isAll(sel[d.key]))) {
    renderHeadlineKpis();
    renderOverview(ALL_SEL);
    $("#filter-status").innerHTML = "Showing <strong>headline KPIs</strong> (since launch). Pick a filter to recompute KPIs and overview charts for that exact slice.";
    return;
  }
  const r = cellFor(sel);
  const desc = FILTER_DIMS.filter(d => !isAll(sel[d.key]))
    .map(d => optionLabel(d.key, sel[d.key])).join(" · ");
  $("#kpi-mode").textContent = "Filtered slice — exact aggregated cell, since launch";
  if (!r) {
    $("#filter-status").innerHTML = `No aggregated cell matches <strong>${esc(desc)}</strong>. Try widening the filters.`;
    return;
  }
  const pct = (a, b) => (b > 0 ? (a / b) * 100 : null);
  $("#filter-status").innerHTML =
    `Showing <strong>${esc(desc)}</strong> — ${fmtInt(r.orders)} orders. Overview charts below follow the same slice; experiment, data-quality and answer tabs stay at since-launch totals.`;
  $("#kpi-grid").innerHTML = [
    kpiCard("Orders", fmtInt(r.orders), esc(desc), true),
    kpiCard("Net GMV", fmtINR(r.net_gmv, { compact: true }),
      fmtINR(r.net_gmv, { decimals: 0 }) + " after refunds · gross " + fmtINR(r.gmv, { compact: true })),
    kpiCard("AOV", r.orders ? fmtINR(r.gmv / r.orders) : "—", "GMV ÷ orders"),
    kpiCard("Margin / order", r.orders ? fmtINR(r.margin_total / r.orders) : "—",
      "Total margin " + fmtINR(r.margin_total, { compact: true }), true),
    kpiCard("On-time", fmtPct(pct(r.ontime_orders, r.orders)), fmtInt(r.ontime_orders) + " on-time orders"),
    kpiCard("Refund rate", fmtPct(pct(r.refund_gmv, r.gmv), 2), "Refunded " + fmtINR(r.refund_gmv, { compact: true })),
    kpiCard("Repeat in slice", fmtPct(pct(r.repeat_customers, r.customers)),
      fmtInt(r.repeat_customers) + " of " + fmtInt(r.customers) + " customers ordered 2+ times in this slice", true)
  ].join("");
  renderOverview(sel);
}

/* ---------------- SVG chart helpers ---------------- */
function niceTicks(min, max, count) {
  if (min === max) { min -= 1; max += 1; }
  const span = max - min, step0 = span / (count || 4);
  const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => s >= step0) || 10 * mag;
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step;
  const ticks = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return { lo, hi, ticks };
}
function legendHtml(items) {
  return '<div class="legend">' + items.map(i =>
    `<span><span class="sw" style="background:${i.color}"></span>${esc(i.name)}</span>`).join("") + "</div>";
}
function chartTable(headers, rows) {
  return `<details class="chart-data"><summary>Data table</summary><div class="table-scroll"><table><thead><tr>` +
    headers.map(h => `<th scope="col">${esc(h)}</th>`).join("") + "</tr></thead><tbody>" +
    rows.map(r => "<tr>" + r.map((c, i) => i === 0 ? `<td>${esc(c)}</td>` : `<td>${esc(c)}</td>`).join("") + "</tr>").join("") +
    "</tbody></table></div></details>";
}

/* Chart width follows the panel, not a fixed 640 viewBox: between 861-1120px
   the two-column panels are only ~420-530px wide, so a fixed 640 viewBox
   shrank 11px labels to ~7px and crowded the axis. Hidden tab panels report
   clientWidth 0, so estimate from the viewport/grid breakpoint then. */
function chartWidth(el) {
  const cw = el && el.clientWidth;
  if (cw > 0) return Math.max(260, Math.min(680, Math.round(cw)));
  const vw = window.innerWidth || 1024;
  const wrap = Math.min(1120, vw) - (vw <= 480 ? 28 : 40);
  const panel = vw > 1020 ? (wrap - 20) / 2 : wrap;
  return Math.max(260, Math.min(680, Math.round(panel - (vw <= 860 ? 36 : 44))));
}

/* Multi-series line chart. series: [{name,color,dashed,points:[{label,y}]}]
   band: optional {labels, low:[], high:[]} drawn behind the lines. */
function lineChart(el, cfg) {
  const series = cfg.series.filter(s => s.points.some(p => num(p.y) !== null));
  if (!series.length && !cfg.band) { el.innerHTML = emptyState(cfg.empty || "No data for this chart yet."); return; }
  const labels = (series[0] ? series[0].points.map(p => p.label) : cfg.band.labels);
  const allY = [];
  series.forEach(s => s.points.forEach(p => { if (num(p.y) !== null) allY.push(num(p.y)); }));
  if (cfg.band) { cfg.band.low.forEach(v => { if (num(v) !== null) allY.push(num(v)); });
                  cfg.band.high.forEach(v => { if (num(v) !== null) allY.push(num(v)); }); }
  if (!allY.length) { el.innerHTML = emptyState(cfg.empty || "No data for this chart yet."); return; }
  const W = chartWidth(el), H = W < 430 ? 270 : 320;
  const m = { t: 16, r: 66, b: 56, l: 56 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const zeroBase = cfg.zeroBase !== false;
  const yMin = Math.min(...allY), yMax = Math.max(...allY);
  let lo, hi, ticks;
  if (zeroBase) {
    ({ lo, hi, ticks } = niceTicks(Math.min(0, yMin), yMax, cfg.yTickCount || 4));
  } else {
    // Tight data-range axis (forecast): pad the data span by 8% and round
    // outward to a clean step, so lines/band use the full plot height at
    // every width instead of sitting at the top of a 0-based axis.
    const span = Math.max(yMax - yMin, 1);
    const rawStep = span / 5;
    const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
    const step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= rawStep) || 10 * mag;
    lo = Math.floor((yMin - span * 0.08) / step) * step;
    hi = Math.ceil((yMax + span * 0.08) / step) * step;
    ticks = [];
    for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  }
  const xPad = 12;
  const x = i => m.l + xPad + (labels.length === 1 ? (iw - 2 * xPad) / 2
    : (i / (labels.length - 1)) * (iw - 2 * xPad));
  const y = v => m.t + ih - ((v - lo) / (hi - lo)) * ih;
  const fmt = cfg.yFmt || (v => fmtInt(v));
  let svg = "";
  ticks.forEach(t => {
    svg += `<line class="${t === 0 ? "zero" : "grid"}" x1="${m.l}" x2="${W - m.r}" y1="${y(t)}" y2="${y(t)}"/>` +
      `<text class="tick" x="${m.l - 8}" y="${y(t) + 4}" text-anchor="end">${esc(fmt(t))}</text>`;
  });
  // Thin x labels to what fits the actual plot width (~64px per label);
  // always keep first and last, dropping a too-close neighbour of the last.
  const maxLabels = Math.max(3, Math.floor(iw / 64));
  const step = Math.max(1, Math.ceil(labels.length / maxLabels));
  const shown = labels.map((_, i) => i).filter(i => i % step === 0);
  if (shown[shown.length - 1] !== labels.length - 1) {
    if (labels.length - 1 - shown[shown.length - 1] < step && shown.length > 1) shown.pop();
    shown.push(labels.length - 1);
  }
  shown.forEach(i => {
    svg += `<text class="tick" transform="translate(${x(i)},${H - m.b + 14}) rotate(-28)" text-anchor="end">${esc(labels[i])}</text>`;
  });
  if (cfg.band) {
    const top = cfg.band.high.map((v, i) => num(v) === null ? null : `${x(i)},${y(num(v))}`).filter(Boolean);
    const bot = cfg.band.low.map((v, i) => num(v) === null ? null : `${x(i)},${y(num(v))}`).filter(Boolean).reverse();
    if (top.length && bot.length)
      svg += `<polygon points="${top.concat(bot).join(" ")}" fill="${C.rose}" opacity="0.5" stroke="${C.roseDark}" stroke-width="1.4" stroke-dasharray="4 3"/>`;
  }
  const endLabels = [];
  series.forEach(s => {
    const pts = s.points.map((p, i) => num(p.y) === null ? null : { cx: x(i), cy: y(num(p.y)), v: num(p.y) }).filter(Boolean);
    if (pts.length > 1)
      svg += `<polyline points="${pts.map(p => p.cx + "," + p.cy).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"${s.dashed ? ' stroke-dasharray="6 5"' : ""}/>`;
    pts.forEach(p => { svg += `<circle cx="${p.cx}" cy="${p.cy}" r="3.6" fill="${s.color}"><title>${esc(s.name)}: ${esc(fmt(p.v))}</title></circle>`; });
    if (pts.length && cfg.endLabels !== false) {
      const last = pts[pts.length - 1];
      endLabels.push({ x: last.cx + 9, y: last.cy + 4, text: fmt(last.v) });
    }
  });
  endLabels.sort((a, b) => a.y - b.y);
  for (let i = 1; i < endLabels.length; i++)
    if (endLabels[i].y - endLabels[i - 1].y < 21) endLabels[i].y = endLabels[i - 1].y + 21;
  endLabels.forEach(l => {
    const ly = Math.min(Math.max(l.y, m.t + 8), H - m.b);
    svg += `<text class="val" x="${l.x}" y="${ly}" text-anchor="start">${esc(l.text)}</text>`;
  });
  el.innerHTML = legendHtml(series.map(s => ({ name: s.name, color: s.color }))
      .concat(cfg.band ? [{ name: cfg.band.name || "Uncertainty band", color: C.rose }] : [])) +
    `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(cfg.aria || cfg.title || "Line chart")}">${svg}</svg>` +
    (cfg.table ? chartTable(cfg.table.headers, cfg.table.rows) : "");
}

/* Horizontal diverging bars — built for margin, where sign is the story. */
function barChart(el, cfg) {
  const rows = cfg.rows.filter(r => num(r.value) !== null);
  if (!rows.length) { el.innerHTML = emptyState(cfg.empty || "No data for this chart yet."); return; }
  const fmt = cfg.fmt || (v => fmtINR(v));
  const W = chartWidth(el), rowH = 44, m = { t: 8, r: 76, b: 30, l: W < 430 ? 108 : 150 };
  const H = m.t + m.b + rows.length * rowH, iw = W - m.l - m.r;
  const vals = rows.map(r => num(r.value));
  let { lo, hi, ticks } = niceTicks(Math.min(0, Math.min(...vals)), Math.max(0, Math.max(...vals)), 4);
  // Keep zero visibly inside the plot even when every bar has one sign,
  // so negative bars clearly extend left of the zero line.
  if (hi <= 0) hi = -lo * 0.28;
  if (lo >= 0) lo = -hi * 0.28;
  ticks = ticks.filter(t => t > lo && t < hi);
  if (!ticks.includes(0)) ticks.push(0);
  const x = v => m.l + ((v - lo) / (hi - lo)) * iw;
  let svg = `<line class="axis" x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}"/>`;
  ticks.forEach(t => {
    svg += `<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${m.t}" y2="${H - m.b}"/>` +
      `<text class="tick" x="${x(t)}" y="${H - m.b + 18}" text-anchor="middle">${esc(fmt(t))}</text>`;
  });
  svg += `<line class="zero" x1="${x(0)}" x2="${x(0)}" y1="${m.t}" y2="${H - m.b}"/>`;
  rows.forEach((r, i) => {
    const v = num(r.value), cy = m.t + i * rowH + rowH / 2, bh = 24;
    const bx = Math.min(x(0), x(v)), bw = Math.max(2, Math.abs(x(v) - x(0)));
    const color = r.color || (v < 0 ? C.rose : C.teal);
    svg += `<text class="cat" x="${m.l - 10}" y="${cy + 4}" text-anchor="end">${esc(r.label)}</text>` +
      `<rect x="${bx}" y="${cy - bh / 2}" width="${bw}" height="${bh}" rx="5" fill="${color}"><title>${esc(r.label)}: ${esc(fmt(v))}</title></rect>` +
      (v < 0 && bw > 74
        ? `<text class="val val-in" x="${bx + 9}" y="${cy + 4}" text-anchor="start">${esc(fmt(v))}</text>`
        : `<text class="val" x="${v < 0 ? bx - 8 : bx + bw + 8}" y="${cy + 4}" text-anchor="${v < 0 ? "end" : "start"}">${esc(fmt(v))}</text>`);
  });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(cfg.aria || "Bar chart")}">${svg}</svg>` +
    chartTable([cfg.labelHeader || "Group", cfg.valueHeader || "Value"],
      rows.map(r => [r.label, fmt(num(r.value))]));
}

/* Waterfall: steps are signed components; a final step whose label reads
   like a total (margin/total/contribution) is drawn as the total bar. */
function waterfall(el, steps, aria) {
  const rows = arr(steps).filter(s => s && num(s.value) !== null);
  if (!rows.length) { el.innerHTML = emptyState("Waterfall will appear once margin components are in data.json."); return; }
  const isTotalLabel = s => /total|contribution|margin per|net margin/i.test(String(s.label || ""));
  const netIdx = rows.findIndex(s => /net revenue/i.test(String(s.label || "")));
  const context = netIdx > 0 ? rows.slice(0, netIdx) : [];
  const stepsUsed = netIdx > 0 ? rows.slice(netIdx) : rows;
  let running = 0;
  const bars = stepsUsed.map((s, i) => {
    const v = num(s.value);
    if (i === stepsUsed.length - 1 && stepsUsed.length > 1 && isTotalLabel(s))
      return { label: s.label, from: 0, to: v, total: true, value: v };
    const bar = { label: s.label, from: running, to: running + v, value: v };
    running += v;
    return bar;
  });
  if (!bars.some(b => b.total)) bars.push({ label: "Contribution / order", from: 0, to: running, total: true, value: running });
  const W = chartWidth(el), H = W < 430 ? 280 : 320, m = { t: 30, r: 14, b: 64, l: 56 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const extremes = bars.flatMap(b => [b.from, b.to]).concat([0]);
  const { lo, hi, ticks } = niceTicks(Math.min(...extremes), Math.max(...extremes), 4);
  const y = v => m.t + ih - ((v - lo) / (hi - lo)) * ih;
  const slot = iw / bars.length, bw = Math.min(74, slot * 0.62);
  let svg = "";
  ticks.forEach(t => {
    svg += `<line class="${t === 0 ? "zero" : "grid"}" x1="${m.l}" x2="${W - m.r}" y1="${y(t)}" y2="${y(t)}"/>` +
      `<text class="tick" x="${m.l - 8}" y="${y(t) + 4}" text-anchor="end">${esc(fmtINR(t, { decimals: 0 }))}</text>`;
  });
  bars.forEach((b, i) => {
    const cx = m.l + slot * i + slot / 2;
    const top = y(Math.max(b.from, b.to)), height = Math.max(2, Math.abs(y(b.from) - y(b.to)));
    const color = b.total ? C.plum : b.value < 0 ? C.rose : C.teal;
    if (i > 0 && !b.total) {
      const prev = bars[i - 1];
      svg += `<line class="grid" x1="${m.l + slot * (i - 1) + slot / 2 + bw / 2}" x2="${cx - bw / 2}" y1="${y(prev.to)}" y2="${y(prev.to)}"/>`;
    }
    svg += `<rect x="${cx - bw / 2}" y="${top}" width="${bw}" height="${height}" rx="5" fill="${color}"><title>${esc(b.label)}: ${esc(fmtINR(b.value))}</title></rect>` +
      `<text class="val" x="${cx}" y="${top - 8}" text-anchor="middle">${esc((b.value > 0 && !b.total ? "+" : "") + fmtINR(b.value))}</text>`;
    const words = String(b.label).split(" ");
    let line1 = "", line2 = "";
    words.forEach(w => { if ((line1 + " " + w).trim().length <= 14 && !line2) line1 = (line1 + " " + w).trim(); else line2 = (line2 + " " + w).trim(); });
    svg += `<text class="tick" x="${cx}" y="${H - 38}" text-anchor="middle">${esc(line1)}</text>` +
      (line2 ? `<text class="tick" x="${cx}" y="${H - 22}" text-anchor="middle">${esc(line2)}</text>` : "");
  });
  el.innerHTML = (context.length
      ? `<p class="hint">${context.map(c => esc(c.label) + " " + esc(fmtINR(c.value))).join(" · ")} → net revenue below.</p>` : "") +
    `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(aria)}">${svg}</svg>` +
    chartTable(["Component", "₹ / order"],
      context.concat(bars).map(b => [b.label, fmtINR(b.value)]));
}

/* ---------------- overview tables & charts (follow filters) ---------------- */
function renderOverview(sel) {
  sel = sel || ALL_SEL;
  const hasCells = arr(DATA.filters_data).length > 0;
  const at = (patch) => hasCells ? cellFor(Object.assign({}, sel, patch)) : null;
  // Night vs day within the selected city/week/group (band filter ignored here)
  const allR = at({ hour_band: "all" }), nightR = at({ hour_band: "00\u201304 Night" });
  if (allR && nightR) {
    const dayOrders = allR.orders - nightR.orders;
    const rows = [
      ["Orders", nightR.orders, dayOrders, fmtInt],
      ["AOV", nightR.orders ? nightR.gmv / nightR.orders : null,
              dayOrders ? (allR.gmv - nightR.gmv) / dayOrders : null, v => fmtINR(v)],
      ["Margin / order", nightR.orders ? nightR.margin_total / nightR.orders : null,
              dayOrders ? (allR.margin_total - nightR.margin_total) / dayOrders : null, v => fmtINR(v)],
      ["On-time", nightR.orders ? 100 * nightR.ontime_orders / nightR.orders : null,
              dayOrders ? 100 * (allR.ontime_orders - nightR.ontime_orders) / dayOrders : null, v => fmtPct(v)],
      ["Refund rate", nightR.gmv ? 100 * nightR.refund_gmv / nightR.gmv : null,
              (allR.gmv - nightR.gmv) ? 100 * (allR.refund_gmv - nightR.refund_gmv) / (allR.gmv - nightR.gmv) : null,
              v => fmtPct(v, 2)]
    ];
    $("#compare-table").innerHTML =
      `<div class="table-scroll"><table><thead><tr><th scope="col">Metric</th><th scope="col">Night</th><th scope="col">Day</th></tr></thead><tbody>` +
      rows.map(r => `<tr><td>${esc(r[0])}</td><td class="${r[0].includes("Margin") ? signClass(r[1]) : ""}">${esc(r[3](r[1]))}</td><td>${esc(r[3](r[2]))}</td></tr>`).join("") +
      "</tbody></table></div>" +
      `<p class="hint" style="margin-top:12px">Night repeat rate: <strong>${esc(fmtPct(nightR.customers ? 100 * nightR.repeat_customers / nightR.customers : null))}</strong> of night customers in this slice ordered 2+ night orders. Night promise is 15 min vs 10 min in the day.</p>`;
  }
  // Weekly orders within selected city/group (band/week filters ignored for trend)
  const weeks = distinctValues(arr(DATA.filters_data), "week_start");
  const wkRows = weeks.map(w => {
    const r = hasCells ? cellFor({ city: sel.city, hour_band: "all", week_start: w, group: sel.group }) : null;
    return r ? { week_start: w, night_orders: r.night_orders, day_orders: r.orders - r.night_orders,
                 night_gmv: r.night_gmv,
                 night_margin: r.night_orders ? r.night_margin_total / r.night_orders : null,
                 ontime: r.night_orders ? 100 * r.night_ontime_orders / r.night_orders : null } : null;
  }).filter(Boolean);
  lineChart($("#chart-weekly"), {
    title: "Weekly night and day orders", empty: "Weekly trend will appear once weekly data is in data.json.",
    aria: "Line chart of weekly night orders versus day orders",
    series: [
      { name: "Night orders", color: C.roseDark, points: wkRows.map(w => ({ label: fmtDateShort(w.week_start), y: w.night_orders })) },
      { name: "Day orders", color: C.teal, points: wkRows.map(w => ({ label: fmtDateShort(w.week_start), y: w.day_orders })) }
    ],
    table: { headers: ["Week starting", "Night orders", "Day orders", "Night GMV", "Night margin / order", "Night on-time"],
      rows: wkRows.map(w => [fmtDate(w.week_start), fmtInt(w.night_orders), fmtInt(w.day_orders),
        fmtINR(w.night_gmv, { compact: true }), fmtINR(w.night_margin), fmtPct(w.ontime)]) }
  });
  // City night margin within selected week/group
  const cities = distinctValues(arr(DATA.filters_data), "city");
  const cityRows = cities.map(c => {
    const r = hasCells ? cellFor({ city: c, hour_band: "00\u201304 Night", week_start: sel.week_start, group: sel.group }) : null;
    const all = hasCells ? cellFor({ city: c, hour_band: "all", week_start: sel.week_start, group: sel.group }) : null;
    return (r && all) ? { city: c, night: r, all } : null;
  }).filter(Boolean);
  barChart($("#chart-city-margin"), {
    aria: "Bar chart of contribution margin per night order by city, worst first",
    empty: "City margins will appear once city data is in data.json.",
    labelHeader: "City", valueHeader: "Night margin / order",
    rows: cityRows.slice()
      .sort((a, b) => (a.night.margin_total / a.night.orders) - (b.night.margin_total / b.night.orders))
      .map(x => ({ label: x.city, value: x.night.orders ? x.night.margin_total / x.night.orders : null }))
  });
  // Hour-band margin within selected city/week/group
  const bands = distinctValues(arr(DATA.filters_data), "hour_band");
  barChart($("#chart-hour-margin"), {
    aria: "Bar chart of contribution margin per order by hour band",
    empty: "Hour-band margins will appear once hour-band data is in data.json.",
    labelHeader: "Hour band", valueHeader: "Margin / order",
    rows: bands.map(b => {
      const r = hasCells ? cellFor({ city: sel.city, hour_band: b, week_start: sel.week_start, group: sel.group }) : null;
      return { label: b, value: r && r.orders ? r.margin_total / r.orders : null };
    })
  });
  // City detail + drill-down
  $("#city-table").innerHTML = cityRows.length
    ? `<table><caption>Since launch, following the week/group filters. Click a city to drill into it.</caption>
       <thead><tr><th scope="col">City</th><th scope="col">Orders</th><th scope="col">Night orders</th><th scope="col">Net GMV</th>
       <th scope="col">Night AOV</th><th scope="col">Night margin / order</th><th scope="col">Day margin / order</th>
       <th scope="col">Night on-time</th><th scope="col">Night refund rate</th></tr></thead><tbody>` +
      cityRows.map(x => {
        const n = x.night, a = x.all, dayOrders = a.orders - n.orders;
        return `<tr><td><button type="button" class="city-link" data-city="${esc(x.city)}">${esc(x.city)}</button></td>
        <td>${fmtInt(a.orders)}</td><td>${fmtInt(n.orders)}</td>
        <td>${fmtINR(a.net_gmv, { compact: true })}</td><td>${fmtINR(n.orders ? n.gmv / n.orders : null)}</td>
        <td class="${signClass(n.orders ? n.margin_total / n.orders : null)}">${fmtINR(n.orders ? n.margin_total / n.orders : null)}</td>
        <td class="${signClass(dayOrders ? (a.margin_total - n.margin_total) / dayOrders : null)}">${fmtINR(dayOrders ? (a.margin_total - n.margin_total) / dayOrders : null)}</td>
        <td>${fmtPct(n.orders ? 100 * n.ontime_orders / n.orders : null)}</td>
        <td>${fmtPct(n.gmv ? 100 * n.refund_gmv / n.gmv : null, 2)}</td></tr>`;
      }).join("") + "</tbody></table>"
    : emptyState("City table will appear once city data is in data.json.");
  $$("#city-table .city-link").forEach(btn => btn.addEventListener("click", () => {
    document.getElementById("f-city").value = btn.dataset.city;
    applyFilters();
    document.querySelector(".filter-panel").scrollIntoView({ behavior: "smooth", block: "start" });
  }));
}

/* ---------------- CFO simulator ----------------
   margin/order = goodsMarginRate × (AOV×(1+uplift) − discount)
                  + delivery fee − rider − packaging
                  − store cost per night ÷ orders per store-night
   Break-even orders/store-night solves margin/order = 0 for volume. */
function simDefaults() {
  const d = DATA.simulator_defaults || {};
  const rate = num(d.gross_margin_on_goods) ?? num(d.gross_margin_rate) ?? num(d.gm_rate) ??
    (num(d.gross_margin_pct) !== null ? num(d.gross_margin_pct) / 100 : 0.22);
  return {
    ordersPerStoreNight: num(d.night_orders_per_store_night), nightOrders: num(d.night_orders),
    avgGmv: num(d.avg_gmv), avgDiscount: num(d.avg_discount) ?? 0,
    deliveryFee: num(d.delivery_fee) ?? 0, riderCost: num(d.rider_cost) ?? 0,
    packaging: num(d.packaging) ?? 0, storeCost: num(d.store_cost) ?? 0,
    activeStores: num(d.active_stores) ?? 1, nights: num(d.nights) ?? 1,
    repeatRate: num(d.repeat_rate), goodsRate: rate
  };
}
function renderSimulator() {
  const d = simDefaults();
  const controlsEl = $("#sim-controls"), resultsEl = $("#sim-results");
  if (d.avgGmv === null || d.ordersPerStoreNight === null) {
    controlsEl.innerHTML = emptyState("Simulator switches on once simulator defaults (average GMV, orders per store-night, costs) are in data.json.");
    resultsEl.innerHTML = "";
    $("#sim-assumptions").innerHTML = "";
    return;
  }
  // Offset the fee slider grid so the exact current fee (₹11.58) is a
  // valid stop while keyboard/drag steps stay a sensible ₹0.50.
  const feeOffset = Math.round((((d.deliveryFee % 0.5) + 0.5) % 0.5) * 100) / 100;
  const sliders = [
    { id: "fee", label: "Delivery fee charged", min: feeOffset, max: 80 + feeOffset, step: 0.5, value: d.deliveryFee, fmt: v => fmtINR(v, { decimals: 2 }), noteMin: "₹0", noteMax: "₹80" },
    { id: "uplift", label: "Minimum-basket AOV uplift", min: 0, max: 50, step: 1, value: 0, fmt: v => "+" + v + "% AOV" },
    { id: "rider", label: "Rider cost / order", min: 0, max: Math.max(120, Math.ceil(d.riderCost * 2)), step: 1, value: Math.round(d.riderCost), fmt: v => fmtINR(v, { decimals: 0 }) },
    { id: "stores", label: "Active night stores", min: 1, max: Math.max(50, Math.ceil(d.activeStores * 3)), step: 1, value: Math.round(d.activeStores), fmt: v => fmtInt(v) + " stores" }
  ];
  controlsEl.innerHTML = sliders.map(s => `
    <div class="sim-control">
      <label for="sim-${s.id}">${esc(s.label)} <output id="sim-${s.id}-out" for="sim-${s.id}"></output></label>
      <input type="range" id="sim-${s.id}" min="${s.min}" max="${s.max}" step="${s.step}" value="${s.value}">
      <div class="range-note"><span>${esc(s.noteMin || s.fmt(s.min))}</span><span>${esc(s.noteMax || s.fmt(s.max))}</span></div>
    </div>`).join("");
  $("#sim-assumptions").innerHTML = `<ul>
    <li>Starting point from data: AOV ${fmtINR(d.avgGmv)}, average discount ${fmtINR(d.avgDiscount)},
      packaging ${fmtINR(d.packaging)}/order, night store cost ${fmtINR(d.storeCost, { decimals: 0 })}/store-night,
      ${fmtNum(d.ordersPerStoreNight, 2)} night orders per store-night, ${fmtInt(d.nights)} nights in the horizon${d.repeatRate !== null ? `, repeat rate ${fmtPct(d.repeatRate <= 1 ? d.repeatRate * 100 : d.repeatRate)}` : ""}.</li>
    <li>Goods margin is ${(d.goodsRate * 100).toFixed(0)}% of (GMV after the AOV uplift, minus the average discount, held fixed).</li>
    <li>Margin/order = goods margin + delivery fee − rider cost − packaging − store cost ÷ orders per store-night.
      Total = margin/order × orders per store-night × active stores × nights.</li>
    <li>Break-even orders/store-night = store cost ÷ contribution per order before store cost.
      If that contribution is zero or negative, no volume breaks even — price or cost must move first.</li>
    <li>Total nightly demand is held at today's level; changing active stores redistributes the same demand across fewer/more stores. Not modelled: demand response. A higher fee or minimum basket may cut order volume; the experiment tab is the evidence for how much.</li>
  </ul>`;
  function update() {
    const v = {};
    sliders.forEach(s => {
      v[s.id] = Number(document.getElementById("sim-" + s.id).value);
      document.getElementById("sim-" + s.id + "-out").textContent = s.fmt(v[s.id]);
    });
    const aov = d.avgGmv * (1 + v.uplift / 100);
    const beforeStore = d.goodsRate * (aov - d.avgDiscount) + v.fee - v.rider - d.packaging;
    // Total nightly demand is held fixed at today's level; changing active
    // stores redistributes it, so fewer stores = more orders per store-night.
    const demandPerNight = d.nightOrders !== null && d.nights > 0
      ? d.nightOrders / d.nights : d.ordersPerStoreNight * d.activeStores;
    const ordersPerStoreNight = v.stores > 0 ? demandPerNight / v.stores : 0;
    const storePerOrder = ordersPerStoreNight > 0 ? d.storeCost / ordersPerStoreNight : 0;
    const margin = beforeStore - storePerOrder;
    const totalOrders = d.nightOrders !== null ? d.nightOrders : demandPerNight * d.nights;
    const total = margin * totalOrders;
    const breakEven = beforeStore > 0 ? d.storeCost / beforeStore : null;
    const gap = breakEven !== null ? breakEven - ordersPerStoreNight : null;
    resultsEl.innerHTML = `
      <div class="sim-result hero-result"><div class="label">Contribution margin / night order</div>
        <div class="value">${fmtINR(margin)}</div>
        <div class="sub">At AOV ${fmtINR(aov)} · store cost ${fmtINR(storePerOrder)}/order at ${fmtNum(ordersPerStoreNight, 1)} orders/store-night</div></div>
      <div class="sim-result"><div class="label">Total contribution</div>
        <div class="value ${signClass(total)}">${fmtINR(total, { compact: true })}</div>
        <div class="sub">${fmtInt(totalOrders)} night orders · ${fmtInt(v.stores)} stores × ${fmtInt(d.nights)} nights</div></div>
      <div class="sim-result"><div class="label">Break-even volume</div>
        <div class="value">${breakEven !== null ? fmtNum(breakEven, 1) + " orders" : "No break-even"}</div>
        <div class="sub">${breakEven !== null
          ? `per store-night — ${gap > 0 ? fmtNum(gap, 1) + " more than this scenario\u2019s volume" : fmtNum(Math.abs(gap), 1) + " of headroom at this scenario\u2019s volume"}`
          : "Per-order contribution before store cost is " + fmtINR(beforeStore) + "; volume alone cannot fix that."}</div></div>`;
  }
  sliders.forEach(s => document.getElementById("sim-" + s.id).addEventListener("input", update));
  update();
}

/* ---------------- experiment ---------------- */
function groupRow(groups, key) {
  return groups.find(g => String(g.group).toLowerCase().includes(key)) || {};
}
function renderExperiment() {
  const exp = DATA.experiment || {};
  const groups = arr(exp.groups);
  const free = groupRow(groups, "free"), control = groupRow(groups, "control");
  const lift = num(exp.lift_pct), p = num(exp.p_value);
  const ciLo = num(exp.ci_low_pct) ?? num(exp.lift_ci_low_pct), ciHi = num(exp.ci_high_pct) ?? num(exp.lift_ci_high_pct);
  if (!groups.length && lift === null) {
    $("#experiment-summary").innerHTML = `<div class="panel">${emptyState("Experiment readout will appear once experiment data is in data.json.")}</div>`;
    $("#experiment-table").innerHTML = "";
    lineChart($("#chart-exp-weekly"), { series: [], empty: "Weekly experiment lift will appear once weekly experiment data is in data.json." });
    return;
  }
  const significant = (p !== null && p < 0.05) || (ciLo !== null && ciHi !== null && (ciLo > 0 || ciHi < 0));
  const marginFree = num(free.margin_per_user), marginControl = num(control.margin_per_user);
  const marginDiff = marginFree !== null && marginControl !== null ? marginFree - marginControl : null;
  $("#experiment-summary").innerHTML = `
    <div class="callout${marginDiff !== null && marginDiff < 0 ? " rose" : ""}">
      <h3>Free delivery ${lift === null ? "" : (lift >= 0 ? "lifted" : "reduced")} night orders per assigned user by
        <span class="big">${esc(fmtSignedPct(lift))}</span></h3>
      <p>${significant
        ? "The lift is statistically distinguishable from zero at the 5% level."
        : "On current data the lift is not statistically distinguishable from zero — treat the point estimate with care."}
        ${marginDiff !== null
          ? `But margin per assigned user moved <strong>${esc(fmtINR(marginDiff))}</strong> (${fmtINR(marginFree)} free vs ${fmtINR(marginControl)} control) — volume and profit are different questions, and the simulator shows what fee or basket size closes the gap.`
          : ""}</p>
      <div class="stat-row">
        <div class="stat"><div class="label">Lift</div><div class="value">${esc(fmtSignedPct(lift))}</div></div>
        <div class="stat"><div class="label">95% CI</div><div class="value">${ciLo !== null && ciHi !== null ? esc(fmtSignedPct(ciLo) + " to " + fmtSignedPct(ciHi)) : "—"}</div></div>
        <div class="stat"><div class="label">p-value</div><div class="value">${p === null ? "—" : p < 0.001 ? "&lt;0.001" : p.toFixed(3)}</div></div>
        <div class="stat"><div class="label">Orders / user (free vs control)</div>
          <div class="value">${esc(fmtNum(free.night_orders_per_user, 3))} vs ${esc(fmtNum(control.night_orders_per_user, 3))}</div></div>
      </div>
    </div>`;
  const eff = exp.effects || {};
  const effLine = (label, e, fmt) => e
    ? `<li><strong>${esc(label)}:</strong> ${esc(fmt(e.diff))} (95% CI ${esc(fmt(e.ci_low))} to ${esc(fmt(e.ci_high))}, p = ${e.p_value < 0.001 ? "&lt;0.001" : num(e.p_value).toFixed(3)})</li>` : "";
  const effHtml = [effLine("Conversion difference", eff.conversion_pp, v => fmtNum(v, 2) + " pp"),
                   effLine("AOV difference", eff.aov_per_order, v => fmtINR(v)),
                   effLine("Margin / assigned user difference", eff.margin_per_user, v => fmtINR(v)),
                   effLine("Variable margin / assigned user difference", eff.variable_margin_per_user, v => fmtINR(v))]
    .filter(Boolean).join("");
  if (effHtml) $("#experiment-summary").innerHTML +=
    `<div class="panel"><h3>Effect sizes with uncertainty (free \u2212 control)</h3><ul class="effect-list">${effHtml}</ul>` +
    `<p class="hint">Orders/converter is descriptive only (it conditions on buying). AOV is per order; margin/user is the causal per-assigned-user view.</p></div>`;
  const metrics = [
    ["Assigned users", "assigned_users", fmtInt],
    ["Converters (≥1 night order)", "converters", fmtInt],
    ["Conversion", "conversion_pct", v => fmtPct(v)],
    ["Night orders / assigned user", "night_orders_per_user", v => fmtNum(v, 3)],
    ["AOV", "aov", v => fmtINR(v)],
    ["Orders / converter (descriptive)", "orders_per_converter", v => fmtNum(v, 3)],
    ["Margin / order", "margin_per_order", v => fmtINR(v)],
    ["Margin / assigned user", "margin_per_user", v => fmtINR(v)],
    ["Variable margin / assigned user", "variable_margin_per_user", v => fmtINR(v)]
  ];
  $("#experiment-table").innerHTML = groups.length
    ? `<table><thead><tr><th scope="col">Metric</th><th scope="col">Free delivery</th><th scope="col">Control</th></tr></thead><tbody>` +
      metrics.map(m => `<tr><td>${esc(m[0])}</td><td>${esc(m[2](free[m[1]]))}</td><td>${esc(m[2](control[m[1]]))}</td></tr>`).join("") +
      "</tbody></table>"
    : emptyState("Group table will appear once experiment groups are in data.json.");
  const wk = arr(exp.weekly);
  lineChart($("#chart-exp-weekly"), {
    title: "Weekly night orders per assigned user by group",
    aria: "Line chart of weekly night orders per assigned user, free delivery versus control",
    empty: "Weekly experiment data will appear once it is in data.json.",
    yFmt: v => fmtNum(v, 3),
    series: [
      { name: "Free delivery", color: C.roseDark, points: wk.map(w => ({ label: fmtDateShort(w.week_start), y: w.free_orders_per_user })) },
      { name: "Control", color: C.teal, points: wk.map(w => ({ label: fmtDateShort(w.week_start), y: w.control_orders_per_user })) }
    ],
    table: { headers: ["Week starting", "Free / user", "Control / user", "Lift"],
      rows: wk.map(w => [fmtDate(w.week_start), fmtNum(w.free_orders_per_user, 3),
        fmtNum(w.control_orders_per_user, 3), fmtSignedPct(w.lift_pct)]) }
  });
}

/* ---------------- data quality & answers ---------------- */
function renderDq() {
  const dq = arr(DATA.dq);
  $("#dq-table").innerHTML = dq.length
    ? `<table><thead><tr><th scope="col">Issue found</th><th scope="col">Rows affected</th><th scope="col">Fix applied</th></tr></thead><tbody>` +
      dq.map(d => `<tr><td><strong>${esc(d.issue)}</strong></td><td>${fmtInt(d.rows)}</td><td style="text-align:left">${esc(d.fix)}</td></tr>`).join("") +
      "</tbody></table>"
    : emptyState("Data-quality log will appear once it is in data.json.");
}
/* Answers may arrive as the contracted list [{n,question,answer,detail}]
   or as a dict {q1_...: value, ...} — render either faithfully. */
const ANSWER_QUESTIONS = {
  q1: "How many delivered orders are there after cleaning (all 16 weeks)?",
  q2: "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
  q3: "What share of orders since launch are night orders (%)?",
  q4: "What is the average order value (GMV) of night orders and of day orders since launch?",
  q5: "What is the on-time % for night and for day orders since launch?",
  q6: "What is the contribution margin per order for night and for day orders since launch?",
  q7: "Which city has the most negative contribution margin per night order?",
  q8: "What is the night repeat rate?",
  q9: "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?",
  q10: "How many duplicate order rows were removed?",
  q11: "How many raw rows have timestamps stamped in UTC?",
  q12: "Experiment: night orders per assigned user, free delivery vs control, and % lift?"
};
function formatAnswerValue(key, value) {
  const k = String(key).toLowerCase();
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.map(v => formatAnswerValue(key, v)).join("; ");
  if (typeof value === "object") {
    return Object.entries(value).map(([kk, vv]) =>
      `${kk.replace(/_/g, " ")}: ${formatAnswerValue(kk, vv)}`).join(" · ");
  }
  if (typeof value === "number") {
    if (/pct|percent|share|rate/.test(k) && !/per_user|customers/.test(k)) return fmtPct(value, 2);
    if (/gmv|margin|aov|revenue|fee|cost|value/.test(k) && !/per_user/.test(k))
      return Math.abs(value) >= 100000 ? fmtINR(value, { compact: true }) + " (" + fmtINR(value, { decimals: 0 }) + ")" : fmtINR(value);
    if (/per_user|lift/.test(k)) return /lift/.test(k) ? fmtSignedPct(value) : fmtNum(value, 4);
    return Number.isInteger(value) ? fmtInt(value) : fmtNum(value, 2);
  }
  return String(value);
}
function normaliseAnswers() {
  if (Array.isArray(DATA.answers)) return DATA.answers;
  if (DATA.answers && typeof DATA.answers === "object") {
    return Object.entries(DATA.answers).map(([key, value]) => {
      const m = key.match(/^q(\d+)/i);
      const n = m ? Number(m[1]) : key;
      return { n, question: ANSWER_QUESTIONS["q" + n] || key.replace(/_/g, " "),
        answer: formatAnswerValue(key, value) };
    });
  }
  return [];
}
function renderAnswers() {
  const answers = normaliseAnswers().slice().sort((a, b) => (num(a.n) || 0) - (num(b.n) || 0));
  $("#answers-table").innerHTML = answers.length
    ? `<table><thead><tr><th scope="col">#</th><th scope="col">Question</th><th scope="col">Answer</th></tr></thead><tbody>` +
      answers.map(a => `<tr><td><span class="badge">${esc(a.n)}</span></td>
        <td style="text-align:left">${esc(a.question)}</td>
        <td style="text-align:left"><strong>${esc(a.answer)}</strong>${a.detail ? `<span class="detail">${esc(a.detail)}</span>` : ""}</td></tr>`).join("") +
      "</tbody></table>"
    : emptyState("The 12 answers will appear here once they are in data.json.");
}

/* ---------------- robustness: tornado, stores, playbook ---------------- */
function renderRobustness() {
  const rb = DATA.robustness || {};
  const rows = arr(rb.tornado);
  const base = num(rb.base_margin_per_order);
  if (rows.length && base !== null) {
    const lo = Math.min(...rows.map(r => num(r.margin_adverse))) - 3;
    const hi = 2;
    const pct = v => ((v - lo) / (hi - lo) * 100).toFixed(1) + "%";
    $("#tornado-body").innerHTML = `<div class="tornado">` + rows.map(r =>
      `<div class="tornado-row">
        <div class="tornado-label"><strong>${esc(r.lever)}</strong><span class="change">${esc(r.change)}</span></div>
        <div class="tornado-track" role="img" aria-label="${esc(r.lever)}: margin ${esc(fmtINR(r.margin_adverse))} to ${esc(fmtINR(r.margin_favourable))}">
          <div class="tornado-bar" style="left:${pct(num(r.margin_adverse))};width:calc(${pct(num(r.margin_favourable))} - ${pct(num(r.margin_adverse))})"></div>
          <div class="tornado-base" style="left:${pct(base)}" title="Today ${esc(fmtINR(base))}"></div>
        </div>
        <div class="tornado-vals"><span>${esc(fmtINR(r.margin_adverse))}</span><span>break-even alone: ${esc(r.breakeven_alone)}</span><span>${esc(fmtINR(r.margin_favourable))}</span></div>
      </div>`).join("") + `</div>` +
      (rb.margin_ci ? `<p class="ci-note">Night margin is <strong>${esc(fmtINR(rb.margin_ci.estimate))}/order</strong> ` +
        `(95% CI ${esc(fmtINR(rb.margin_ci.ci_low))} to ${esc(fmtINR(rb.margin_ci.ci_high))}, cluster bootstrap over store-nights). ` +
        `The whole interval is below zero, so the loss is not sampling noise. ${esc(rb.interpretation || "")}</p>` : "");
  } else $("#tornado-body").innerHTML = emptyState("Sensitivity analysis will appear once it is in data.json.");
  const stores = arr(rb.store_ranking);
  $("#store-table").innerHTML = stores.length
    ? `<table class="store-table"><thead><tr><th scope="col">Store</th><th scope="col">City</th><th scope="col">Orders / store-night</th><th scope="col">Margin / order</th><th scope="col">My call</th></tr></thead><tbody>` +
      stores.map(s => {
        const action = String(s.action || "");
        const [call, ...rest] = action.split(" — ");
        const sub = rest.join(" — ");
        return `<tr><td>${esc(s.store_id)}</td><td>${esc(s.city)}</td><td>${esc(fmtNum(s.orders_per_store_night, 2))}</td>
        <td class="${signClass(s.margin_per_order)}">${esc(fmtINR(s.margin_per_order))}</td>
        <td><span class="badge${action.startsWith("Shrink") ? " rose" : ""}" title="${esc(action)}">${esc(call)}</span>${sub ? `<span class="badge-sub">${esc(sub)}</span>` : ""}</td></tr>`;
      }).join("") +
      "</tbody></table>"
    : emptyState("Store ranking will appear once it is in data.json.");
  const pb = rb.playbook || {};
  const phases = arr(pb.phases);
  $("#playbook-body").innerHTML = phases.length
    ? `<div class="playbook">` + phases.map(p =>
        `<div class="playbook-phase"><h4>${esc(p.phase)}</h4><ul>` +
        arr(p.actions).map(a => `<li>${esc(a)}</li>`).join("") + `</ul>` +
        `<p><strong>Guardrails:</strong> ${esc(p.guardrails)}</p>` +
        `<p><strong>Stop rule:</strong> ${esc(p.kill_criteria)}</p></div>`).join("") + `</div>` +
      (pb.test_design ? `<p class="ci-note">Fee test: ${arr(pb.test_design.arms).map(esc).join(" · ")}. ` +
        `${esc(pb.test_design.randomisation)} Primary metric: ${esc(pb.test_design.primary_metric)} ` +
        `About ${esc(fmtInt(pb.test_design.users_per_arm_for_rs10_margin_user))} users per arm detects a ₹10 margin/user difference.</p>` : "")
    : emptyState("The 30–60–90 day plan will appear once it is in data.json.");
}

/* ---------------- bonus: forecast, halo, ask ---------------- */
function renderBonus() {
  const fc = arr(DATA.forecast);
  lineChart($("#chart-forecast"), {
    title: "Night orders: actual vs forecast", zeroBase: false, yTickCount: 7,
    aria: "Line chart of actual night orders against forecast with uncertainty band",
    empty: "Forecast will appear once forecast data is in data.json.",
    series: [
      { name: "Actual", color: C.deep, points: fc.map(f => ({ label: fmtDateShort(f.week_start), y: f.actual })) },
      { name: "Forecast", color: C.roseDark, dashed: true, points: fc.map(f => ({ label: fmtDateShort(f.week_start), y: f.forecast })) }
    ],
    band: fc.some(f => num(f.low) !== null && num(f.high) !== null)
      ? { name: "Forecast band", labels: fc.map(f => fmtDateShort(f.week_start)),
          low: fc.map(f => f.low), high: fc.map(f => f.high) } : null,
    table: { headers: ["Week starting", "Actual", "Forecast", "Band low", "Band high"],
      rows: fc.map(f => [fmtDate(f.week_start), fmtInt(f.actual), fmtInt(f.forecast), fmtInt(f.low), fmtInt(f.high)]) }
  });
  const halo = DATA.halo || {};
  const rows = arr(halo.rows);
  $("#halo-body").innerHTML =
    (halo.summary ? `<p style="margin-bottom:14px">${esc(halo.summary)}</p>` : "") +
    (rows.length
      ? `<div class="table-scroll halo-scroll"><table class="halo-table"><thead><tr><th scope="col">Metric</th><th scope="col">Free</th><th scope="col">Control</th><th scope="col">Difference</th><th scope="col">95% CI</th></tr></thead><tbody>` +
        rows.map(r => `<tr><td data-label="Metric">${esc(r.metric)}</td><td data-label="Free">${esc(fmtNum(r.free, 4))}</td><td data-label="Control">${esc(fmtNum(r.control, 4))}</td>
          <td data-label="Difference" class="${signClass(r.diff)}">${esc(fmtNum(r.diff, 4))}</td>
          <td data-label="95% CI">${num(r.ci_low) !== null && num(r.ci_high) !== null ? esc(fmtNum(r.ci_low, 4) + " to " + fmtNum(r.ci_high, 4)) : "—"}</td></tr>`).join("") +
        "</tbody></table></div>"
      : emptyState("Halo analysis will appear once it is in data.json."));
  renderPrediction();
}

function renderPrediction() {
  const P = DATA.prediction || {};
  const cities = arr(P.city_forecast), scen = arr(P.scenarios);
  const el = $("#prediction-body");
  if (!el) return;
  if (!cities.length || !scen.length) { el.innerHTML = emptyState("Prediction will appear once it is in data.json."); return; }
  const modelName = { trend_dow: "trend + day-of-week", naive_last_week: "last-week repeat",
    dow_mean_2wk: "2-week day-of-week mean", ensemble_trend_naive: "trend/naive ensemble" };
  el.innerHTML =
    (P.headline ? `<p class="ci-note" style="margin-bottom:14px"><strong>${esc(P.headline)}</strong></p>` : "") +
    `<div class="table-scroll"><table><thead><tr><th scope="col">City</th><th scope="col">Next 4 weeks night orders</th>` +
    `<th scope="col">80% range</th><th scope="col">Backtest error (weekly)</th><th scope="col">Margin/order if nothing changes</th></tr></thead><tbody>` +
    cities.map(c => `<tr><td><strong>${esc(c.city)}</strong><br><span class="change">${esc(modelName[c.chosen_model] || c.chosen_model)}</span></td>` +
      `<td>${esc(fmtInt(c.next_4wk_orders))}</td><td>${esc(fmtInt(c.next_4wk_low))}–${esc(fmtInt(c.next_4wk_high))}</td>` +
      `<td>${esc(fmtPct(c.backtest_weekly_mape_pct, 2))} <span class="change">(daily ${esc(fmtPct(c.backtest_daily_mape_pct, 1))})</span></td>` +
      `<td class="${signClass(c.do_nothing_margin_per_order)}">${esc(fmtINR(c.do_nothing_margin_per_order))}</td></tr>`).join("") +
    `</tbody></table></div>` +
    `<div class="table-scroll" style="margin-top:16px"><table><thead><tr><th scope="col">Decision for next 4 weeks</th>` +
    `<th scope="col">Orders</th><th scope="col">Predicted margin/order</th><th scope="col">Range</th>` +
    `<th scope="col">Total contribution</th><th scope="col">Orders/store-night</th></tr></thead><tbody>` +
    scen.map(x => `<tr><td><strong>${esc(x.scenario)}</strong><br><span class="change">${esc(x.assumption)}</span></td>` +
      `<td>${esc(fmtInt(x.orders_4wk))}</td>` +
      `<td class="${signClass(x.margin_per_order)}"><strong>${esc(fmtINR(x.margin_per_order))}</strong></td>` +
      `<td>${esc(fmtINR(x.margin_range_low))} to ${esc(fmtINR(x.margin_range_high))}</td>` +
      `<td class="${signClass(x.total_contribution_4wk)}">${esc(fmtINR(x.total_contribution_4wk))}</td>` +
      `<td>${esc(fmtNum(x.orders_per_store_night, 1))} (${esc(fmtInt(x.active_night_stores))} stores)</td></tr>`).join("") +
    `</tbody></table></div>` +
    (P.method ? `<p class="ci-note">${esc(P.method)}</p>` : "");
}

/* Rule-based ask-the-data: answers only from metrics present in DATA.
   Each rule returns {text, src} or null; unknown questions get an
   honest list of what can be answered. No number is ever invented. */
function askData(raw) {
  const q = " " + String(raw || "").toLowerCase().replace(/[^a-z0-9% ]/g, " ") + " ";
  const k = DATA.kpis || {}, exp = DATA.experiment || {};
  const groups = arr(exp.groups), free = groupRow(groups, "free"), control = groupRow(groups, "control");
  const has = (...vals) => vals.every(v => num(v) !== null);
  const cityMatch = arr(DATA.city).find(c => c.city && q.includes(String(c.city).toLowerCase()));
  const bandMatch = arr(DATA.hour_band).find(b => b.band && q.includes(String(b.band).toLowerCase()));
  const rules = [
    [/which city.*(lose|loss|worst|negative|margin)|worst city|most negative/, () => {
      const cs = arr(DATA.city).filter(c => num(c.night_margin_per_order) !== null);
      if (!cs.length) return null;
      const worst = cs.reduce((a, b) => num(a.night_margin_per_order) < num(b.night_margin_per_order) ? a : b);
      const best = cs.reduce((a, b) => num(a.night_margin_per_order) > num(b.night_margin_per_order) ? a : b);
      return { text: `${worst.city} has the weakest night economics at ${fmtINR(worst.night_margin_per_order)} contribution margin per night order. The strongest is ${best.city} at ${fmtINR(best.night_margin_per_order)}.`,
        src: "City table, since launch" };
    }],
    [/best city|highest.*(gmv|revenue|sales)|city.*(gmv|rank)/, () => {
      const cs = arr(DATA.city).filter(c => num(c.net_gmv) !== null).sort((a, b) => num(b.net_gmv) - num(a.net_gmv));
      if (!cs.length) return null;
      return { text: "Net GMV since launch, ranked: " + cs.map(c => `${c.city} ${fmtINR(c.net_gmv, { compact: true })}`).join(" · ") + ".",
        src: "City table, since launch" };
    }],
    [/experiment|free delivery|lift|control/, () => {
      if (!has(exp.lift_pct)) return null;
      const lo = num(exp.ci_low_pct) ?? num(exp.lift_ci_low_pct), hi = num(exp.ci_high_pct) ?? num(exp.lift_ci_high_pct);
      return { text: `Free delivery lifted night orders per assigned user by ${fmtSignedPct(exp.lift_pct)}` +
        (lo !== null && hi !== null ? ` (95% CI ${fmtSignedPct(lo)} to ${fmtSignedPct(hi)}` : "") +
        (has(exp.p_value) ? `, p = ${num(exp.p_value) < 0.001 ? "<0.001" : num(exp.p_value).toFixed(3)}` : "") +
        (lo !== null && hi !== null ? ")" : "") +
        `. That is ${fmtNum(free.night_orders_per_user, 3)} orders/user free vs ${fmtNum(control.night_orders_per_user, 3)} control` +
        (has(free.margin_per_user, control.margin_per_user)
          ? `, while margin per assigned user was ${fmtINR(free.margin_per_user)} free vs ${fmtINR(control.margin_per_user)} control.` : "."),
        src: "Experiment readout, since launch" };
    }],
    [/margin|profit|lose|loss|earn/, () => {
      if (!has(k.night_margin_per_order)) return null;
      return { text: `A night order contributes ${fmtINR(k.night_margin_per_order)} on average since launch, versus ${fmtINR(k.day_margin_per_order)} for a day order. The Unit economics tab shows the waterfall and what fee, basket or volume would change it.`,
        src: "Headline KPIs, since launch" };
    }],
    [/aov|average order|basket/, () => has(k.night_aov)
      ? { text: `Night AOV is ${fmtINR(k.night_aov)} versus ${fmtINR(k.day_aov)} in the day.`, src: "Headline KPIs, since launch" } : null],
    [/share|how many.*night|night orders/, () => has(k.night_orders)
      ? { text: `There were ${fmtInt(k.night_orders)} night orders since launch${has(k.night_share_pct) ? `, ${fmtPct(k.night_share_pct)} of all orders` : ""} (day: ${fmtInt(k.day_orders)}).`,
          src: "Headline KPIs, since launch" } : null],
    [/on.?time|late|promise|delivery time/, () => has(k.night_ontime_pct)
      ? { text: `Night on-time is ${fmtPct(k.night_ontime_pct)} versus ${fmtPct(k.day_ontime_pct)} for day orders.`, src: "Headline KPIs, since launch" } : null],
    [/refund/, () => has(k.night_refund_rate_pct)
      ? { text: `Refund rate is ${fmtPct(k.night_refund_rate_pct, 2)} of GMV at night versus ${fmtPct(k.day_refund_rate_pct, 2)} in the day.`, src: "Headline KPIs, since launch" } : null],
    [/repeat|loyal|come back|again/, () => has(k.night_repeat_rate_pct)
      ? { text: `${fmtPct(k.night_repeat_rate_pct)} of customers with a night order since launch placed two or more night orders.`, src: "Headline KPIs, since launch" } : null],
    [/gmv|revenue|sales total/, () => has(k.net_gmv_total)
      ? { text: `Net GMV (after refunds) since launch is ${fmtINR(k.net_gmv_total, { compact: true })} (${fmtINR(k.net_gmv_total, { decimals: 0 })}).`, src: "Headline KPIs, since launch" } : null],
    [/hour|peak|busiest|when/, () => {
      const bs = arr(DATA.hour_band).filter(b => num(b.orders) !== null);
      if (!bs.length) return null;
      const peak = bs.reduce((a, b) => num(a.orders) > num(b.orders) ? a : b);
      const bestMargin = arr(DATA.hour_band).filter(b => num(b.margin_per_order) !== null)
        .reduce((a, b) => (!a || num(b.margin_per_order) > num(a.margin_per_order)) ? b : a, null);
      return { text: `The busiest band is ${peak.band} with ${fmtInt(peak.orders)} orders (AOV ${fmtINR(peak.aov)}, margin ${fmtINR(peak.margin_per_order)}/order)` +
        (bestMargin ? `. The best margin per order is in ${bestMargin.band} at ${fmtINR(bestMargin.margin_per_order)}.` : "."),
        src: "Hour-band table" };
    }],
    [/scenario|next month|next 4 weeks|predicted margin|fee of 25|25 fee|what happens if/, () => {
      const P = DATA.prediction || {}; const scen = arr(P.scenarios);
      if (!scen.length) return null;
      return { text: "Predicted margin per night order for the next 4 weeks: " +
        scen.map(x => `${x.scenario.split(" (")[0]} ${fmtINR(x.margin_per_order)} (range ${fmtINR(x.margin_range_low)} to ${fmtINR(x.margin_range_high)})`).join(" \u00b7 ") +
        ". City forecasts and assumptions are in the Bonus tab prediction panel.",
        src: "Prediction, Bonus tab" };
    }],
    [/forecast|next week|future|predict/, () => {
      const fc = arr(DATA.forecast).filter(f => num(f.forecast) !== null);
      if (!fc.length) return null;
      return { text: "Forecast night orders by week: " + fc.map(f =>
          `${fmtDate(f.week_start)}: ${fmtInt(f.forecast)}` +
          (has(f.low, f.high) ? ` (${fmtInt(f.low)}\u2013${fmtInt(f.high)})` : "")).join(" \u00b7 ") +
        ". Bands are 80% intervals; the model was chosen by backtest MAPE.",
        src: "Forecast, Bonus tab" };
    }],
    [/halo|daytime effect|spillover/, () => {
      const rows = arr((DATA.halo || {}).rows);
      const did = rows[rows.length - 1];
      if (!did) return null;
      return { text: `Difference-in-differences daytime halo is ${fmtNum(did.diff, 4)} extra day orders per assigned user (95% CI ${fmtNum(did.ci_low, 4)} to ${fmtNum(did.ci_high, 4)}, p = ${num(did.p_value).toFixed(3)}) \u2014 directionally positive, not statistically significant, so no proven halo subsidises night losses.`,
        src: "Halo analysis, Bonus tab" };
    }],
    [/data quality|duplicate|utc|dirty|clean|test order/, () => {
      const dq = arr(DATA.dq);
      if (!dq.length) return null;
      const top = dq.slice().sort((a, b) => num(b.rows) - num(a.rows)).slice(0, 4);
      return { text: "Biggest issues fixed before analysis: " +
        top.map(d => `${String(d.issue).split(" (")[0]} (${fmtInt(d.rows)} rows)`).join("; ") +
        ". Full ledger with fixes is on the Data quality tab.",
        src: "Data-quality log" };
    }],
    [/sensitivity|tornado|which lever|what moves|robust|confidence interval|store ranking|which store|shrink|playbook|30.60.90|plan/, () => {
      const rb = DATA.robustness || {};
      if (!arr(rb.tornado).length) return null;
      const top = rb.tornado[0];
      const shrink = arr(rb.store_ranking).filter(x => String(x.action).startsWith("Shrink"));
      return { text: `The biggest lever is ${top.lever.toLowerCase()} (${top.change}): margin moves ${fmtINR(top.margin_adverse)} to ${fmtINR(top.margin_favourable)} per order, still below zero. ` +
        `Night margin 95% CI is ${fmtINR(rb.margin_ci.ci_low)} to ${fmtINR(rb.margin_ci.ci_high)}. ` +
        `${shrink.length} stores are shrink-first (${shrink.map(x => x.store_id).join(", ")}). ` +
        `My 30-60-90 plan is on the Unit economics tab.`,
        src: "Robustness analysis, Unit economics tab" };
    }],
    [/decision|recommend|should we|keep|shut|close/, () => {
      const decision = (DATA.meta || {}).decision || (DATA.meta || {}).decision_headline;
      return decision ? { text: String(decision), src: "Decision headline" } : null;
    }]
  ];
  if (cityMatch) return { text: `${cityMatch.city}: ${fmtInt(cityMatch.night_orders)} night orders of ${fmtInt(cityMatch.orders)} total, net GMV ${fmtINR(cityMatch.net_gmv, { compact: true })}, night AOV ${fmtINR(cityMatch.night_aov)}, night margin ${fmtINR(cityMatch.night_margin_per_order)}/order (day ${fmtINR(cityMatch.day_margin_per_order)}), night on-time ${fmtPct(cityMatch.ontime_night_pct)}, night refund rate ${fmtPct(cityMatch.refund_night_pct, 2)}.`,
    src: "City table, since launch" };
  if (bandMatch) return { text: `${bandMatch.band}: ${fmtInt(bandMatch.orders)} orders, GMV ${fmtINR(bandMatch.gmv, { compact: true })}, AOV ${fmtINR(bandMatch.aov)}, margin ${fmtINR(bandMatch.margin_per_order)}/order, on-time ${fmtPct(bandMatch.ontime_pct)}.`,
    src: "Hour-band table" };
  for (const [pattern, fn] of rules) {
    if (pattern.test(q)) {
      const out = fn();
      if (out) return out;
      return { text: "That metric is not in data.json yet, so I will not guess. It will answer here as soon as the data lands.", src: "Ask the data" };
    }
  }
  return { text: "I can only answer from the metrics in data.json. Try asking about night margin, AOV, on-time, refunds, repeat rate, the free-delivery lift, a city by name, the busiest hour band, the forecast, or data quality.",
    src: "Ask the data" };
}
function initAsk() {
  const suggestions = [
    "Which city loses most per night order?",
    "Did free delivery work?",
    "What is the night margin per order?",
    "How many night orders since launch?",
    "What is the busiest hour band?",
    "What does the forecast say?",
    "What happens if we charge a 25 fee?"
  ];
  $("#ask-chips").innerHTML = suggestions.map(s =>
    `<button type="button" class="chip">${esc(s)}</button>`).join("");
  const answer = q => {
    const out = askData(q);
    $("#ask-answer").innerHTML = esc(out.text) + `<span class="src">Source: ${esc(out.src)} · data.json</span>`;
  };
  $$("#ask-chips .chip").forEach(chip => chip.addEventListener("click", () => {
    $("#ask-input").value = chip.textContent; answer(chip.textContent);
  }));
  $("#ask-form").addEventListener("submit", e => {
    e.preventDefault();
    const q = $("#ask-input").value.trim();
    if (q) answer(q);
  });
}

/* ---------------- boot ---------------- */
function renderAll() {
  renderHero();
  renderHeadlineKpis();
  initFilters();
  renderOverview(ALL_SEL);
  waterfall($("#chart-waterfall-night"), (DATA.margin_waterfall || {}).night, "Waterfall of contribution margin per night order");
  waterfall($("#chart-waterfall-day"), (DATA.margin_waterfall || {}).day, "Waterfall of contribution margin per day order");
  renderSimulator();
  renderRobustness();
  renderExperiment();
  renderDq();
  renderAnswers();
  renderBonus();
  renderDefinitions();
}
initTabs();
initAsk();
let resizeTimer = null, lastChartW = window.innerWidth;
window.addEventListener("resize", () => {
  if (Math.abs(window.innerWidth - lastChartW) < 24) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    lastChartW = window.innerWidth;
    if (!Object.keys(DATA).length) return;
    renderOverview(currentSel());
    waterfall($("#chart-waterfall-night"), (DATA.margin_waterfall || {}).night, "Waterfall of contribution margin per night order");
    waterfall($("#chart-waterfall-day"), (DATA.margin_waterfall || {}).day, "Waterfall of contribution margin per day order");
    renderExperiment();
    renderBonus();
  }, 250);
});
fetch("data.json", { cache: "no-store" })
  .then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
  .then(json => { DATA = json || {}; renderAll(); })
  .catch(() => {
    DATA = {};
    renderAll();
    $("#hero-meta").textContent = "data.json is not in this folder yet — the dashboard shell is ready and every section below will fill in when the coordinator generates it. (If you opened this as a file, serve the folder over HTTP so the browser can fetch data.json.)";
  });
