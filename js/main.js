/* =========================================================
   LowKey Smoke Co. — site UI
   Age dialog · nav · open/closed status · reveals · glitch ·
   gallery · lightbox · catalog scroll-spy · contact form
   ========================================================= */
(function () {
  'use strict';
  document.documentElement.classList.remove('no-js');

  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };

  /* ---------- Age verification dialog (page stays visible behind) ---------- */
  var AGE_KEY = 'lk_age_ok';
  var age = $('#age');
  function entered() {
    window.LK_ENTERED = true;
    var h0 = document.getElementById('hero'); if (h0) h0.classList.add('is-entered');
    window.dispatchEvent(new Event('lk:enter'));
    // safety net: if the 3D hero could not start (blocked CDN, old browser) show the static logo
    setTimeout(function () {
      var hero = $('#hero');
      if (hero && !window.LK_HERO_OK) hero.classList.add('hero--fallback', 'is-ready');
      placeFallback();
    }, 3500);
  }
  // static logo sits in the gap between the kicker and the copy, never over the text
  function placeFallback() {
    var hero = $('#hero'), gap = hero && $('.hero__logo-space', hero), fb = hero && $('.hero__fallback', hero);
    if (!gap || !fb) return;
    var hb = hero.getBoundingClientRect(), r = gap.getBoundingClientRect();
    fb.style.top = (r.top - hb.top + r.height / 2) + 'px';
    fb.style.width = Math.max(120, Math.min(hero.clientWidth * 0.64, 560, r.height * 0.9 * 1778 / 1187)) + 'px';
  }
  if ($('#hero')) {
    window.addEventListener('load', placeFallback);
    window.addEventListener('resize', placeFallback);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(placeFallback);
  }
  function verified() {
    try {
      if (Number(localStorage.getItem(AGE_KEY)) > 0) return true;
    } catch (e) {}
    try {
      return document.cookie.split(';').some(function (cookie) {
        return cookie.trim() === AGE_KEY + '=1';
      });
    } catch (e) { return false; }
  }
  function rememberAge() {
    try {
      localStorage.setItem(AGE_KEY, String(Date.now()));
      return;
    } catch (e) {}
    try {
      document.cookie = AGE_KEY + '=1; Path=/; Max-Age=34560000; SameSite=Lax' +
        (location.protocol === 'https:' ? '; Secure' : '');
    } catch (e) {}
  }
  if (!age || verified()) {
    entered();
  } else {
    var lastFocus = document.activeElement;
    age.hidden = false;
    document.body.classList.add('is-locked');
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { if (!window.LK_ENTERED) age.classList.add('is-open'); });
    });
    var yes = $('#ageYes'), no = $('#ageNo');
    setTimeout(function () { if (!window.LK_ENTERED) yes.focus(); }, 60);
    age.addEventListener('keydown', function (e) {           // keep focus inside the dialog
      if (e.key !== 'Tab') return;
      var f = $$('button, a[href]', age).filter(function (el) { return el.offsetParent !== null; });
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
    function dismiss() {
      if (window.LK_ENTERED) return;
      age.classList.remove('is-open');
      document.body.classList.remove('is-locked');
      setTimeout(function () { age.hidden = true; if (lastFocus && lastFocus.focus) lastFocus.focus(); }, 450);
      entered();
    }
    function syncVerification() {
      if (verified()) dismiss();
    }
    yes.addEventListener('click', function () { rememberAge(); dismiss(); });
    no.addEventListener('click', function () { $('#ageDenied').hidden = false; });
    window.addEventListener('pageshow', syncVerification);
    window.addEventListener('storage', function (e) { if (e.key === AGE_KEY) syncVerification(); });
  }

  /* ---------- Nav ---------- */
  var nav = $('#nav');
  if (nav) {
    var onScroll = function () { nav.classList.toggle('is-scrolled', window.scrollY > 30); };
    window.addEventListener('scroll', onScroll, { passive: true }); onScroll();
    var toggle = $('#navToggle'), links = $('#navLinks');
    var setMenu = function (open) {
      links.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', open);
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      document.body.classList.toggle('is-locked', open);
    };
    toggle.addEventListener('click', function () { setMenu(!links.classList.contains('is-open')); });
    $$('a', links).forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });
    var desktopMq = window.matchMedia('(min-width: 901px)');
    var onMq = function (e) { if (e.matches) setMenu(false); };
    if (desktopMq.addEventListener) desktopMq.addEventListener('change', onMq); else desktopMq.addListener(onMq);
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && links.classList.contains('is-open')) toggle.click(); });
  }

  /* ---------- Open / closed (store time: America/Chicago, daily 9–21) ---------- */
  function chicagoNow() {
    try {
      var parts = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Chicago', hour: 'numeric', minute: 'numeric', weekday: 'long', hour12: false }).formatToParts(new Date());
      var o = {}; parts.forEach(function (p) { o[p.type] = p.value; });
      return { h: (parseInt(o.hour, 10) % 24) + parseInt(o.minute, 10) / 60, day: o.weekday };
    } catch (e) { var d = new Date(); return { h: d.getHours() + d.getMinutes() / 60, day: '' }; }
  }
  var now = chicagoNow(), isOpen = now.h >= 9 && now.h < 21;
  $$('[data-open-status]').forEach(function (el) {
    el.classList.toggle('is-closed', !isOpen);
    el.innerHTML = '<i class="dot"></i>' + (isOpen ? 'Open now · until 9 PM' : 'Closed now · opens 9 AM');
  });
  $$('.hours [data-day]').forEach(function (el) { if (el.getAttribute('data-day') === now.day) el.classList.add('is-today'); });

  /* ---------- Reveal on scroll ---------- */
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); } });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    $$('.reveal').forEach(function (el, i) { el.style.transitionDelay = (i % 4) * 70 + 'ms'; io.observe(el); });
  } else { $$('.reveal').forEach(function (el) { el.classList.add('is-in'); }); }

  /* ---------- Random glitch on big headings ---------- */
  var glitches = $$('.glitch');
  if (glitches.length && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    setInterval(function () {
      var el = glitches[Math.floor(Math.random() * glitches.length)];
      el.classList.add('is-glitching');
      setTimeout(function () { el.classList.remove('is-glitching'); }, 160 + Math.random() * 220);
    }, 2600);
  }

  /* ---------- Gallery scroller buttons ---------- */
  $$('[data-gallery]').forEach(function (g) {
    var track = $('.gallery__track', g);
    $$('[data-dir]', g).forEach(function (b) {
      b.addEventListener('click', function () {
        var item = track.firstElementChild; var w = item ? item.getBoundingClientRect().width + 2 : 400;
        track.scrollBy({ left: w * parseInt(b.getAttribute('data-dir'), 10), behavior: 'smooth' });
      });
    });
    track.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight') { e.preventDefault(); $('[data-dir="1"]', g).click(); }
      if (e.key === 'ArrowLeft') { e.preventDefault(); $('[data-dir="-1"]', g).click(); }
    });
  });

  /* ---------- Lightbox ---------- */
  var zoomables = $$('[data-zoom]');
  if (zoomables.length) {
    var lb = document.createElement('div');
    lb.className = 'lightbox'; lb.setAttribute('role', 'dialog'); lb.setAttribute('aria-modal', 'true'); lb.setAttribute('aria-label', 'Photo viewer');
    lb.innerHTML = '<button type="button" aria-label="Close">✕</button><figure><img alt=""><p class="mono"></p></figure>';
    document.body.appendChild(lb);
    var lbImg = $('img', lb), lbCap = $('p', lb), lbClose = $('button', lb), opener = null;
    function close() { lb.classList.remove('is-open'); document.body.classList.remove('is-locked'); if (opener) opener.focus(); }
    zoomables.forEach(function (f) {
      f.setAttribute('tabindex', '0'); f.setAttribute('role', 'button');
      function open() {
        var img = $('img', f); opener = f;
        lbImg.src = f.getAttribute('data-zoom'); lbImg.alt = img ? img.alt : '';
        lbCap.textContent = f.getAttribute('data-caption') || (img ? img.alt : '');
        lb.classList.add('is-open'); document.body.classList.add('is-locked'); lbClose.focus();
      }
      f.addEventListener('click', open);
      f.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
    });
    lbClose.addEventListener('click', close);
    lb.addEventListener('click', function (e) { if (e.target === lb) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && lb.classList.contains('is-open')) close(); });
  }

  /* ---------- Catalog: highlight the category in view ---------- */
  var jumpLinks = $$('.jump a');
  if (jumpLinks.length && 'IntersectionObserver' in window) {
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        jumpLinks.forEach(function (a) {
          var on = a.getAttribute('href') === '#' + e.target.id;
          a.classList.toggle('is-active', on);
          if (on && a.scrollIntoView && a.parentElement.scrollWidth > a.parentElement.clientWidth) {
            a.parentElement.scrollTo({ left: a.offsetLeft - 20, behavior: 'smooth' });
          }
        });
      });
    }, { rootMargin: '-45% 0px -50% 0px' });
    $$('.crow[id]').forEach(function (s) { spy.observe(s); });
  }

  /* ---------- Contact form (front-end; connect a form service to deliver) ---------- */
  var form = $('#contactForm');
  if (form) {
    var status = $('#formStatus');
    try { // prefill from blog CTA links: contact.html?ask=...
      var ask = new URLSearchParams(location.search).get('ask');
      var msg = form.querySelector('textarea[name="message"]');
      if (ask && msg && !msg.value) msg.value = ask.slice(0, 300) + '\n\n';
    } catch (e) {}
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.checkValidity()) { status.textContent = 'Please complete the required fields.'; form.reportValidity && form.reportValidity(); return; }
      var endpoint = form.getAttribute('data-endpoint');
      if (!endpoint) { // TODO: set data-endpoint (Formspree, Netlify Forms, Basin…) once the receiving email is approved
        status.textContent = 'Thanks! For a faster answer call 816-600-2166.'; form.reset(); return;
      }
      status.textContent = 'Sending…';
      fetch(endpoint, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' } })
        .then(function (r) { status.textContent = r.ok ? 'Message sent. We’ll get back to you soon.' : 'Something went wrong — please call 816-600-2166.'; if (r.ok) form.reset(); })
        .catch(function () { status.textContent = 'Something went wrong — please call 816-600-2166.'; });
    });
  }

  /* ---------- Year ---------- */
  $$('[data-year]').forEach(function (el) { el.textContent = new Date().getFullYear(); });
})();
