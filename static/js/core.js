/* Kitwright — core.js
   Pure helpers shared by the builder (and unit-tested in tests/check_js.py).
   No DOM access in this file. Exposes window.KWCore. */
(function (root) {
  'use strict';

  var KWCore = {};
  KWCore.DEFAULT_AGE_LABELS = ['18-24', '25-34', '35-44', '45-54', '55+'];
  KWCore.PLATFORM_SUGGESTIONS = ['Instagram', 'TikTok', 'YouTube', 'LinkedIn', 'X / Twitter', 'Pinterest', 'Twitch', 'Newsletter', 'Podcast', 'Blog'];
  KWCore.THEME_IDS = ['editorial', 'midnight', 'blush', 'mint'];

  KWCore.blankPackage = function () {
    return { name: '', price: '', includes: [], note: '' };
  };

  KWCore.blankKit = function () {
    return {
      profile: { name: '', handle: '', title: '', tagline: '', bio: '', location: '', email: '', website: '', cta: '', photo: '' },
      platforms: [{ name: 'Instagram', handle: '', followers: '', avgViews: '', engagement: '' }],
      audience: {
        gender: { women: '', men: '', other: '' },
        ages: KWCore.DEFAULT_AGE_LABELS.map(function (l) { return { label: l, pct: '' }; }),
        locations: [{ label: '', pct: '' }]
      },
      rates: [{ deliverable: '', description: '', price: '' }],
      packages: [KWCore.blankPackage(), KWCore.blankPackage(), KWCore.blankPackage()],
      brands: [],
      testimonial: { quote: '', author: '', role: '' },
      theme: 'editorial',
      accent: ''
    };
  };

  KWCore.str = function (v) {
    if (v === null || v === undefined) { return ''; }
    return String(v);
  };

  KWCore.asArray = function (v) {
    return Array.isArray(v) ? v : [];
  };

  /* Merge an arbitrary saved kit into the canonical shape (never throws). */
  KWCore.normalizeKit = function (raw) {
    var base = KWCore.blankKit();
    if (!raw || typeof raw !== 'object') { return base; }
    var p = raw.profile && typeof raw.profile === 'object' ? raw.profile : {};
    Object.keys(base.profile).forEach(function (k) { base.profile[k] = KWCore.str(p[k]); });

    var plats = KWCore.asArray(raw.platforms).slice(0, 4).map(function (it) {
      it = it && typeof it === 'object' ? it : {};
      return {
        name: KWCore.str(it.name) || 'Instagram',
        handle: KWCore.str(it.handle),
        followers: KWCore.str(it.followers),
        avgViews: KWCore.str(it.avgViews),
        engagement: KWCore.str(it.engagement)
      };
    });
    base.platforms = plats.length ? plats : base.platforms;

    var a = raw.audience && typeof raw.audience === 'object' ? raw.audience : {};
    var g = a.gender && typeof a.gender === 'object' ? a.gender : {};
    base.audience.gender = { women: KWCore.str(g.women), men: KWCore.str(g.men), other: KWCore.str(g.other) };
    var ages = KWCore.asArray(a.ages).slice(0, 6).map(function (it, i) {
      it = it && typeof it === 'object' ? it : {};
      return { label: KWCore.str(it.label) || (KWCore.DEFAULT_AGE_LABELS[i] || ''), pct: KWCore.str(it.pct) };
    });
    base.audience.ages = ages;
    var locs = KWCore.asArray(a.locations).slice(0, 5).map(function (it) {
      it = it && typeof it === 'object' ? it : {};
      return { label: KWCore.str(it.label), pct: KWCore.str(it.pct) };
    });
    base.audience.locations = locs.length ? locs : base.audience.locations;

    var rates = KWCore.asArray(raw.rates).slice(0, 8).map(function (it) {
      it = it && typeof it === 'object' ? it : {};
      return { deliverable: KWCore.str(it.deliverable), description: KWCore.str(it.description), price: KWCore.str(it.price), basis: KWCore.str(it.basis) };
    });
    base.rates = rates.length ? rates : base.rates;

    var pkgs = [];
    for (var i = 0; i < 3; i++) {
      var src = KWCore.asArray(raw.packages)[i];
      if (src && typeof src === 'object') {
        pkgs.push({
          name: KWCore.str(src.name),
          price: KWCore.str(src.price),
          includes: KWCore.asArray(src.includes).map(KWCore.str).slice(0, 5),
          note: KWCore.str(src.note)
        });
      } else {
        pkgs.push(KWCore.blankPackage());
      }
    }
    base.packages = pkgs;

    if (Array.isArray(raw.brands)) {
      base.brands = raw.brands.map(KWCore.str).filter(function (s) { return s.trim(); }).slice(0, 12);
    } else if (typeof raw.brands === 'string') {
      base.brands = KWCore.splitList(raw.brands, 12);
    }

    var t = raw.testimonial && typeof raw.testimonial === 'object' ? raw.testimonial : {};
    base.testimonial = { quote: KWCore.str(t.quote), author: KWCore.str(t.author), role: KWCore.str(t.role) };

    base.theme = KWCore.THEME_IDS.indexOf(KWCore.str(raw.theme).toLowerCase()) >= 0 ? KWCore.str(raw.theme).toLowerCase() : 'editorial';
    base.accent = KWCore.isHexColor(raw.accent) ? KWCore.str(raw.accent).toUpperCase() : '';
    return base;
  };

  KWCore.isHexColor = function (v) {
    return typeof v === 'string' && /^#[0-9a-fA-F]{6}$/.test(v.trim());
  };

  /* "Aesop, Muji ,  Oatly" -> ['Aesop','Muji','Oatly'] */
  KWCore.splitList = function (text, max) {
    var out = [];
    KWCore.str(text).split(/[\n,]/).forEach(function (part) {
      var s = part.replace(/\s+/g, ' ').trim();
      if (s && out.length < (max || 99)) { out.push(s); }
    });
    return out;
  };

  /* "84K" -> 84000, "$1,800" -> 1800, "5.8%" -> 5.8, garbage -> 0 */
  KWCore.parseNumber = function (v) {
    if (typeof v === 'number') { return isFinite(v) ? v : 0; }
    var s = KWCore.str(v).trim().replace(/[,\s$%]/g, '');
    if (!s) { return 0; }
    var mult = 1;
    var last = s.charAt(s.length - 1).toLowerCase();
    if (last === 'k') { mult = 1e3; s = s.slice(0, -1); }
    else if (last === 'm') { mult = 1e6; s = s.slice(0, -1); }
    else if (last === 'b') { mult = 1e9; s = s.slice(0, -1); }
    var n = Number(s);
    if (!isFinite(n)) { return 0; }
    return n * mult;
  };

  KWCore.compact = function (n) {
    n = Number(n) || 0;
    if (n >= 1e6) { return String(Math.round(n / 1e5) / 10).replace(/\.0$/, '') + 'M'; }
    if (n >= 1e3) { return String(Math.round(n / 100) / 10).replace(/\.0$/, '') + 'K'; }
    return String(Math.round(n));
  };

  KWCore.fmtMoney = function (n) {
    n = Math.round(Number(n) || 0);
    var neg = n < 0;
    if (neg) { n = -n; }
    var s = String(n);
    var out = '';
    var count = 0;
    for (var i = s.length - 1; i >= 0; i--) {
      out = s.charAt(i) + out;
      count += 1;
      if (count % 3 === 0 && i > 0) { out = ',' + out; }
    }
    return (neg ? '-$' : '$') + out;
  };

  /* Mirrors kit.totals() on the server. */
  KWCore.kitTotals = function (kit) {
    var plats = KWCore.asArray(kit && kit.platforms);
    var reach = 0, views = 0, vcount = 0;
    var engSum = 0, engWeight = 0, engPlain = 0, engCount = 0;
    plats.forEach(function (p) {
      var f = KWCore.parseNumber(p && p.followers);
      var e = KWCore.parseNumber(p && p.engagement);
      var v = KWCore.parseNumber(p && p.avgViews);
      reach += f;
      if (v > 0) { views += v; vcount += 1; }
      if (e > 0) {
        engPlain += e; engCount += 1;
        if (f > 0) { engSum += e * f; engWeight += f; }
      }
    });
    var eng = engWeight > 0 ? engSum / engWeight : (engCount > 0 ? engPlain / engCount : 0);
    return {
      totalReach: reach,
      engagement: Math.round(eng * 10) / 10,
      avgViews: vcount > 0 ? Math.round(views / vcount) : 0
    };
  };

  KWCore.slug = function (name) {
    var s = KWCore.str(name).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40);
    return s || 'creator';
  };

  KWCore.escapeHtml = function (s) {
    return KWCore.str(s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  };

  KWCore.themeById = function (themes, id) {
    var list = KWCore.asArray(themes);
    for (var i = 0; i < list.length; i++) {
      if (list[i] && list[i].id === id) { return list[i]; }
    }
    return null;
  };

  /* Build the JSON payload sent to /api/render and /api/estimate. */
  KWCore.renderPayload = function (kit) {
    return {
      profile: kit.profile,
      platforms: kit.platforms,
      audience: kit.audience,
      rates: KWCore.asArray(kit.rates).map(function (r) {
        return { deliverable: r.deliverable, description: r.description, price: r.price };
      }),
      packages: KWCore.asArray(kit.packages).filter(function (p) { return p && (p.name || p.price || (p.includes && p.includes.length) || p.note); }).map(function (p) {
        return { name: p.name, price: p.price, includes: KWCore.asArray(p.includes), note: p.note };
      }),
      brands: kit.brands,
      testimonial: kit.testimonial,
      theme: kit.theme,
      accent: kit.accent
    };
  };

  root.KWCore = KWCore;
  if (typeof module !== 'undefined' && module.exports) { module.exports = KWCore; }
})(typeof globalThis !== 'undefined' ? globalThis : this);
