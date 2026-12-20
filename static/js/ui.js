/* Kitwright — ui.js
   Shared browser helpers: JSON API wrapper, Pro licence state, pricing /
   checkout modal, licence activation and toasts. Used by the landing page
   and the builder. Exposes window.KWUI. */
(function (root, doc) {
  'use strict';

  var KW = {};
  root.KWUI = KW;

  var configCache = null;
  var modal = { el: null, plan: 'lifetime', config: null, note: '', lastFocus: null };

  function q(sel, el) { return (el || doc).querySelector(sel); }
  function qa(sel, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(sel)); }

  /* ------------------------------------------------------------ HTTP */
  KW.fetchJSON = function (url, body) {
    var opts = { method: body === undefined ? 'GET' : 'POST', headers: { 'Accept': 'application/json' } };
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(url, opts).then(function (res) {
      var ct = res.headers.get('content-type') || '';
      if (ct.indexOf('application/json') >= 0) {
        return res.json().then(function (data) {
          if (!res.ok) {
            var e = new Error((data && (data.message || data.error)) || ('HTTP ' + res.status));
            e.code = data && data.error; e.status = res.status; e.data = data;
            throw e;
          }
          return data;
        });
      }
      if (!res.ok) { var err = new Error('HTTP ' + res.status); err.status = res.status; throw err; }
      return res;
    });
  };

  KW.getConfig = function (force) {
    if (configCache && !force) { return Promise.resolve(configCache); }
    return KW.fetchJSON('/api/config').then(function (cfg) { configCache = cfg; return cfg; });
  };

  /* ------------------------------------------------------------ licence state */
  KW.getToken = function () {
    try { return localStorage.getItem('kitwright:token') || ''; } catch (e) { return ''; }
  };
  KW.setToken = function (t) {
    try { if (t) { localStorage.setItem('kitwright:token', t); } else { localStorage.removeItem('kitwright:token'); } } catch (e) { /* private mode */ }
  };
  KW.checkPro = function () {
    var token = KW.getToken();
    if (!token) { return Promise.resolve({ pro: false, plan: null, token: '' }); }
    return KW.fetchJSON('/api/license/status', { token: token }).then(function (r) {
      return { pro: !!r.pro, plan: r.plan || null, token: token };
    }).catch(function () { return { pro: false, plan: null, token: token }; });
  };
  KW.dispatchPro = function (detail) {
    try {
      root.dispatchEvent(new CustomEvent('kw:pro', { detail: detail || { pro: true } }));
    } catch (e) { /* very old browsers */ }
  };
  KW.activateKey = function (key) {
    return KW.fetchJSON('/api/license/activate', { key: key }).then(function (r) {
      if (r && r.pro && r.token) {
        KW.setToken(r.token);
        KW.dispatchPro({ pro: true, plan: r.plan || null, token: r.token });
      }
      return r;
    });
  };

  /* ------------------------------------------------------------ toasts */
  KW.toast = function (message, kind) {
    var host = doc.getElementById('toasts');
    if (!host) {
      host = doc.createElement('div'); host.id = 'toasts'; host.className = 'toasts';
      doc.body.appendChild(host);
    }
    var el = doc.createElement('div');
    el.className = 'toast' + (kind ? ' is-' + kind : '');
    el.textContent = message;
    host.appendChild(el);
    setTimeout(function () { if (el.parentNode) { el.parentNode.removeChild(el); } }, 4600);
  };

  /* ------------------------------------------------------------ modal */
  function setMsg(id, text, cls) {
    var el = doc.getElementById(id);
    if (!el) { return; }
    el.textContent = text || '';
    el.className = 'modal__msg' + (cls ? ' ' + cls : '');
  }

  function modalApplyConfig(cfg) {
    if (!modal.el) { return; }
    var p = cfg.prices || { monthly: 9, lifetime: 19 };
    var lf = doc.getElementById('kw-price-lifetime');
    var mo = doc.getElementById('kw-price-monthly');
    if (lf) { lf.innerHTML = '$' + p.lifetime + '<small> once</small>'; }
    if (mo) { mo.innerHTML = '$' + p.monthly + '<small> / month</small>'; }
    var demoRow = doc.getElementById('kw-demo-row');
    if (demoRow) { demoRow.hidden = !(cfg.dev_mode && cfg.demo_license_key); }
  }

  function modalSync() {
    if (!modal.el) { return; }
    var cfg = modal.config || {};
    var co = cfg.checkout || {};
    var opts = qa('.plan-opt', modal.el);
    if (modal.config) {
      // Only show plans that have a checkout link configured.
      opts.forEach(function (btn) {
        btn.hidden = !co[btn.getAttribute('data-plan')];
      });
      if (!co[modal.plan]) {
        var first = opts.filter(function (b) { return !b.hidden; })[0];
        if (first) { modal.plan = first.getAttribute('data-plan') || 'lifetime'; }
      }
    }
    opts.forEach(function (btn) {
      btn.setAttribute('aria-checked', btn.getAttribute('data-plan') === modal.plan ? 'true' : 'false');
    });
    var url = co[modal.plan] || '';
    var btn = doc.getElementById('kw-checkout-btn');
    if (btn) {
      btn.textContent = url ? ('Continue to secure checkout \u2192') : 'Continue to checkout \u2192';
      btn.disabled = false;
    }
    var sub = doc.getElementById('kw-modal-sub');
    if (sub) {
      sub.textContent = modal.note || 'Remove the watermark, unlock all four themes and export print-quality PNGs.';
    }
  }

  KW.openModal = function (plan, note) {
    var m = doc.getElementById('kw-modal');
    if (!m) { return; }
    modal.el = m;
    modal.lastFocus = doc.activeElement;
    modal.note = note || '';
    if (plan === 'monthly' || plan === 'lifetime') { modal.plan = plan; }
    setMsg('kw-checkout-msg', '', '');
    setMsg('kw-key-msg', '', '');
    m.hidden = false;
    doc.documentElement.style.overflow = 'hidden';
    modalSync();
    KW.getConfig().then(function (cfg) {
      modal.config = cfg;
      modalApplyConfig(cfg);
      modalSync();
    });
    var focusEl = q('.plan-opt[data-plan="' + modal.plan + '"]', m) || q('.modal__close', m);
    if (focusEl) { focusEl.focus(); }
  };

  KW.closeModal = function () {
    if (!modal.el) { return; }
    modal.el.hidden = true;
    doc.documentElement.style.overflow = '';
    if (modal.lastFocus && modal.lastFocus.focus) { modal.lastFocus.focus(); }
  };

  function onCheckoutClick() {
    var cfg = modal.config;
    if (!cfg) { return; }
    var url = (cfg.checkout && cfg.checkout[modal.plan]) || '';
    if (url) {
      var w = root.open(url, '_blank', 'noopener');
      if (w) { try { w.opener = null; } catch (e) { /* ignore */ } }
      var via = cfg.provider ? (' via ' + cfg.provider) : '';
      setMsg('kw-checkout-msg', 'Opening secure checkout' + via + ' in a new tab. After payment, paste the licence key from your receipt email below.', '');
    } else {
      var row = doc.getElementById('kw-demo-row');
      if (row && cfg.dev_mode && cfg.demo_license_key) { row.hidden = false; }
      setMsg('kw-checkout-msg', 'Secure checkout is being connected. Already have a licence key? Activate it below.', 'is-error');
    }
  }

  function onKeySubmit(ev) {
    ev.preventDefault();
    var input = doc.getElementById('kw-key-input');
    var btn = doc.getElementById('kw-key-btn');
    if (!input) { return; }
    var key = input.value.trim();
    if (!key) { setMsg('kw-key-msg', 'Paste the licence key from your receipt email.', 'is-error'); input.focus(); return; }
    if (btn) { btn.disabled = true; btn.textContent = 'Activating\u2026'; }
    setMsg('kw-key-msg', '', '');
    KW.activateKey(key).then(function (r) {
      setMsg('kw-key-msg', 'Pro unlocked' + (r && r.plan ? ' (' + r.plan + ')' : '') + ' \u2014 the watermark is gone. Enjoy!', 'is-ok');
      if (btn) { btn.disabled = false; btn.textContent = 'Activate'; }
      setTimeout(function () { KW.closeModal(); }, 1300);
    }).catch(function (err) {
      setMsg('kw-key-msg', (err && err.message) || 'That licence key is not valid.', 'is-error');
      if (btn) { btn.disabled = false; btn.textContent = 'Activate'; }
    });
  }

  function focusables() {
    if (!modal.el) { return []; }
    return qa('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])', modal.el).filter(function (el) {
      return !el.disabled && el.offsetParent !== null;
    });
  }

  function bindModal() {
    var m = doc.getElementById('kw-modal');
    if (!m || m.getAttribute('data-bound') === '1') { return; }
    m.setAttribute('data-bound', '1');
    modal.el = m;
    m.addEventListener('click', function (ev) {
      var t = ev.target;
      if (t.closest && t.closest('[data-close]')) { KW.closeModal(); return; }
      var opt = t.closest ? t.closest('.plan-opt') : null;
      if (opt) { modal.plan = opt.getAttribute('data-plan') || 'lifetime'; modalSync(); return; }
      if (t.closest && t.closest('#kw-checkout-btn')) { onCheckoutClick(); return; }
      var demo = t.closest ? t.closest('#kw-demo-btn') : null;
      if (demo) {
        var cfg = modal.config || {};
        var input = doc.getElementById('kw-key-input');
        if (cfg.demo_license_key && input) {
          input.value = cfg.demo_license_key;
          var form = doc.getElementById('kw-key-form');
          if (form) { form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })); }
        }
      }
    });
    var form = doc.getElementById('kw-key-form');
    if (form) { form.addEventListener('submit', onKeySubmit); }
    doc.addEventListener('keydown', function (ev) {
      if (modal.el && !modal.el.hidden) {
        if (ev.key === 'Escape') { KW.closeModal(); return; }
        if (ev.key === 'Tab') {
          var list = focusables();
          if (!list.length) { return; }
          var first = list[0], last = list[list.length - 1];
          if (ev.shiftKey && doc.activeElement === first) { ev.preventDefault(); last.focus(); }
          else if (!ev.shiftKey && doc.activeElement === last) { ev.preventDefault(); first.focus(); }
        }
      }
    });
  }

  doc.addEventListener('DOMContentLoaded', function () {
    bindModal();
    qa('[data-open-checkout]').forEach(function (btn) {
      if (btn.getAttribute('data-bound') === '1') { return; }
      btn.setAttribute('data-bound', '1');
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        KW.openModal(btn.getAttribute('data-plan') || 'lifetime', btn.getAttribute('data-note') || '');
      });
    });
  });

  /* Called by pages that load content dynamically and want late-bound buttons. */
  KW.bindCheckoutButtons = function (scope) {
    qa('[data-open-checkout]', scope || doc).forEach(function (btn) {
      if (btn.getAttribute('data-bound') === '1') { return; }
      btn.setAttribute('data-bound', '1');
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        KW.openModal(btn.getAttribute('data-plan') || 'lifetime', btn.getAttribute('data-note') || '');
      });
    });
  };

  root.addEventListener('DOMContentLoaded', bindModal);
})(window, document);
