/* Kitwright — app.js: the kit builder.
   Left: a five-step form. Right: a live preview rendered by the server from
   the very same PDF engine that produces downloads. State lives in
   state.kit and is saved to localStorage (this browser only). */
(function () {
  'use strict';

  var Core = window.KWCore;
  var UI = window.KWUI;

  function $(id) { return document.getElementById(id); }
  function each(sel, fn, root) {
    Array.prototype.forEach.call((root || document).querySelectorAll(sel), fn);
  }

  var STORAGE_KEY = 'kitwright:kit:v1';
  var MAX_PLATFORMS = 4, MAX_RATES = 8, MAX_LOCATIONS = 5;

  var state = {
    kit: Core.normalizeKit(null),
    themes: [],
    config: null,
    page: 0,
    step: 0,
    pro: false,
    plan: null,
    token: '',
    renderSeq: 0,
    renderTimer: null,
    saveTimer: null,
    estimating: false,
    downloading: false
  };
  var previewCache = {};

  /* ------------------------------------------------------------ storage */
  function loadSavedKit() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) { return null; }
      return Core.normalizeKit(JSON.parse(raw));
    } catch (e) { return null; }
  }
  function scheduleSave() {
    clearTimeout(state.saveTimer);
    state.saveTimer = setTimeout(function () {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(state.kit));
        var el = $('save-state');
        if (el) {
          var d = new Date();
          var hh = String(d.getHours()).padStart(2, '0');
          var mm = String(d.getMinutes()).padStart(2, '0');
          el.textContent = 'Saved in this browser · ' + hh + ':' + mm;
        }
      } catch (e) { /* quota or private mode — the kit still renders */ }
    }, 320);
  }

  /* ------------------------------------------------------------ state helpers */
  function setKit(kit) {
    state.kit = Core.normalizeKit(kit);
    previewCache = {};
    syncFormFromKit();
  }

  function getPath(obj, path) {
    var parts = path.split('.');
    var cur = obj;
    for (var i = 0; i < parts.length; i++) {
      if (cur === null || cur === undefined || typeof cur !== 'object') { return ''; }
      cur = cur[parts[i]];
    }
    return cur === null || cur === undefined ? '' : cur;
  }
  function setPath(obj, path, value) {
    var parts = path.split('.');
    var cur = obj;
    for (var i = 0; i < parts.length - 1; i++) { cur = cur[parts[i]]; }
    cur[parts[parts.length - 1]] = value;
  }

  function onKitChanged(immediate) {
    previewCache = {};
    scheduleSave();
    updateSummary();
    scheduleRender(immediate ? 30 : 360);
  }

  /* ------------------------------------------------------------ form → state bindings */
  function bindTextFields() {
    each('[data-bind]', function (el) {
      el.addEventListener('input', function () {
        setPath(state.kit, el.getAttribute('data-bind'), el.value);
        onKitChanged();
      });
    });
    var brands = $('f-brands');
    if (brands) {
      brands.addEventListener('input', function () {
        state.kit.brands = Core.splitList(brands.value, 12);
        onKitChanged();
      });
    }
  }

  /* ------------------------------------------------------------ platforms */
  function setInput(root, sel, value) {
    var el = root.querySelector(sel);
    if (el) { el.value = value === null || value === undefined ? '' : String(value); }
  }

  function platformRowEl(p, i) {
    var el = document.createElement('div');
    el.className = 'pcard';
    el.setAttribute('data-idx', String(i));
    el.innerHTML =
      '<div class="pcard__top">' +
        '<label class="field"><span class="field__label">Platform</span>' +
          '<input class="input" data-field="name" list="platform-options" maxlength="30" placeholder="Instagram" aria-label="Platform name">' +
        '</label>' +
        '<label class="field"><span class="field__label">Handle</span>' +
          '<input class="input" data-field="handle" maxlength="30" placeholder="@yourhandle" aria-label="Handle">' +
        '</label>' +
        '<button type="button" class="iconbtn pc-remove" aria-label="Remove platform" title="Remove platform">×</button>' +
      '</div>' +
      '<div class="pcard__stats">' +
        '<label class="field"><span class="field__label">Followers</span><input class="input" data-field="followers" inputmode="decimal" placeholder="84000"></label>' +
        '<label class="field"><span class="field__label">Avg views / post</span><input class="input" data-field="avgViews" inputmode="decimal" placeholder="22000"></label>' +
        '<label class="field"><span class="field__label">Engagement %</span><input class="input" data-field="engagement" inputmode="decimal" placeholder="5.8"></label>' +
      '</div>';
    setInput(el, '[data-field="name"]', p.name);
    setInput(el, '[data-field="handle"]', p.handle);
    setInput(el, '[data-field="followers"]', p.followers);
    setInput(el, '[data-field="avgViews"]', p.avgViews);
    setInput(el, '[data-field="engagement"]', p.engagement);
    return el;
  }

  function buildPlatforms() {
    var host = $('platforms-list');
    if (!host) { return; }
    host.innerHTML = '';
    state.kit.platforms.forEach(function (p, i) { host.appendChild(platformRowEl(p, i)); });
    var add = $('add-platform');
    if (add) { add.disabled = state.kit.platforms.length >= MAX_PLATFORMS; }
  }

  function bindPlatforms() {
    var host = $('platforms-list');
    if (!host) { return; }
    host.addEventListener('input', function (ev) {
      var t = ev.target;
      if (!t || !t.getAttribute || !t.getAttribute('data-field')) { return; }
      var card = t.closest('.pcard');
      if (!card) { return; }
      var i = Number(card.getAttribute('data-idx'));
      if (!state.kit.platforms[i]) { return; }
      state.kit.platforms[i][t.getAttribute('data-field')] = t.value;
      onKitChanged();
    });
    host.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t.closest || !t.closest('.pc-remove')) { return; }
      var card = t.closest('.pcard');
      var i = Number(card.getAttribute('data-idx'));
      state.kit.platforms.splice(i, 1);
      buildPlatforms();
      onKitChanged();
    });
    var add = $('add-platform');
    if (add) {
      add.addEventListener('click', function () {
        if (state.kit.platforms.length >= MAX_PLATFORMS) {
          UI.toast('Four platforms is the maximum — the page layout is built around four.', '');
          return;
        }
        var used = state.kit.platforms.map(function (p) { return Core.str(p.name).toLowerCase(); });
        var next = 'Instagram';
        var options = Core.PLATFORM_SUGGESTIONS;
        for (var i = 0; i < options.length; i++) {
          if (used.indexOf(options[i].toLowerCase()) < 0) { next = options[i]; break; }
        }
        state.kit.platforms.push({ name: next, handle: '', followers: '', avgViews: '', engagement: '' });
        buildPlatforms();
        onKitChanged();
      });
    }
  }

  /* ------------------------------------------------------------ audience */
  function buildAges() {
    var host = $('ages-list');
    if (!host) { return; }
    host.innerHTML = '';
    state.kit.audience.ages.forEach(function (a, i) {
      var row = document.createElement('div');
      row.className = 'gridrow gridrow--age';
      row.setAttribute('data-idx', String(i));
      row.innerHTML =
        '<label class="field"><span class="field__label">Age label</span><input class="input" data-field="label" maxlength="14" placeholder="25-34" aria-label="Age label"></label>' +
        '<label class="field"><span class="field__label">Share %</span><input class="input" data-field="pct" inputmode="decimal" placeholder="46" aria-label="Share percent"></label>';
      setInput(row, '[data-field="label"]', a.label);
      setInput(row, '[data-field="pct"]', a.pct);
      host.appendChild(row);
    });
  }

  function buildLocations() {
    var host = $('locations-list');
    if (!host) { return; }
    host.innerHTML = '';
    state.kit.audience.locations.forEach(function (loc, i) {
      var row = document.createElement('div');
      row.className = 'gridrow gridrow--loc';
      row.setAttribute('data-idx', String(i));
      row.innerHTML =
        '<label class="field"><span class="field__label">Location</span><input class="input" data-field="label" maxlength="26" placeholder="United States" aria-label="Location"></label>' +
        '<label class="field"><span class="field__label">Share %</span><input class="input" data-field="pct" inputmode="decimal" placeholder="68" aria-label="Share percent"></label>' +
        '<button type="button" class="iconbtn loc-remove" aria-label="Remove location" title="Remove location">×</button>';
      setInput(row, '[data-field="label"]', loc.label);
      setInput(row, '[data-field="pct"]', loc.pct);
      host.appendChild(row);
    });
    var add = $('add-location');
    if (add) { add.disabled = state.kit.audience.locations.length >= MAX_LOCATIONS; }
  }

  function bindAudienceLists() {
    function wire(hostId, listGetter) {
      var host = $(hostId);
      if (!host) { return; }
      host.addEventListener('input', function (ev) {
        var t = ev.target;
        if (!t || !t.getAttribute || !t.getAttribute('data-field')) { return; }
        var row = t.closest('.gridrow');
        if (!row) { return; }
        var list = listGetter();
        var i = Number(row.getAttribute('data-idx'));
        if (!list[i]) { return; }
        list[i][t.getAttribute('data-field')] = t.value;
        onKitChanged();
      });
    }
    wire('ages-list', function () { return state.kit.audience.ages; });
    wire('locations-list', function () { return state.kit.audience.locations; });

    var locHost = $('locations-list');
    if (locHost) {
      locHost.addEventListener('click', function (ev) {
        var t = ev.target;
        if (!t.closest || !t.closest('.loc-remove')) { return; }
        var row = t.closest('.gridrow');
        var i = Number(row.getAttribute('data-idx'));
        state.kit.audience.locations.splice(i, 1);
        if (!state.kit.audience.locations.length) {
          state.kit.audience.locations.push({ label: '', pct: '' });
        }
        buildLocations();
        onKitChanged();
      });
    }
    var addLoc = $('add-location');
    if (addLoc) {
      addLoc.addEventListener('click', function () {
        if (state.kit.audience.locations.length >= MAX_LOCATIONS) {
          UI.toast('Five locations is the chart’s limit.', '');
          return;
        }
        state.kit.audience.locations.push({ label: '', pct: '' });
        buildLocations();
        onKitChanged();
      });
    }
  }

  /* ------------------------------------------------------------ rates */
  function rateRowEl(r, i) {
    var el = document.createElement('div');
    el.className = 'rrow';
    el.setAttribute('data-idx', String(i));
    el.innerHTML =
      '<label class="field"><span class="field__label">Deliverable</span>' +
        '<input class="input" data-field="deliverable" maxlength="46" placeholder="Instagram Reel"></label>' +
      '<label class="field"><span class="field__label">Description</span>' +
        '<input class="input" data-field="description" maxlength="110" placeholder="Dedicated 30–45s video, 30-day usage"></label>' +
      '<label class="field"><span class="field__label">Price $</span>' +
        '<input class="input" data-field="price" inputmode="numeric" placeholder="740"></label>' +
      '<button type="button" class="iconbtn rr-remove" aria-label="Remove rate line" title="Remove rate line">×</button>' +
      '<div class="rrow__basis" hidden></div>';
    setInput(el, '[data-field="deliverable"]', r.deliverable);
    setInput(el, '[data-field="description"]', r.description);
    setInput(el, '[data-field="price"]', r.price);
    var basis = el.querySelector('.rrow__basis');
    if (basis && r.basis) {
      basis.textContent = 'Estimate: ' + r.basis;
      basis.hidden = false;
    }
    return el;
  }

  function buildRates() {
    var host = $('rates-list');
    if (!host) { return; }
    host.innerHTML = '';
    state.kit.rates.forEach(function (r, i) { host.appendChild(rateRowEl(r, i)); });
    var add = $('add-rate');
    if (add) { add.disabled = state.kit.rates.length >= MAX_RATES; }
  }

  function bindRates() {
    var host = $('rates-list');
    if (!host) { return; }
    host.addEventListener('input', function (ev) {
      var t = ev.target;
      if (!t || !t.getAttribute || !t.getAttribute('data-field')) { return; }
      var row = t.closest('.rrow');
      if (!row) { return; }
      var i = Number(row.getAttribute('data-idx'));
      if (!state.kit.rates[i]) { return; }
      state.kit.rates[i][t.getAttribute('data-field')] = t.value;
      onKitChanged();
    });
    host.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t.closest || !t.closest('.rr-remove')) { return; }
      var row = t.closest('.rrow');
      var i = Number(row.getAttribute('data-idx'));
      state.kit.rates.splice(i, 1);
      if (!state.kit.rates.length) { state.kit.rates.push({ deliverable: '', description: '', price: '' }); }
      buildRates();
      onKitChanged();
    });
    var add = $('add-rate');
    if (add) {
      add.addEventListener('click', function () {
        if (state.kit.rates.length >= MAX_RATES) {
          UI.toast('Eight rate lines is the maximum that fits on page 3.', '');
          return;
        }
        state.kit.rates.push({ deliverable: '', description: '', price: '' });
        buildRates();
        onKitChanged();
      });
    }
    var estimate = $('btn-estimate');
    if (estimate) {
      estimate.addEventListener('click', function () {
        if (state.estimating) { return; }
        state.estimating = true;
        var original = estimate.textContent;
        estimate.disabled = true;
        estimate.textContent = 'Estimating…';
        UI.fetchJSON('/api/estimate', { kit: Core.renderPayload(state.kit) }).then(function (res) {
          var rows = (res && res.rows) || [];
          if (!rows.length) {
            UI.toast('Add a platform with a follower count in step 2 first — estimates use your stats.', 'error');
            return;
          }
          state.kit.rates = rows.map(function (r) {
            return { deliverable: r.deliverable, description: r.description, price: String(r.price), basis: r.basis };
          });
          var note = $('estimate-note');
          if (note) { note.textContent = res.note || 'Estimates filled in — every number is editable.'; note.hidden = false; }
          buildRates();
          onKitChanged(true);
          UI.toast('Suggested rates filled in — every number is yours to edit.', 'ok');
        }).catch(function (err) {
          UI.toast('Could not estimate rates: ' + ((err && err.message) || 'error'), 'error');
        }).then(function () {
          state.estimating = false;
          estimate.disabled = false;
          estimate.textContent = original;
        });
      });
    }
  }

  /* ------------------------------------------------------------ packages */
  function bindPackages() {
    var host = $('packages-form');
    if (!host) { return; }
    host.addEventListener('input', function (ev) {
      var t = ev.target;
      if (!t || !t.getAttribute || !t.getAttribute('data-pkg')) { return; }
      var box = t.closest('.pkgbox');
      if (!box) { return; }
      var i = Number(box.getAttribute('data-pkg-idx'));
      var field = t.getAttribute('data-pkg');
      if (!state.kit.packages[i]) { return; }
      if (field === 'includes') {
        state.kit.packages[i].includes = Core.splitList(t.value, 5);
      } else {
        state.kit.packages[i][field] = t.value;
      }
      onKitChanged();
    });
  }

  function fillPackages() {
    each('.pkgbox', function (box) {
      var i = Number(box.getAttribute('data-pkg-idx'));
      var p = state.kit.packages[i] || Core.blankPackage();
      setInput(box, '[data-pkg="name"]', p.name);
      setInput(box, '[data-pkg="price"]', p.price);
      setInput(box, '[data-pkg="includes"]', Core.asArray(p.includes).join('\n'));
      setInput(box, '[data-pkg="note"]', p.note);
    });
  }

  /* ------------------------------------------------------------ sync whole form */
  function syncFormFromKit() {
    each('[data-bind]', function (el) {
      el.value = Core.str(getPath(state.kit, el.getAttribute('data-bind')));
    });
    var brands = $('f-brands');
    if (brands) { brands.value = state.kit.brands.join(', '); }
    buildPlatforms();
    buildAges();
    buildLocations();
    buildRates();
    fillPackages();
    updatePhotoUI();
    syncThemeChips(state.kit.theme);
    var accent = $('accent-input');
    if (accent) { accent.value = Core.isHexColor(state.kit.accent) ? state.kit.accent : '#BF472B'; }
    var note = $('estimate-note');
    if (note) {
      var hasBasis = state.kit.rates.some(function (r) { return r && r.basis; });
      note.hidden = !hasBasis;
      if (hasBasis) { note.textContent = 'Estimates are starting points from public CPM ranges — adjust them to your own past deals.'; }
    }
    updateSummary();
  }

  function updateSummary() {
    var el = $('platforms-summary');
    if (!el) { return; }
    var t = Core.kitTotals(state.kit);
    el.innerHTML =
      'Total reach: <b>' + (t.totalReach ? Core.compact(t.totalReach) : '—') + '</b>' +
      ' · Avg engagement: <b>' + (t.engagement ? t.engagement.toFixed(1) + '%' : '—') + '</b>' +
      ' · Avg views: <b>' + (t.avgViews ? Core.compact(t.avgViews) : '—') + '</b>';
  }

  /* ------------------------------------------------------------ photo */
  function resizePhoto(img) {
    var maxSide = 640;
    var w = img.naturalWidth || img.width || 1;
    var h = img.naturalHeight || img.height || 1;
    var scale = Math.min(1, maxSide / Math.max(w, h));
    var cw = Math.max(1, Math.round(w * scale));
    var ch = Math.max(1, Math.round(h * scale));
    var c = document.createElement('canvas');
    c.width = cw; c.height = ch;
    var ctx = c.getContext('2d');
    ctx.fillStyle = '#F6F1E7';
    ctx.fillRect(0, 0, cw, ch);
    ctx.drawImage(img, 0, 0, cw, ch);
    var q = 0.82;
    var url = c.toDataURL('image/jpeg', q);
    while (url.length > 360000 && q > 0.5) {
      q -= 0.08;
      url = c.toDataURL('image/jpeg', q);
    }
    return url;
  }

  function updatePhotoUI() {
    var photo = state.kit.profile.photo;
    var thumb = $('photo-thumb');
    var img = $('photo-img');
    var remove = $('photo-remove');
    var labelEl = $('photo-btn-label');
    if (photo && photo.indexOf('data:image/') === 0) {
      if (img) { img.src = photo; }
      if (thumb) { thumb.hidden = false; }
      if (remove) { remove.hidden = false; }
      if (labelEl) { labelEl.textContent = 'Change image'; }
    } else {
      if (thumb) { thumb.hidden = true; }
      if (remove) { remove.hidden = true; }
      if (labelEl) { labelEl.textContent = 'Choose image'; }
      if (img) { img.removeAttribute('src'); }
    }
  }

  function bindPhoto() {
    var input = $('f-photo');
    if (!input) { return; }
    input.addEventListener('change', function () {
      var file = input.files && input.files[0];
      if (!file) { return; }
      if (file.size > 9 * 1024 * 1024) {
        UI.toast('That image is over 9 MB — please pick a smaller one.', 'error');
        input.value = '';
        return;
      }
      var reader = new FileReader();
      reader.onload = function () {
        var img = new Image();
        img.onload = function () {
          try {
            state.kit.profile.photo = resizePhoto(img);
            updatePhotoUI();
            onKitChanged(true);
            UI.toast('Photo added to the cover.', 'ok');
          } catch (e) {
            UI.toast('That image could not be processed — try a JPG or PNG.', 'error');
          }
          input.value = '';
        };
        img.onerror = function () {
          UI.toast('That file could not be read as an image.', 'error');
          input.value = '';
        };
        img.src = reader.result;
      };
      reader.onerror = function () {
        UI.toast('Could not read that file.', 'error');
        input.value = '';
      };
      reader.readAsDataURL(file);
    });
    var remove = $('photo-remove');
    if (remove) {
      remove.addEventListener('click', function () {
        state.kit.profile.photo = '';
        updatePhotoUI();
        onKitChanged(true);
      });
    }
  }

  /* ------------------------------------------------------------ themes & accent */
  function buildThemeStrip() {
    var host = $('theme-strip');
    if (!host) { return; }
    host.innerHTML = '';
    state.themes.forEach(function (t) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'theme-chip';
      btn.setAttribute('role', 'radio');
      btn.setAttribute('data-theme', t.id);
      btn.setAttribute('aria-checked', state.kit.theme === t.id ? 'true' : 'false');
      var sw = '<span class="theme-chip__sw" aria-hidden="true">' +
        Core.asArray(t.swatch).map(function (c) {
          return '<i style="background:' + Core.escapeHtml(c) + '"></i>';
        }).join('') + '</span>';
      btn.innerHTML = sw +
        '<span class="theme-chip__name">' + Core.escapeHtml(t.name) + '</span>' +
        (t.pro ? '<span class="theme-chip__lock"' + (state.pro ? ' hidden' : '') + '>Pro</span>' : '');
      btn.addEventListener('click', function () { onThemeClick(t); });
      host.appendChild(btn);
    });
  }

  function syncThemeChips(id) {
    each('.theme-chip', function (chip) {
      chip.setAttribute('aria-checked', chip.getAttribute('data-theme') === id ? 'true' : 'false');
    });
  }

  function onThemeClick(t) {
    if (t.pro && !state.pro) {
      UI.openModal('lifetime', t.name + ' is a Pro theme — unlock all four themes, custom accent colours and watermark-free exports.');
      return;
    }
    state.kit.theme = t.id;
    syncThemeChips(t.id);
    onKitChanged(true);
  }

  function bindAccent() {
    var input = $('accent-input');
    var reset = $('accent-reset');
    if (input) {
      input.addEventListener('input', function () {
        if (!state.pro) { return; }
        state.kit.accent = input.value.toUpperCase();
        onKitChanged();
      });
    }
    if (reset) {
      reset.addEventListener('click', function () {
        state.kit.accent = '';
        if (input) { input.value = '#BF472B'; }
        onKitChanged(true);
      });
    }
  }

  /* ------------------------------------------------------------ preview */
  function setStatus(text, busy) {
    var el = $('preview-status');
    if (!el) { return; }
    el.textContent = text || '';
    el.classList.toggle('is-busy', !!busy);
  }

  function scheduleRender(delay) {
    clearTimeout(state.renderTimer);
    state.renderTimer = setTimeout(function () { requestRender(false); }, delay == null ? 360 : delay);
  }

  function apiPayload(extra) {
    var payload = { kit: Core.renderPayload(state.kit) };
    if (state.pro && state.token) { payload.token = state.token; }
    if (extra) { Object.keys(extra).forEach(function (k) { payload[k] = extra[k]; }); }
    return payload;
  }

  function requestRender(allPages) {
    var seq = ++state.renderSeq;
    var pages = allPages ? [0, 1, 2] : [state.page];
    setStatus('Rendering…', true);
    var pageEl = $('preview-page');
    if (pageEl) { pageEl.setAttribute('data-loading', 'true'); }
    var loading = $('preview-loading');
    if (loading) { loading.hidden = false; }
    UI.fetchJSON('/api/render', apiPayload({ format: 'preview', pages: pages, token: state.pro ? state.token : '' })).then(function (res) {
      if (seq !== state.renderSeq) { return; }
      (res.pages || []).forEach(function (pg) { previewCache[pg.index] = pg.src; });
      var src = previewCache[state.page];
      if (src) { $('preview-img').src = src; }
      if (res.theme && res.theme.id) {
        syncThemeChips(res.theme.id);
        // e.g. a locked Pro theme falls back to Editorial on the free plan
        if (!state.pro && res.theme.id !== state.kit.theme) { state.kit.theme = res.theme.id; }
      }
      setStatus('', false);
      if (pageEl) { pageEl.setAttribute('data-loading', 'false'); }
      if (loading) { loading.hidden = true; }
    }).catch(function (err) {
      if (seq !== state.renderSeq) { return; }
      setStatus('Preview failed', false);
      if (pageEl) { pageEl.setAttribute('data-loading', 'false'); }
      if (loading) { loading.hidden = true; }
      UI.toast('Preview failed: ' + ((err && err.message) || 'error'), 'error');
    });
  }

  function bindPreviewTabs() {
    each('.ptab', function (tab) {
      tab.addEventListener('click', function () {
        var idx = Number(tab.getAttribute('data-page'));
        if (isNaN(idx) || idx === state.page) { return; }
        state.page = idx;
        each('.ptab', function (t) {
          var on = t === tab;
          t.classList.toggle('is-active', on);
          t.setAttribute('aria-selected', on ? 'true' : 'false');
        });
        if (previewCache[idx]) {
          $('preview-img').src = previewCache[idx];
        } else {
          requestRender(false);
        }
      });
    });
  }

  /* ------------------------------------------------------------ downloads */
  function setDownloadBusy(busy) {
    state.downloading = busy;
    ['btn-download', 'btn-download-2'].forEach(function (id) {
      var b = $(id);
      if (b) { b.disabled = busy; b.textContent = busy ? 'Preparing…' : 'Download PDF'; }
    });
  }

  function saveBlob(blob, filename) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 5000);
  }

  function downloadPDF() {
    if (state.downloading) { return; }
    setDownloadBusy(true);
    fetch('/api/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/pdf' },
      body: JSON.stringify(apiPayload({ format: 'pdf' }))
    }).then(function (res) {
      if (!res.ok) {
        return res.json().then(function (d) { throw new Error((d && d.message) || ('HTTP ' + res.status)); });
      }
      return res.blob();
    }).then(function (blob) {
      saveBlob(blob, Core.slug(state.kit.profile.name) + '-media-kit.pdf');
      if (state.pro) {
        UI.toast('PDF downloaded — watermark-free.', 'ok');
      } else {
        UI.toast('Watermarked PDF downloaded. Pro removes the “Preview copy” ribbon and footer.', '');
      }
    }).catch(function (err) {
      UI.toast('Download failed: ' + ((err && err.message) || 'error'), 'error');
    }).then(function () { setDownloadBusy(false); });
  }

  function downloadPNG() {
    if (!state.pro) {
      UI.openModal('lifetime', 'PNG export is a Pro feature — unlock it along with all four themes and no watermark.');
      return;
    }
    if (state.downloading) { return; }
    state.downloading = true;
    var btn = $('btn-png');
    if (btn) { btn.disabled = true; }
    fetch('/api/render', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept': 'image/png' },
      body: JSON.stringify(apiPayload({ format: 'png', page: state.page }))
    }).then(function (res) {
      if (!res.ok) {
        return res.json().then(function (d) { throw new Error((d && d.message) || ('HTTP ' + res.status)); });
      }
      return res.blob();
    }).then(function (blob) {
      saveBlob(blob, Core.slug(state.kit.profile.name) + '-media-kit-page-' + (state.page + 1) + '.png');
      UI.toast('PNG exported at 150 dpi.', 'ok');
    }).catch(function (err) {
      UI.toast('PNG export failed: ' + ((err && err.message) || 'error'), 'error');
    }).then(function () {
      state.downloading = false;
      if (btn) { btn.disabled = false; }
    });
  }

  /* ------------------------------------------------------------ steps */
  function goStep(i) {
    i = Math.max(0, Math.min(4, i));
    state.step = i;
    each('.step', function (b) {
      var on = Number(b.getAttribute('data-step')) === i;
      b.classList.toggle('is-active', on);
      if (on) { b.setAttribute('aria-current', 'step'); } else { b.removeAttribute('aria-current'); }
    });
    each('.step-panel', function (p) {
      p.classList.toggle('is-active', Number(p.getAttribute('data-panel')) === i);
    });
    var prev = $('step-prev'), next = $('step-next'), count = $('step-count');
    if (prev) { prev.disabled = i === 0; }
    if (next) { next.hidden = i === 4; }
    if (count) { count.textContent = 'Step ' + (i + 1) + ' of 5'; }
    if (window.scrollY > 140) { window.scrollTo({ top: 0, behavior: 'smooth' }); }
  }

  function bindSteps() {
    each('.step', function (b) {
      b.addEventListener('click', function () { goStep(Number(b.getAttribute('data-step'))); });
    });
    var prev = $('step-prev'), next = $('step-next');
    if (prev) { prev.addEventListener('click', function () { goStep(state.step - 1); }); }
    if (next) { next.addEventListener('click', function () { goStep(state.step + 1); }); }
    goStep(0);
  }

  /* ------------------------------------------------------------ pro state */
  function applyProState() {
    var badge = $('plan-badge');
    if (badge) {
      badge.hidden = !state.pro;
      if (state.pro) { badge.textContent = state.plan === 'lifetime' ? 'Pro · lifetime' : 'Pro'; }
    }
    var upgrade = $('btn-upgrade');
    if (upgrade) {
      if (state.pro) {
        upgrade.textContent = 'Pro unlocked ✓';
        upgrade.disabled = true;
      } else {
        var price = (state.config && state.config.prices && state.config.prices.lifetime) || 19;
        upgrade.textContent = 'Go Pro · $' + price;
        upgrade.disabled = false;
      }
    }
    var note = $('watermark-note');
    if (note) {
      if (state.pro) {
        note.className = 'wnote is-pro';
        note.textContent = 'Pro is active on this browser — downloads are watermark-free, all four themes and PNG exports are unlocked.';
      } else {
        note.className = 'wnote';
        note.innerHTML = 'Free downloads include a small “Preview copy” ribbon and footer line. ' +
          '<button type="button" class="linkbtn" data-open-checkout data-plan="lifetime">Remove it with Pro →</button>';
        UI.bindCheckoutButtons(note);
      }
    }
    var pngLock = $('png-lock');
    if (pngLock) { pngLock.hidden = state.pro; }
    var accentRow = $('accent-row');
    if (accentRow) { accentRow.hidden = !state.pro; }
    each('.theme-chip', function (chip) {
      var lock = chip.querySelector('.theme-chip__lock');
      if (lock) { lock.hidden = !!state.pro; }
    });
  }

  function bindProEvents() {
    var upgrade = $('btn-upgrade');
    if (upgrade) {
      upgrade.addEventListener('click', function () {
        if (!state.pro) { UI.openModal('lifetime', ''); }
      });
    }
    window.addEventListener('kw:pro', function (ev) {
      var d = ev.detail || {};
      state.pro = !!d.pro;
      state.plan = d.plan || null;
      state.token = d.token || UI.getToken();
      previewCache = {};
      applyProState();
      buildThemeStrip();
      syncThemeChips(state.kit.theme);
      if (state.kit.accent) {
        var accent = $('accent-input');
        if (accent) { accent.value = state.kit.accent; }
      }
      requestRender(true);
      UI.toast('Pro unlocked — the watermark is gone and every theme is available.', 'ok');
    });
  }

  /* ------------------------------------------------------------ sample / blank / download buttons */
  function bindTopButtons() {
    var sample = $('btn-sample');
    if (sample) {
      sample.addEventListener('click', function () {
        sample.disabled = true;
        UI.fetchJSON('/api/sample').then(function (res) {
          setKit(res.kit);
          contractAfterReplace();
          UI.toast('Sample kit loaded — edit anything to make it yours.', 'ok');
        }).catch(function (err) {
          UI.toast('Could not load the sample: ' + ((err && err.message) || 'error'), 'error');
        }).then(function () { sample.disabled = false; });
      });
    }
    var blank = $('btn-blank');
    if (blank) {
      blank.addEventListener('click', function () {
        if (window.confirm('Clear the form and start from a blank kit? Your current kit in this browser will be replaced.')) {
          setKit(Core.blankKit());
          contractAfterReplace();
          UI.toast('Blank kit — start typing on step 1.');
        }
      });
    }
    var d1 = $('btn-download');
    if (d1) { d1.addEventListener('click', downloadPDF); }
    var d2 = $('btn-download-2');
    if (d2) { d2.addEventListener('click', downloadPDF); }
    var png = $('btn-png');
    if (png) { png.addEventListener('click', downloadPNG); }
  }

  function contractAfterReplace() {
    var accent = $('accent-input');
    if (accent) { accent.value = Core.isHexColor(state.kit.accent) ? state.kit.accent : '#BF472B'; }
    scheduleSave();
    updateSummary();
    requestRender(true);
  }

  /* ------------------------------------------------------------ init */
  function init() {
    bindTextFields();
    bindPlatforms();
    bindAudienceLists();
    bindRates();
    bindPackages();
    bindPhoto();
    bindAccent();
    bindPreviewTabs();
    bindSteps();
    bindProEvents();
    bindTopButtons();

    UI.getConfig().then(function (cfg) {
      state.config = cfg;
      state.themes = cfg.themes || [];
      return UI.checkPro();
    }).then(function (st) {
      state.pro = !!st.pro;
      state.plan = st.plan || null;
      state.token = st.token || '';
      applyProState();
      buildThemeStrip();
      var saved = loadSavedKit();
      if (saved) {
        setKit(saved);
        requestRender(true);
        return null;
      }
      return UI.fetchJSON('/api/sample').then(function (res) {
        setKit(res.kit);
        requestRender(true);
        UI.toast('Sample kit loaded — edit anything to make it yours.');
      });
    }).catch(function (err) {
      UI.toast('Could not start the builder: ' + ((err && err.message) || 'unknown error'), 'error');
      var status = $('preview-status');
      if (status) { status.textContent = 'Offline'; }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
