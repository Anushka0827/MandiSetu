/* MANDISETU front end. Plain JS, no build step. All dynamic text uses textContent (no innerHTML). */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const fmt = (n) => Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 });
  const safeGet = (k, d) => { try { return localStorage.getItem(k) || d; } catch { return d; } };
  const safeSet = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage blocked */ } };

  const state = { lang: safeGet("ms_lang", "en"), crop: "onion", meta: null, pricesSummary: null, last: null, shown: 6, speaking: false };
  if (!window.I18N[state.lang]) state.lang = "en";

  const t = (key, vars = {}) => {
    const base = window.I18N[state.lang][key] ?? window.I18N.en[key] ?? key;
    return base.replace(/\{(\w+)\}/g, (_, k) => (vars[k] !== undefined ? vars[k] : ""));
  };

  function el(tag, props = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid) node.append(kid.nodeType ? kid : document.createTextNode(kid));
    return node;
  }

  async function api(path, body) {
    const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : t("err_generic"));
    return data;
  }

  const cropName = (slug) => state.meta.commodities.find((c) => c.slug === slug)?.name[state.lang] ?? slug;
  const pill = (cls, text) => el("span", { class: `pill ${cls}`, text });

  /* ---------- static text / language ---------- */
  function applyLang() {
    if ("speechSynthesis" in window) { window.speechSynthesis.cancel(); state.speaking = false; }
    document.documentElement.lang = state.lang;
    $$("[data-i18n]").forEach((n) => { n.textContent = t(n.dataset.i18n); });
    $("#lang").value = state.lang;
    if (state.meta) { renderChips(); fillSelects(); renderMode(); renderMembers(); }
    if (state.last) renderResults(state.last.cmp, state.last.adv);
  }

  function renderMode(mode) {
    const m = mode || state.last?.cmp.mode || (state.meta?.live_data_configured ? "live" : "sample");
    const p = $("#mode-pill");
    p.className = `pill ${m === "live" ? "pill-live" : "pill-sample"}`;
    p.textContent = m === "live" ? t("mode_live") : t("mode_sample");
  }

  function renderChips() {
    const box = $("#chips");
    box.replaceChildren(...state.meta.commodities.map((c) => {
      const s = state.pricesSummary?.[c.slug];
      const priceEl = s?.available
        ? el("span", { class: "chip-price", text: `₹${fmt(s.modal_price)}/qtl` })
        : el("span", { class: "chip-meta", text: t("price_unavail") });
      const metaEl = s?.available
        ? el("span", { class: "chip-meta", text: `${s.market} (${s.district}) · ${s.arrival_date} · ${s.verified ? t("verified") : t("sample")}` })
        : null;
      return el("button", {
        type: "button", class: "chip", "aria-pressed": String(c.slug === state.crop),
        onclick: () => { state.crop = c.slug; renderChips(); }
      }, el("span", { class: "chip-name", text: c.name[state.lang] }), priceEl, metaEl);
    }));
  }

  function fillSelects() {
    const keep = (sel) => sel.value;
    const origin = $("#origin"), pOrigin = $("#pool-origin"), pMarket = $("#pool-market");
    const [o1, o2, o3] = [keep(origin), keep(pOrigin), keep(pMarket)];
    const opts = (list) => list.map((x) => el("option", { value: x.id, text: `${x.name}, ${x.state}` }));
    origin.replaceChildren(...opts(state.meta.origins));
    pOrigin.replaceChildren(...opts(state.meta.origins));
    pMarket.replaceChildren(...opts(state.meta.markets));
    origin.value = o1 || "niphad"; pOrigin.value = o2 || "niphad"; pMarket.value = o3 || "vashi";
  }

  /* ---------- tabs ---------- */
  function initTabs() {
    const tabs = $$('[role="tab"]');
    const select = (tab) => {
      tabs.forEach((x) => {
        const on = x === tab;
        x.setAttribute("aria-selected", String(on));
        x.tabIndex = on ? 0 : -1;
        $("#" + x.getAttribute("aria-controls")).hidden = !on;
      });
      if (tab.id === "t-orders") { loadBuyers(); loadOrders(); }
    };
    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => select(tab));
      tab.addEventListener("keydown", (e) => {
        const next = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (!next) return;
        const target = tabs[(i + next + tabs.length) % tabs.length];
        target.focus(); select(target);
      });
    });
    window.selectTab = (id) => select($("#" + id));
  }

  /* ---------- compare ---------- */
  function bar(b) {
    const gross = b.gross || 1;
    const seg = (cls, value) => { const s = el("span", { class: cls }); s.style.width = `${Math.max(0, (value / gross) * 100).toFixed(2)}%`; return s; };
    const net = gross - b.commission - b.market_fee - b.hamali - b.transport - b.shrinkage - b.payment_delay;
    return el("div", { class: "bar", role: "img", "aria-label": `${t("l_keep")} ${fmt(net)}, ${t("l_transport")} ${fmt(b.transport)}` },
      seg("seg-net", net), seg("seg-transport", b.transport),
      seg("seg-fees", b.commission + b.market_fee + b.hamali), seg("seg-loss", b.shrinkage + b.payment_delay));
  }

  function breakdownTable(opt) {
    const b = opt.breakdown;
    const rows = ["gross", "commission", "market_fee", "hamali", "transport", "shrinkage", "payment_delay"].map((k) =>
      el("tr", {}, el("td", { text: t("b_" + k) }), el("td", { class: "num", text: (k === "gross" ? "" : "- ") + fmt(b[k]) })));
    rows.push(el("tr", {}, el("th", { scope: "row", text: t("b_net") }), el("th", { class: "num", text: fmt(opt.net_per_qtl.base) })));
    return el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: t("item") }), el("th", { class: "num", text: t("per_q") }))), el("tbody", {}, rows));
  }

  function optionCard(opt, cmp) {
    const p = opt.price;
    const trap = opt.rank === 1 && opt.headline_rank !== 1
      ? el("p", { class: "trap", text: t("trap", { h: opt.headline_rank, r: opt.rank }) })
      : opt.rank > 1 ? el("p", { class: "hint", text: t("gap", { g: fmt(opt.net_gap_vs_best) }) }) : null;
    return el("article", { class: `card opt-card${opt.rank === 1 ? " best" : ""}` },
      el("div", { class: "opt-head" },
        el("h3", {}, el("span", { class: "rank", text: String(opt.rank) }), `${opt.market}, ${opt.state}`),
        el("div", { class: "net" }, `₹${fmt(opt.net_per_qtl.base)} `, el("small", { text: t("net_keep") }))),
      el("div", { class: "meta" },
        p.verified ? pill("pill-live", "✔ " + t("verified")) : pill("pill-sample", t("sample")),
        pill("pill-est", t("estimate")),
        pill(opt.confidence === "low" ? "pill-warn" : "pill-est", `${t("conf")}: ${t("c_" + opt.confidence)}`)),
      bar(opt.breakdown),
      el("div", { class: "legend" },
        el("span", {}, el("i", { class: "seg-net" }), t("l_keep")), el("span", {}, el("i", { class: "seg-transport" }), t("l_transport")),
        el("span", {}, el("i", { class: "seg-fees" }), t("l_fees")), el("span", {}, el("i", { class: "seg-loss" }), t("l_loss"))),
      el("p", { class: "hint" },
        `${t("reported")}: ₹${fmt(p.modal)} (${t("range")} ₹${fmt(p.min)}–₹${fmt(p.max)}) · ${p.unit} · ${t("grade")} ${p.grade} · ${t("date")} ${p.arrival_date} · ${fmt(opt.distance_km)} ${t("km")} · ${t("vehicle")}: ${opt.transport.vehicle} ×${opt.transport.trips} (${fmt(opt.transport.fill_pct)}% ${t("fill")})`),
      trap,
      el("p", { class: "hint", text: `${t("total_keep")}: ₹${fmt(opt.net_total_base)}` }),
      el("details", { class: "bd" }, el("summary", { text: t("breakdown") }), breakdownTable(opt)),
      el("div", { class: "row" }, el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("create_order"),
        onclick: () => createOrder({ market_id: opt.market_id, expected: opt.net_per_qtl.base }) })));
  }

  function adviceCard(adv) {
    if (!adv) return null;
    const a = adv.advice;
    const isAi = adv.source === "gemini";
    const speakText = [a.headline, a.summary, ...a.options.map((o) => `${o.market}. ${o.why} ${o.caution}`)].join(". ");
    return el("section", { class: "card advice", "aria-labelledby": "adv-h" },
      el("div", { class: "meta" }, pill(isAi ? "pill-ai" : "pill-est", "✦ " + (isAi ? t("ai") : t("estimate"))), el("span", { class: "hint", text: adv.label })),
      el("h3", { id: "adv-h", text: a.headline }),
      el("p", { text: a.summary }),
      ...a.options.map((o) => el("div", { class: "opt" }, el("b", { text: o.market }), el("div", { text: `${t("why")}: ${o.why}` }), el("div", { class: "caution", text: `${t("caution")}: ${o.caution}` }))),
      a.check_before_selling?.length ? el("div", {}, el("b", { text: t("checks") }), el("ul", {}, a.check_before_selling.map((c) => el("li", { text: c })))) : null,
      adv.note ? el("p", { class: "hint", text: adv.note }) : null,
      el("div", { class: "row" }, el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("listen"), onclick: () => speak(speakText) })),
      el("p", { class: "hint", text: t("disclaimer") }));
  }

  function verdictCard(best) {
    const srcLabel = best.price.verified ? t("verified") : t("sample");
    return el("section", { class: "card verdict", "aria-labelledby": "verdict-h" },
      el("span", { class: "pill pill-live", text: t("verdict_badge") }),
      el("h3", { id: "verdict-h", text: t("verdict_may_offer", { m: best.market }) }),
      el("ul", {},
        el("li", { text: t("verdict_r1", { t: fmt(best.breakdown.transport) }) }),
        el("li", { text: t("verdict_r2", { n: fmt(best.net_per_qtl.base) }) }),
        el("li", { text: t("verdict_r3", { p: fmt(best.price.modal), s: srcLabel }) })),
      el("p", { class: "hint", text: t("verdict_cond") }));
  }

  function netComparisonChart(cmp) {
    const maxNet = Math.max(...cmp.options.map((o) => o.net_per_qtl.base), 1);
    return el("section", { class: "card chart-card", "aria-label": t("chart_net_title") },
      el("h3", { text: t("chart_net_title") }),
      el("div", { class: "bar-chart" }, cmp.options.slice(0, 6).map((o, idx) => {
        const pct = Math.max(4, Math.round((o.net_per_qtl.base / maxNet) * 100));
        return el("div", { class: "bc-row" },
          el("span", { text: `#${o.rank} ${o.market}` }),
          el("div", { class: "bc-track", role: "img", "aria-label": `${o.market}: ₹${fmt(o.net_per_qtl.base)}/qtl` },
            el("div", { class: `bc-fill ${idx === 0 ? "is-best" : ""}`, style: `width:${pct}%` })),
          el("span", { class: "bc-val", text: `₹${fmt(o.net_per_qtl.base)}` }));
      })));
  }

  function renderResults(cmp, adv) {
    const box = $("#results");
    if (!cmp.options.length) { box.replaceChildren(el("p", { class: "card", text: t("err_generic") })); return; }
    renderMode(cmp.mode);
    const best = cmp.options[0];
    const a = cmp.assumptions;
    const strip = el("div", { class: "summary-strip" },
      el("div", { class: "stat" }, el("b", { text: `₹${fmt(best.net_per_qtl.base)}` }), el("span", { text: `${t("best")}: ${best.market}` })),
      el("div", { class: "stat" }, el("b", { text: String(cmp.options.length) }), el("span", { text: `${cropName(cmp.commodity)} · ${fmt(cmp.quantity_qtl)} q` })),
      el("div", { class: "stat" }, el("b", { text: `₹${fmt(best.net_total_base)}` }), el("span", { text: t("total_keep") })));
    const shown = cmp.options.slice(0, state.shown);
    const more = cmp.options.length > state.shown
      ? el("button", { type: "button", class: "btn btn-ghost", text: `+${cmp.options.length - state.shown}`, onclick: () => { state.shown = 99; renderResults(cmp, adv); } }) : null;
    const assume = el("details", { class: "card" }, el("summary", { class: "assume", text: t("assumptions") }),
      el("p", { class: "hint", text: `${t("a_comm")}: ${a.commission_pct} · ${t("b_market_fee")}: ${a.market_fee_pct}% · ${t("b_hamali")}: ₹${a.hamali_per_qtl}/q · ${t("a_delay")}: ${a.payment_delay_days} · ${t("b_shrinkage")}: ${a.shrink_pct_per_24h}%/24h · ×${a.transport_rate_multiplier}` }),
      cmp.skipped_markets_without_location ? el("p", { class: "hint", text: t("skipped", { n: cmp.skipped_markets_without_location }) }) : null);
    box.replaceChildren(strip, verdictCard(best), netComparisonChart(cmp), adviceCard(adv) ?? el("p", { class: "hint", text: t("loading") }), ...shown.map((o) => optionCard(o, cmp)), more, assume);
  }

  async function onCompare(e) {
    e.preventDefault();
    const err = $("#form-error"); err.textContent = "";
    const qty = parseFloat($("#qty").value);
    if (!(qty > 0 && qty <= 5000)) { err.textContent = t("qty") + " (1–5000)"; $("#qty").focus(); return; }
    const num = (id) => { const v = parseFloat($(id).value); return Number.isFinite(v) ? v : undefined; };
    const assumptions = { commission_pct: num("#a-comm"), payment_delay_days: num("#a-delay"), transport_rate_multiplier: num("#a-truck") };
    Object.keys(assumptions).forEach((k) => assumptions[k] === undefined && delete assumptions[k]);
    const body = { commodity: state.crop, quantity_qtl: qty, origin_id: $("#origin").value, language: state.lang, ...(Object.keys(assumptions).length ? { assumptions } : {}) };
    const btn = $('#form button[type="submit"]'); btn.disabled = true; btn.textContent = t("loading");
    state.shown = 6;
    try {
      const advP = api("/api/advice", body).catch(() => null);
      const cmp = await api("/api/compare", body);
      state.last = { cmp, adv: null, body };
      renderResults(cmp, null);
      state.last.adv = await advP;
      renderResults(cmp, state.last.adv);
    } catch (ex) { err.textContent = ex.message; }
    finally { btn.disabled = false; btn.textContent = t("go"); }
  }

  /* ---------- voice ---------- */
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  function initVoice() {
    const mic = $("#mic"), note = $("#mic-note");
    if (!SR) return;
    mic.hidden = false;
    mic.addEventListener("click", () => {
      const rec = new SR();
      rec.lang = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" }[state.lang];
      rec.maxAlternatives = 3;
      note.textContent = t("mic_listening");
      rec.onresult = (ev) => {
        const heard = Array.from(ev.results[0]).map((r) => r.transcript.toLowerCase());
        note.textContent = t("mic_heard", { t: heard[0] });
        const hit = state.meta.commodities.find((c) => c.aliases.some((al) => heard.some((h) => h.includes(al.toLowerCase()))));
        if (hit) { state.crop = hit.slug; renderChips(); } else note.textContent = t("mic_none");
      };
      rec.onerror = () => { note.textContent = t("mic_none"); };
      rec.start();
    });
  }
  function speak(text) {
    if (!("speechSynthesis" in window)) return;
    if (speechSynthesis.speaking) { speechSynthesis.cancel(); state.speaking = false; return; }
    const u = new SpeechSynthesisUtterance(text);
    const locale = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" }[state.lang] || "en-IN";
    u.lang = locale;
    const voices = speechSynthesis.getVoices();
    const prefix = locale.split("-")[0];
    const match = voices.find((v) => v.lang.toLowerCase() === locale.toLowerCase())
      || voices.find((v) => v.lang.toLowerCase().startsWith(prefix))
      || (state.lang === "mr" ? voices.find((v) => v.lang.toLowerCase().startsWith("hi")) : null);
    if (match) u.voice = match;
    state.speaking = true;
    u.onend = u.onerror = () => { state.speaking = false; };
    speechSynthesis.speak(u);
  }

  /* ---------- pooling ---------- */
  const members = [{ name: "Ravi", qty: 10, grade: "A" }, { name: "Sita", qty: 25, grade: "B" }, { name: "Mohan", qty: 40, grade: "A" }];
  function renderMembers() {
    $("#members").replaceChildren(...members.map((m, i) => el("div", { class: "member" },
      el("label", { class: "field" }, el("span", { text: t("member_name") }), el("input", { value: m.name, maxlength: "40", oninput: (e) => { m.name = e.target.value; } })),
      el("label", { class: "field" }, el("span", { text: t("member_qty") }), el("input", { type: "number", min: "1", max: "2000", value: m.qty, oninput: (e) => { m.qty = parseFloat(e.target.value); } })),
      el("label", { class: "field" }, el("span", { text: t("member_grade") }),
        el("select", { onchange: (e) => { m.grade = e.target.value; } }, ["A", "B", "C"].map((g) => el("option", { value: g, text: g, selected: g === m.grade })))),
      el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("remove"), disabled: members.length < 2, onclick: () => { members.splice(i, 1); renderMembers(); } }))));
  }

  async function runPool() {
    const err = $("#pool-error"); err.textContent = "";
    const clean = members.filter((m) => m.name.trim() && m.qty > 0).map((m) => ({ name: m.name.trim(), quantity_qtl: m.qty, grade: m.grade }));
    if (!clean.length) { err.textContent = t("member_qty"); return; }
    try {
      const out = await api("/api/pool", { commodity: state.crop, market_id: $("#pool-market").value, origin_id: $("#pool-origin").value, members: clean });
      const rows = out.members.map((m) => el("tr", {},
        el("td", { text: `${m.name} (${m.grade})` }), el("td", { class: "num", text: fmt(m.quantity_qtl) }),
        el("td", { class: "num", text: `₹${fmt(m.solo_net_per_qtl)}` }), el("td", { class: "num", text: `₹${fmt(m.pooled_net_per_qtl)}` }),
        el("td", { class: "num good", text: `+₹${fmt(m.extra_total_if_pooled)}` })));
      $("#pool-out").replaceChildren(el("div", { class: "card" },
        el("div", { class: "meta" }, out.price_verified ? pill("pill-live", "✔ " + t("verified")) : pill("pill-sample", t("sample")), pill("pill-est", t("estimate"))),
        el("h3", { text: `${out.origin} → ${out.market} · ${fmt(out.distance_km)} ${t("km")}` }),
        el("p", { class: "net", text: `+₹${fmt(out.pool_extra_total)}` }), el("p", { class: "hint", text: t("pool_extra") }),
        el("p", { text: `${t("pool_vehicle")}: ${out.pooled_transport.vehicle} ×${out.pooled_transport.trips} (${fmt(out.pooled_transport.fill_pct)}% ${t("fill")}) · ₹${fmt(out.pooled_transport.per_qtl)}/q · ${t("pool_fill")}: ${fmt(out.quintals_needed_to_fill_next_truck)}` }),
        el("table", {}, el("thead", {}, el("tr", {}, el("th", { text: t("member_name") }), el("th", { class: "num", text: t("member_qty") }),
          el("th", { class: "num", text: t("pool_alone") }), el("th", { class: "num", text: t("pool_together") }), el("th", { class: "num", text: "Δ" }))), el("tbody", {}, rows)),
        el("ul", { class: "hint" }, out.notes.map((n) => el("li", { text: n })))));
    } catch (ex) { err.textContent = ex.message; }
  }

  /* ---------- buyers & orders ---------- */
  async function loadBuyers() {
    const list = await api(`/api/buyers?commodity=${encodeURIComponent(state.crop)}`).catch(() => []);
    $("#buyers").replaceChildren(...list.map((b) => el("article", { class: "buyer card" },
      el("div", { class: "opt-head" }, el("h3", { text: b.name }), pill(b.verification_level === "demo-verified" ? "pill-sample" : "pill-warn", t(b.verification_level === "demo-verified" ? "demo_verified" : "incomplete"))),
      el("p", { class: "hint", text: `${b.type} · ${t("pay_days", { d: b.payment_terms_days })}` }),
      el("ul", { class: "checks" }, b.checks.map((c) => el("li", { text: `${c.ok ? "✔" : "✖"} ${c.label} (demo)` }))),
      el("div", { class: "row" }, el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("send_req"),
        onclick: () => createOrder({ market_id: b.market_id, buyer_id: b.id }) })))));
  }

  async function createOrder({ market_id, buyer_id, expected }) {
    const qty = parseFloat($("#qty").value) || 10;
    try {
      await api("/api/orders", { commodity: state.crop, quantity_qtl: qty, market_id, seller_type: "farmer", seller_name: "Farmer (demo)", ...(buyer_id ? { buyer_id } : {}), ...(expected ? { expected_net_per_qtl: expected } : {}) });
      window.selectTab("t-orders");
    } catch (ex) { alert(ex.message); }
  }

  const NEXT = {
    LISTED: [{ to: "OFFER_RECEIVED", actor: "buyer", price: true }],
    OFFER_RECEIVED: [{ to: "ACCEPTED", actor: "farmer" }, { to: "REJECTED", actor: "farmer" }],
    ACCEPTED: [{ to: "DISPATCHED", actor: "farmer" }],
    DISPATCHED: [{ to: "DELIVERED", actor: "buyer" }],
    DELIVERED: [{ to: "PAYMENT_RECEIVED", actor: "farmer" }],
  };

  async function advance(id, step, price) {
    try {
      await api(`/api/orders/${id}/advance`, { to: step.to, actor: step.actor, ...(step.price ? { agreed_price_per_qtl: price } : {}) });
      loadOrders();
    } catch (ex) { alert(ex.message); }
  }

  async function loadOrders() {
    const orders = await api("/api/orders").catch(() => []);
    $("#orders-empty").hidden = orders.length > 0;
    $("#orders").replaceChildren(...orders.map((o) => {
      const priceInput = el("input", { type: "number", min: "1", placeholder: t("offer_price"), "aria-label": t("offer_price") });
      const steps = (NEXT[o.state] || []).map((s) => el("button", { type: "button", class: "btn btn-ghost btn-small", text: `${t("next")}: ${t("st_" + s.to)} (${t("act_as")} ${s.actor})`,
        onclick: () => advance(o.id, s, parseFloat(priceInput.value)) }));
      return el("article", { class: "card" },
        el("div", { class: "opt-head" }, el("h3", { text: `${o.id} · ${cropName(o.commodity)} · ${fmt(o.quantity_qtl)} q` }), el("span", { class: "state", text: t("st_" + o.state) })),
        o.agreed_price_per_qtl ? el("p", { text: `₹${fmt(o.agreed_price_per_qtl)} / q` }) : null,
        el("ol", { class: "timeline" }, o.events.map((ev) => el("li", { text: `${t("st_" + ev.state)} · ${ev.actor} · ${ev.at.replace("T", " ").slice(0, 16)} UTC` }))),
        steps.length ? el("div", { class: "row" }, o.state === "LISTED" ? priceInput : null, steps) : null);
    }));
  }

  /* ---------- boot ---------- */
  async function boot() {
    [state.meta, state.pricesSummary] = await Promise.all([api("/api/meta"), api("/api/prices/summary").catch(() => ({}))]);
    initTabs(); initVoice();
    window.addEventListener("pagehide", () => { if ("speechSynthesis" in window) window.speechSynthesis.cancel(); });
    $("#lang").addEventListener("change", (e) => { state.lang = e.target.value; safeSet("ms_lang", state.lang); applyLang(); });
    $("#form").addEventListener("submit", onCompare);
    $("#add-member").addEventListener("click", () => { if (members.length < 25) { members.push({ name: "", qty: 10, grade: "A" }); renderMembers(); } });
    $("#run-pool").addEventListener("click", runPool);
    fillSelects(); applyLang();
  }
  boot().catch(() => { $("#form-error").textContent = t("err_generic"); });
})();
