/* =========================================================
   LowKey Smoke Co. — catalog filters
   Search · department · category · brand · details · sort,
   faceted counts, active-filter pills, URL sync, mobile drawer.
   Works on the static cards rendered by catalog-src/build.py.
   ========================================================= */
(function () {
  'use strict';
  var form = document.getElementById('cFilters');
  var grid = document.getElementById('cGrid');
  if (!form || !grid) return;

  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
  var sortSel = document.getElementById('cSort');
  var activeList = document.getElementById('cActive');
  var empty = document.getElementById('cEmpty');
  var openBtn = document.getElementById('cOpen');
  var activeCount = document.getElementById('cActiveCount');
  var brandFind = document.getElementById('cBrandFind');

  var labels = { cat: {}, brand: {}, dept: {} };
  $$('input[name="cat"], input[name="brand"]', form).forEach(function (i) {
    labels[i.name][i.value] = i.parentNode.querySelector('.cf-label').textContent;
  });
  $$('input[name="dept"]', form).forEach(function (i) {
    labels.dept[i.value] = i.parentNode.querySelector('span').firstChild.textContent.trim();
  });

  var cards = $$('.pcard', grid).map(function (el) {
    var d = el.dataset;
    return {
      el: el, n: +d.n, name: d.name, brand: d.brand, brandName: d.brandName, cat: d.cat,
      catName: (labels.cat[d.cat] || '').toLowerCase(), dept: d.dept, verified: d.verified === '1',
      price: !!d.price, search: ' ' + d.search
    };
  });
  var total = cards.length;

  /* ---------- state ---------- */
  function norm(v) { // same normalisation as data-search in build.py
    v = String(v || '').toLowerCase();
    if (v.normalize) v = v.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    return v.replace(/[^a-z0-9]+/g, ' ').trim();
  }
  function state() {
    return {
      q: norm(form.q.value),
      dept: (form.querySelector('input[name="dept"]:checked') || {}).value || '',
      cat: $$('input[name="cat"]:checked', form).map(function (i) { return i.value; }),
      brand: $$('input[name="brand"]:checked', form).map(function (i) { return i.value; }),
      verified: form.verified.checked,
      price: form.price.checked,
      sort: sortSel.value
    };
  }

  // Smart search (js/search.js): synonyms, typos, similar products. Falls back to word-prefix matching.
  var smart = null, hint = document.createElement('p');
  hint.className = 'csmart'; hint.hidden = true;
  grid.parentNode.insertBefore(hint, grid);
  function smartRun(s) {
    smart = null; hint.hidden = true;
    if (!s.q || !window.LKSearch || !window.LK_SEARCH) return;
    var r = window.LKSearch.search(form.q.value);
    var ids = r.exact, note = '';
    if (!ids.length && r.similar.length) { ids = r.similar.slice(0, 24); note = 'No exact match for “' + form.q.value.trim() + '” — showing similar products.'; }
    else if (r.corrected) note = 'Showing results for “' + r.corrected + '”.';
    smart = {};
    ids.forEach(function (p, i) { smart[p.n] = i + 1; });
    if (note) { hint.textContent = note; hint.hidden = false; }
  }

  function matches(c, s, skip) {
    skip = skip || {};
    if (!skip.q && s.q && smart) { if (!smart[c.n]) return false; }
    else if (!skip.q && s.q) {
      var words = s.q.split(' '); // every word must start a word in the product text
      for (var i = 0; i < words.length; i++) if (c.search.indexOf(' ' + words[i]) === -1) return false;
    }
    if (!skip.dept && s.dept && c.dept !== s.dept) return false;
    if (!skip.cat && s.cat.length && s.cat.indexOf(c.cat) === -1) return false;
    if (!skip.brand && s.brand.length && s.brand.indexOf(c.brand) === -1) return false;
    if (!skip.verified && s.verified && !c.verified) return false;
    if (!skip.price && s.price && !c.price) return false;
    return true;
  }

  var SORTS = {
    featured: function (a, b) { return a.n - b.n; },
    az: function (a, b) { return a.name.localeCompare(b.name) || a.n - b.n; },
    za: function (a, b) { return b.name.localeCompare(a.name) || a.n - b.n; },
    brand: function (a, b) { return a.brandName.localeCompare(b.brandName) || a.name.localeCompare(b.name); },
    cat: function (a, b) { return a.catName.localeCompare(b.catName) || a.name.localeCompare(b.name); },
    price: function (a, b) { return (b.price - a.price) || a.n - b.n; }
  };

  /* ---------- render ---------- */
  function setCount(sel, n, checked) {
    var el = form.querySelector(sel);
    if (!el) return;
    el.textContent = n;
    var lab = el.closest('label');
    if (lab) lab.classList.toggle('is-zero', n === 0 && !checked);
  }

  function apply(opts) {
    opts = opts || {};
    var s = state();

    // Department scopes the category list
    $$('[data-facet="cat"] li', form).forEach(function (li) {
      var inDept = !s.dept || li.getAttribute('data-dept') === s.dept;
      li.hidden = !inDept;
      if (!inDept) { var cb = li.querySelector('input'); if (cb.checked) cb.checked = false; }
    });
    s = state();
    smartRun(s);

    // Filter + sort (catalog order becomes relevance order while searching)
    var shown = 0;
    var sorter = (s.sort === 'featured' && smart) ? function (a, b) { return (smart[a.n] || 999) - (smart[b.n] || 999) || a.n - b.n; } : (SORTS[s.sort] || SORTS.featured);
    cards.slice().sort(sorter).forEach(function (c) {
      var ok = matches(c, s);
      c.el.hidden = !ok;
      if (ok) shown++;
      grid.appendChild(c.el);
    });

    // Faceted counts (each facet ignores its own selection)
    var cc = {}, bc = {}, dc = { '': 0 }, vc = 0, pc = 0;
    cards.forEach(function (c) {
      if (matches(c, s, { cat: 1 })) cc[c.cat] = (cc[c.cat] || 0) + 1;
      if (matches(c, s, { brand: 1 })) bc[c.brand] = (bc[c.brand] || 0) + 1;
      if (matches(c, s, { dept: 1, cat: 1 })) { dc[c.dept] = (dc[c.dept] || 0) + 1; dc['']++; }
      if (matches(c, s, { verified: 1 }) && c.verified) vc++;
      if (matches(c, s, { price: 1 }) && c.price) pc++;
    });
    $$('input[name="cat"]', form).forEach(function (i) { setCount('[data-count="' + i.value + '"]', cc[i.value] || 0, i.checked); });
    $$('input[name="brand"]', form).forEach(function (i) { setCount('[data-facet="brand"] [data-count="' + i.value + '"]', bc[i.value] || 0, i.checked); });
    $$('[data-count-dept]', form).forEach(function (b) { b.textContent = dc[b.getAttribute('data-count-dept')] || 0; });
    setCount('[data-count-flag="verified"]', vc, s.verified);
    setCount('[data-count-flag="price"]', pc, s.price);

    // Result count, empty state
    $$('[data-result-count]').forEach(function (el) { el.textContent = shown; });
    var countP = document.getElementById('cCount');
    if (countP) countP.lastChild.textContent = ' of ' + total + ' products';
    empty.hidden = shown !== 0;

    // Active filter pills
    var pills = [];
    if (s.q) pills.push(['q', '', '“' + form.q.value.trim() + '”']);
    if (s.dept) pills.push(['dept', s.dept, labels.dept[s.dept]]);
    s.cat.forEach(function (v) { pills.push(['cat', v, labels.cat[v]]); });
    s.brand.forEach(function (v) { pills.push(['brand', v, labels.brand[v]]); });
    if (s.verified) pills.push(['verified', '1', 'Verified details']);
    if (s.price) pills.push(['price', '1', 'Price listed']);
    activeList.innerHTML = '';
    pills.forEach(function (p) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button'; b.textContent = p[2]; b.setAttribute('aria-label', 'Remove filter: ' + p[2]);
      b.addEventListener('click', function () { clearOne(p[0], p[1]); });
      li.appendChild(b); activeList.appendChild(li);
    });
    if (pills.length > 1) {
      var li = document.createElement('li'), b = document.createElement('button');
      b.type = 'button'; b.className = 'cactive__clear'; b.textContent = 'Clear all';
      b.addEventListener('click', resetAll);
      li.appendChild(b); activeList.appendChild(li);
    }
    activeCount.hidden = !pills.length;
    activeCount.textContent = pills.length;

    if (!opts.silent) syncUrl(s);
  }

  function clearOne(key, value) {
    if (key === 'q') form.q.value = '';
    else if (key === 'dept') form.querySelector('input[name="dept"][value=""]').checked = true;
    else if (key === 'verified' || key === 'price') form[key].checked = false;
    else {
      var cb = form.querySelector('input[name="' + key + '"][value="' + value + '"]');
      if (cb) cb.checked = false;
    }
    apply();
  }

  function resetAll() { form.reset(); if (brandFind) { brandFind.value = ''; filterBrands(); } setTimeout(apply, 0); }

  /* ---------- URL <-> state ---------- */
  function syncUrl(s) {
    if (!window.history || !history.replaceState) return;
    var p = new URLSearchParams();
    if (s.q) p.set('q', form.q.value.trim());
    if (s.dept) p.set('dept', s.dept);
    if (s.cat.length) p.set('cat', s.cat.join(','));
    if (s.brand.length) p.set('brand', s.brand.join(','));
    if (s.verified) p.set('verified', '1');
    if (s.price) p.set('price', '1');
    if (s.sort !== 'featured') p.set('sort', s.sort);
    var qs = p.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }

  function readUrl() {
    var p;
    try { p = new URLSearchParams(location.search); } catch (e) { return; }
    if (p.get('q')) form.q.value = p.get('q');
    var cats = (p.get('cat') || '').split(',').filter(Boolean);
    var dept = p.get('dept') || '';
    if (!dept && cats.length) { // infer the department from the categories
      var li = form.querySelector('[data-facet="cat"] input[value="' + cats[0] + '"]');
      var d = li && li.closest('li').getAttribute('data-dept');
      if (d && cats.every(function (c) { var x = form.querySelector('[data-facet="cat"] input[value="' + c + '"]'); return x && x.closest('li').getAttribute('data-dept') === d; })) dept = d;
    }
    var r = form.querySelector('input[name="dept"][value="' + dept + '"]');
    if (r) r.checked = true;
    cats.forEach(function (v) { var cb = form.querySelector('input[name="cat"][value="' + v + '"]'); if (cb) cb.checked = true; });
    (p.get('brand') || '').split(',').filter(Boolean).forEach(function (v) { var cb = form.querySelector('input[name="brand"][value="' + v + '"]'); if (cb) cb.checked = true; });
    if (p.get('verified') === '1') form.verified.checked = true;
    if (p.get('price') === '1') form.price.checked = true;
    if (p.get('sort') && SORTS[p.get('sort')]) sortSel.value = p.get('sort');
  }

  /* ---------- brand finder ---------- */
  function filterBrands() {
    var q = (brandFind.value || '').trim().toLowerCase();
    $$('[data-facet="brand"] li', form).forEach(function (li) {
      li.hidden = q && li.getAttribute('data-label').indexOf(q) === -1;
    });
  }
  if (brandFind) {
    brandFind.addEventListener('input', filterBrands);
    brandFind.addEventListener('keydown', function (e) { if (e.key === 'Enter') e.preventDefault(); });
  }

  /* ---------- mobile drawer ---------- */
  function drawer(open) {
    form.setAttribute('data-open', open ? 'true' : 'false');
    openBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    document.body.classList.toggle('is-filtering', open);
    if (open) { var c = document.getElementById('cClose'); if (c) c.focus(); } else openBtn.focus();
  }
  openBtn.addEventListener('click', function () { drawer(true); });
  document.getElementById('cClose').addEventListener('click', function () { drawer(false); });
  document.getElementById('cApply').addEventListener('click', function () {
    drawer(false);
    document.getElementById('browse').scrollIntoView({ behavior: 'smooth' });
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && form.getAttribute('data-open') === 'true') drawer(false); });

  /* ---------- events ---------- */
  var t;
  form.addEventListener('input', function (e) {
    if (e.target === brandFind) return;
    if (e.target === form.q) { clearTimeout(t); t = setTimeout(apply, 140); return; }
  });
  form.addEventListener('change', function (e) { if (e.target !== form.q && e.target !== brandFind) apply(); });
  form.addEventListener('submit', function (e) { e.preventDefault(); apply(); });
  form.addEventListener('reset', function () { setTimeout(apply, 0); });
  $$('[data-reset]').forEach(function (b) { b.addEventListener('click', resetAll); });

  readUrl();
  apply({ silent: true });
})();
