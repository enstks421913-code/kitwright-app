/* Kitwright — landing.js: pricing toggle + Pro state on the landing page. */
(function () {
  'use strict';

  var billing = 'lifetime';
  var config = null;

  function $(id) { return document.getElementById(id); }
  function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }

  function renderPricing() {
    var prices = (config && config.prices) || { monthly: 9, lifetime: 19 };
    var checkout = (config && config.checkout) || {};
    var amount = $('price-amount');
    var unit = $('price-unit');
    var note = $('price-note');
    if (!amount || !unit || !note) { return; }
    // Once the config is loaded, only offer billing choices with a checkout link.
    if (config && !checkout[billing]) { billing = 'lifetime'; }
    if (billing === 'lifetime') {
      amount.textContent = '$' + prices.lifetime;
      unit.textContent = 'one time';
      note.textContent = 'Pay once. Yours forever — no subscription, no renewal.';
    } else {
      amount.textContent = '$' + prices.monthly;
      unit.textContent = 'per month';
      note.textContent = 'Cancel anytime. Pro stays on for the period you paid.';
    }
    each('.pricing__toggle button', function (btn) {
      var b = btn.getAttribute('data-billing');
      if (config) { btn.hidden = !checkout[b]; }
      btn.setAttribute('aria-pressed', b === billing ? 'true' : 'false');
    });
    var cta = $('pro-cta');
    if (cta) { cta.setAttribute('data-plan', billing); }
  }

  function markPro(state) {
    var cta = $('pro-cta');
    if (cta && !cta.classList.contains('is-pro')) {
      var a = document.createElement('a');
      a.className = 'btn btn--accent is-pro';
      a.href = '/app';
      a.textContent = 'Pro unlocked — open the builder →';
      cta.parentNode.replaceChild(a, cta);
    }
    var note = $('pro-status');
    if (note) {
      note.textContent = 'Pro is active on this browser' + (state && state.plan ? ' (' + state.plan + ')' : '') + '.';
      note.hidden = false;
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    each('.pricing__toggle button', function (btn) {
      btn.addEventListener('click', function () {
        billing = btn.getAttribute('data-billing') === 'monthly' ? 'monthly' : 'lifetime';
        renderPricing();
      });
    });
    renderPricing();
    if (window.KWUI) {
      window.KWUI.getConfig().then(function (cfg) { config = cfg; renderPricing(); }).catch(function () {});
      window.KWUI.checkPro().then(function (st) { if (st.pro) { markPro(st); } });
      window.addEventListener('kw:pro', function (ev) { markPro(ev.detail || { pro: true }); });
    }
  });
})();
