/* MANDISETU landing page script: language switching & persistence across / and /app. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const safeGet = (k, d) => { try { return localStorage.getItem(k) || d; } catch { return d; } };
  const safeSet = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage blocked */ } };

  let lang = safeGet("ms_lang", "en");
  if (!window.I18N || !window.I18N[lang]) lang = "en";

  const t = (key) => (window.I18N[lang] && window.I18N[lang][key]) || (window.I18N.en && window.I18N.en[key]) || key;

  function applyLang() {
    document.documentElement.lang = lang;
    $$("[data-i18n]").forEach((node) => {
      node.textContent = t(node.dataset.i18n);
    });
    const sel = $("#lang");
    if (sel) sel.value = lang;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const sel = $("#lang");
    if (sel) {
      sel.addEventListener("change", (e) => {
        lang = e.target.value;
        safeSet("ms_lang", lang);
        applyLang();
      });
    }
    applyLang();
  });
})();
