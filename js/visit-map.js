/* =========================================================
   LowKey Smoke Co. — 3D map & "how to get here"
   MapLibre GL JS + OpenFreeMap vector tiles (no API key).
   • Cinematic fly-in from the KC metro to the store (pitch 62°)
   • 3D buildings, neon highways, a rising gold light beacon
   • Route picker: animated driving route from each served city
     (OSRM public router; falls back to an arc if offline)
   ========================================================= */
(function () {
  'use strict';
  var el = document.getElementById('map');
  if (!el) return;
  var wrap = el.parentElement;

  var STORE = [-94.3616, 38.9233];            // 602 Rte 291 · Valle Vista Shopping Center (291 Hwy & Chipman Rd)
  var ADDRESS = "602 Rte 291, Lee's Summit, MO 64086";
  var DEST = encodeURIComponent('LowKey Smoke Co., ' + ADDRESS);
  var ORIGINS = {
    'downtown':     { name: "Downtown Lee's Summit", q: "Downtown Lee's Summit, MO", c: [-94.3822, 38.9108] },
    'blue-springs': { name: 'Blue Springs',          q: 'Blue Springs, MO',          c: [-94.2816, 39.0170] },
    'independence': { name: 'Independence',          q: 'Independence, MO',          c: [-94.4155, 39.0911] },
    'raytown':      { name: 'Raytown',               q: 'Raytown, MO',               c: [-94.4636, 39.0086] },
    'greenwood':    { name: 'Greenwood',             q: 'Greenwood, MO',             c: [-94.3438, 38.8517] },
    'kansas-city':  { name: 'Kansas City',           q: 'Kansas City, MO',           c: [-94.5786, 39.0997] }
  };
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var narrow = window.matchMedia('(max-width: 900px)').matches;
  var info = document.getElementById('routeInfo');
  var replay = document.getElementById('mapReplay');
  var routeButtons = document.querySelectorAll('.routes button[data-origin]');
  var map, loaded = false, loadTimeout;

  function showDirections(origin, message, label) {
    var link = document.createElement('a');
    link.href = 'https://www.google.com/maps/dir/?api=1&origin=' + encodeURIComponent(origin.q) + '&destination=' + DEST + '&travelmode=driving';
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = label;
    info.textContent = message;
    info.appendChild(link);
  }
  routeButtons.forEach(function (button) {
    button.addEventListener('click', function () {
      var key = button.getAttribute('data-origin');
      if (loaded) showRoute(key, button);
      else showDirections(ORIGINS[key], '', 'Directions from ' + ORIGINS[key].name + ' →');
    });
  });

  function failover(why) {
    if (wrap.classList.contains('map--fallback')) return;
    if (why) console.warn('[map] fallback:', why);
    clearTimeout(loadTimeout);
    wrap.classList.add('map--fallback', 'map-ready');
    if (map) map.remove();
    if (replay) replay.hidden = true;
    el.innerHTML = '<iframe title="LowKey Smoke Co. on Google Maps" loading="lazy" referrerpolicy="no-referrer-when-downgrade" ' +
      'src="https://www.google.com/maps?q=' + DEST + '&output=embed"></iframe>';
  }
  if (!window.maplibregl) { failover('maplibre not loaded'); return; }

  /* ---------- custom black & gold style on OpenFreeMap tiles ---------- */
  var GOLD = '#d4af37', NEON = '#ffcf4a';
  var roadW = function (base) { return ['interpolate', ['exponential', 1.6], ['zoom'], 8, base * 0.35, 13, base, 18, base * 7]; };
  var cls = function (list) { return ['match', ['get', 'class'], list, true, false]; };
  var style = {
    version: 8,
    glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
    sources: {
      omt: { type: 'vector', url: 'https://tiles.openfreemap.org/planet',
             attribution: '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a> © <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' }
    },
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#040404' } },
      { id: 'landcover', type: 'fill', source: 'omt', 'source-layer': 'landcover', paint: { 'fill-color': '#0a0c08', 'fill-opacity': 0.7 } },
      { id: 'park', type: 'fill', source: 'omt', 'source-layer': 'park', paint: { 'fill-color': '#0b0f0a', 'fill-opacity': 0.8 } },
      { id: 'landuse', type: 'fill', source: 'omt', 'source-layer': 'landuse', paint: { 'fill-color': '#080807', 'fill-opacity': 0.8 } },
      { id: 'water', type: 'fill', source: 'omt', 'source-layer': 'water', paint: { 'fill-color': '#06111a' } },
      { id: 'waterway', type: 'line', source: 'omt', 'source-layer': 'waterway', paint: { 'line-color': '#0c2333', 'line-width': 1 } },
      { id: 'rail', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['rail', 'transit']),
        paint: { 'line-color': '#2a2a2a', 'line-width': 1, 'line-dasharray': [3, 3] } },
      { id: 'road-minor', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['minor', 'service', 'track']),
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#24211b', 'line-width': roadW(0.9) } },
      { id: 'road-mid', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['secondary', 'tertiary']),
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#4d401d', 'line-width': roadW(1.3) } },
      { id: 'road-main-glow', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['primary', 'trunk', 'motorway']),
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': NEON, 'line-width': roadW(5), 'line-blur': 6, 'line-opacity': 0.22 } },
      { id: 'road-main', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['primary', 'trunk']),
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#b8922e', 'line-width': roadW(1.7) } },
      { id: 'road-motorway', type: 'line', source: 'omt', 'source-layer': 'transportation', filter: cls(['motorway']),
        layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': NEON, 'line-width': roadW(2) } },
      { id: 'buildings', type: 'fill-extrusion', source: 'omt', 'source-layer': 'building', minzoom: 13,
        paint: {
          'fill-extrusion-color': ['interpolate', ['linear'], ['coalesce', ['get', 'render_height'], 5], 0, '#121110', 20, '#1c1913', 60, '#2a2416'],
          'fill-extrusion-height': ['interpolate', ['linear'], ['zoom'], 13, 0, 14.5, ['coalesce', ['get', 'render_height'], 5]],
          'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
          'fill-extrusion-opacity': 0.92 } },
      { id: 'road-label', type: 'symbol', source: 'omt', 'source-layer': 'transportation_name', minzoom: 13,
        layout: { 'symbol-placement': 'line', 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': ['Noto Sans Regular'],
                  'text-size': 11, 'text-letter-spacing': 0.08, 'text-transform': 'uppercase' },
        paint: { 'text-color': '#8f7b44', 'text-halo-color': '#000', 'text-halo-width': 1.4 } },
      { id: 'road-ref', type: 'symbol', source: 'omt', 'source-layer': 'transportation_name', minzoom: 9,
        filter: ['all', ['has', 'ref'], cls(['motorway', 'trunk', 'primary'])],
        layout: { 'symbol-placement': 'line', 'symbol-spacing': 400, 'text-field': ['get', 'ref'], 'text-font': ['Noto Sans Regular'], 'text-size': 12, 'text-rotation-alignment': 'viewport' },
        paint: { 'text-color': '#000', 'text-halo-color': NEON, 'text-halo-width': 3 } },
      { id: 'place', type: 'symbol', source: 'omt', 'source-layer': 'place', filter: ['match', ['get', 'class'], ['city', 'town', 'village', 'suburb'], true, false],
        layout: { 'text-field': ['coalesce', ['get', 'name:latin'], ['get', 'name']], 'text-font': ['Noto Sans Regular'], 'text-transform': 'uppercase',
                  'text-letter-spacing': 0.22, 'text-size': ['interpolate', ['linear'], ['zoom'], 8, 11, 14, 15] },
        paint: { 'text-color': '#d9d3c4', 'text-halo-color': '#000', 'text-halo-width': 1.6 } }
    ]
  };

  var startView = { center: [-94.43, 39.0], zoom: narrow ? 8.6 : 9.3, pitch: 0, bearing: 0 };
  try {
    map = new maplibregl.Map(Object.assign({
      container: el, style: style,
      maxPitch: 75, attributionControl: false, cooperativeGestures: true, fadeDuration: 120
    }, startView));
  } catch (e) { failover(e.message); return; }

  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');
  map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-left');
  var errors = 0;
  map.on('error', function (e) { errors++; if (!loaded && errors > 6) failover(e && e.error && e.error.message); });
  loadTimeout = setTimeout(function () { if (!loaded) failover('timeout'); }, 8000);

  /* ---------- helpers ---------- */
  function square(c, d) { // small polygon around a point (degrees)
    var dx = d / Math.cos(c[1] * Math.PI / 180);
    return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [[[c[0] - dx, c[1] - d], [c[0] + dx, c[1] - d], [c[0] + dx, c[1] + d], [c[0] - dx, c[1] + d], [c[0] - dx, c[1] - d]]] } };
  }
  function line(coords) { return { type: 'Feature', geometry: { type: 'LineString', coordinates: coords } }; }
  function haversine(a, b) {
    var R = 3958.8, toR = Math.PI / 180, dLat = (b[1] - a[1]) * toR, dLon = (b[0] - a[0]) * toR;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) + Math.cos(a[1] * toR) * Math.cos(b[1] * toR) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.sqrt(h));
  }
  function arc(a, b) {
    var mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, dx = b[0] - a[0], dy = b[1] - a[1];
    var cx = mx - dy * 0.18, cy = my + dx * 0.18, pts = [];
    for (var i = 0; i <= 80; i++) { var t = i / 80, u = 1 - t; pts.push([u * u * a[0] + 2 * u * t * cx + t * t * b[0], u * u * a[1] + 2 * u * t * cy + t * t * b[1]]); }
    return pts;
  }
  function crownSVG() { return '<img class="pin__crown" src="assets/crown.png" alt="" width="34" height="28">'; }

  /* ---------- store layers, beacon, pin ---------- */
  var beaconH = 0, pulse = 0;
  map.on('load', function () {
    clearTimeout(loadTimeout);
    loaded = true;
    if (replay) replay.disabled = false;
    wrap.classList.add('map-ready');
    map.addSource('store', { type: 'geojson', data: { type: 'Feature', geometry: { type: 'Point', coordinates: STORE } } });
    map.addSource('beacon', { type: 'geojson', data: { type: 'FeatureCollection', features: [square(STORE, 0.00011)] } });
    map.addSource('beacon-halo', { type: 'geojson', data: { type: 'FeatureCollection', features: [square(STORE, 0.00028)] } });
    map.addSource('route', { type: 'geojson', lineMetrics: true, data: line([STORE, STORE]) });
    map.addSource('origin', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });

    map.addLayer({ id: 'store-pulse', type: 'circle', source: 'store', paint: { 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': NEON, 'circle-stroke-width': 1.5, 'circle-radius': 10, 'circle-stroke-opacity': 0.8, 'circle-pitch-alignment': 'map' } });
    map.addLayer({ id: 'store-pulse-2', type: 'circle', source: 'store', paint: { 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': GOLD, 'circle-stroke-width': 1, 'circle-radius': 10, 'circle-stroke-opacity': 0.6, 'circle-pitch-alignment': 'map' } });
    map.addLayer({ id: 'store-core', type: 'circle', source: 'store', paint: { 'circle-color': NEON, 'circle-radius': 5, 'circle-blur': 0.4, 'circle-pitch-alignment': 'map' } });
    map.addLayer({ id: 'route-glow', type: 'line', source: 'route', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': NEON, 'line-width': 14, 'line-blur': 10, 'line-opacity': 0.45 } });
    map.addLayer({ id: 'route-line', type: 'line', source: 'route', layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-width': 4, 'line-gradient': ['interpolate', ['linear'], ['line-progress'], 0, '#ff2bd6', 0.5, '#ffcf4a', 1, '#fff3cf'] } });
    map.addLayer({ id: 'origin-dot', type: 'circle', source: 'origin', paint: { 'circle-color': '#ff2bd6', 'circle-radius': 6, 'circle-stroke-color': '#000', 'circle-stroke-width': 2 } });
    map.addLayer({ id: 'origin-label', type: 'symbol', source: 'origin', layout: { 'text-field': ['get', 'name'], 'text-font': ['Noto Sans Regular'], 'text-size': 13, 'text-offset': [0, 1.4], 'text-transform': 'uppercase', 'text-letter-spacing': 0.15 }, paint: { 'text-color': '#fff', 'text-halo-color': '#000', 'text-halo-width': 2 } });
    map.addLayer({ id: 'beacon-halo', type: 'fill-extrusion', source: 'beacon-halo', paint: { 'fill-extrusion-color': NEON, 'fill-extrusion-height': 0, 'fill-extrusion-opacity': 0.18 } });
    map.addLayer({ id: 'beacon', type: 'fill-extrusion', source: 'beacon', paint: { 'fill-extrusion-color': NEON, 'fill-extrusion-height': 0, 'fill-extrusion-opacity': 0.9 } });

    var pinEl = document.createElement('div');
    pinEl.className = 'pin';
    pinEl.innerHTML = crownSVG() + '<div class="pin__label"><b>LOWKEY SMOKE CO.</b><small>602 RTE 291 · OPEN 10–9</small></div><div class="pin__stem"></div>';
    new maplibregl.Marker({ element: pinEl, anchor: 'bottom' }).setLngLat(STORE).addTo(map);

    // animated pulse rings + beacon height
    if (!reduce) (function tick() {
      requestAnimationFrame(tick);
      if (document.hidden) return;
      pulse = (pulse + 0.008) % 1;
      var p2 = (pulse + 0.5) % 1;
      map.setPaintProperty('store-pulse', 'circle-radius', 8 + pulse * 46);
      map.setPaintProperty('store-pulse', 'circle-stroke-opacity', 0.9 * (1 - pulse));
      map.setPaintProperty('store-pulse-2', 'circle-radius', 8 + p2 * 46);
      map.setPaintProperty('store-pulse-2', 'circle-stroke-opacity', 0.7 * (1 - p2));
      var flick = Math.random() < 0.015 ? 0.25 : 0.9;
      map.setPaintProperty('beacon', 'fill-extrusion-height', beaconH);
      map.setPaintProperty('beacon-halo', 'fill-extrusion-height', beaconH * 0.92);
      map.setPaintProperty('beacon', 'fill-extrusion-opacity', beaconH ? flick : 0);
    })();

    startWhenVisible();
  });

  /* ---------- cinematic intro + slow orbit ---------- */
  var orbiting = false, userMoved = false, introPlayed = false, beaconFrame;
  function riseBeacon() {
    if (reduce) {
      map.setPaintProperty('beacon', 'fill-extrusion-height', 140);
      map.setPaintProperty('beacon-halo', 'fill-extrusion-height', 129);
      return;
    }
    var t0 = performance.now();
    (function up(now) {
      var t = Math.min(1, (now - t0) / 650);
      beaconH = 140 * (1 - Math.pow(1 - t, 3));
      if (t < 1) beaconFrame = requestAnimationFrame(up);
    })(t0);
  }
  function orbit() {
    if (orbiting || reduce) return; orbiting = true;
    (function spin() {
      if (!orbiting) return;
      map.setBearing(map.getBearing() - 0.04);
      requestAnimationFrame(spin);
    })();
  }
  function stopOrbit() { orbiting = false; }
  ['mousedown', 'touchstart', 'wheel', 'dragstart'].forEach(function (ev) { map.on(ev, function () { userMoved = true; stopOrbit(); }); });

  function finishIntro() {
    riseBeacon();
    if (!userMoved) orbit();
  }

  function intro() {
    introPlayed = true;
    stopOrbit();
    var target = { center: STORE, zoom: narrow ? 15.6 : 16.4, pitch: 62, bearing: -28 };
    if (reduce) { map.jumpTo(target); riseBeacon(); return; }
    map.once('moveend', finishIntro);
    map.flyTo(Object.assign({ duration: 2600, curve: 1.6, offset: narrow ? [0, -60] : [140, 0] }, target));
  }
  function startWhenVisible() {
    if (!('IntersectionObserver' in window)) { intro(); return; }
    var io = new IntersectionObserver(function (en) {
      if (!en[0].isIntersecting) return;
      io.disconnect();
      if (!introPlayed && !userMoved) intro();
    }, { threshold: 0.15 });
    io.observe(el);
  }

  /* ---------- routes ---------- */
  var cache = {}, animId = 0;
  function fetchRoute(key) {
    if (cache[key]) return Promise.resolve(cache[key]);
    var o = ORIGINS[key];
    var url = 'https://router.project-osrm.org/route/v1/driving/' + o.c[0] + ',' + o.c[1] + ';' + STORE[0] + ',' + STORE[1] + '?overview=full&geometries=geojson';
    var ctrl = window.AbortController ? new AbortController() : null;
    var to = setTimeout(function () { if (ctrl) ctrl.abort(); }, 3000);
    return fetch(url, ctrl ? { signal: ctrl.signal } : {})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        clearTimeout(to);
        var r = j.routes && j.routes[0]; if (!r) throw new Error('no route');
        return (cache[key] = { coords: r.geometry.coordinates, miles: r.distance / 1609.34, mins: r.duration / 60, exact: true });
      })
      .catch(function () {
        clearTimeout(to);
        return (cache[key] = { coords: arc(o.c, STORE), miles: haversine(o.c, STORE), mins: null, exact: false });
      });
  }
  function drawProgress(coords, id) {
    if (reduce) { map.getSource('route').setData(line(coords)); return; }
    var t0 = performance.now(), dur = 1050;
    var cum = [0]; for (var i = 1; i < coords.length; i++) cum.push(cum[i - 1] + Math.hypot(coords[i][0] - coords[i - 1][0], coords[i][1] - coords[i - 1][1]));
    var total = cum[cum.length - 1] || 1;
    (function step(now) {
      if (id !== animId) return;
      var t = Math.min(1, (now - t0) / dur), e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2, d = e * total;
      var out = [coords[0]], k = 1;
      while (k < coords.length && cum[k] <= d) { out.push(coords[k]); k++; }
      if (k < coords.length) { var f = (d - cum[k - 1]) / ((cum[k] - cum[k - 1]) || 1); out.push([coords[k - 1][0] + (coords[k][0] - coords[k - 1][0]) * f, coords[k - 1][1] + (coords[k][1] - coords[k - 1][1]) * f]); }
      if (out.length < 2) out.push(coords[0]);
      map.getSource('route').setData(line(out));
      if (t < 1) requestAnimationFrame(step);
    })(t0);
  }
  function showRoute(key, btn) {
    var id = ++animId;
    stopOrbit(); userMoved = true;
    routeButtons.forEach(function (b) { b.classList.toggle('is-active', b === btn); b.setAttribute('aria-pressed', b === btn); });
    var o = ORIGINS[key];
    info.textContent = '// Calculating route from ' + o.name + '…';
    fetchRoute(key).then(function (r) {
      if (id !== animId) return;
      map.getSource('origin').setData({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: { name: o.name }, geometry: { type: 'Point', coordinates: o.c } }] });
      var b = new maplibregl.LngLatBounds(r.coords[0], r.coords[0]);
      r.coords.forEach(function (c) { b.extend(c); });
      var pad = narrow ? { top: 70, bottom: Math.round(window.innerHeight * 0.42), left: 30, right: 30 } : { top: 90, bottom: 90, left: 460, right: 90 };
      var bearing = Math.atan2(STORE[0] - o.c[0], STORE[1] - o.c[1]) * 180 / Math.PI;
      map.fitBounds(b, { padding: pad, pitch: 52, bearing: bearing * 0.35, duration: reduce ? 0 : 950 });
      drawProgress(r.coords, id);
      var description = r.exact
        ? r.miles.toFixed(1) + ' mi · about ' + Math.max(1, Math.round(r.mins)) + ' min drive. '
        : 'About ' + r.miles.toFixed(1) + ' mi as the crow flies. ';
      showDirections(o, description, 'Navigate →');
    });
  }
  if (replay) replay.addEventListener('click', function () {
    if (!loaded) return;
    animId++;
    map.getSource('route').setData(line([STORE, STORE]));
    map.getSource('origin').setData({ type: 'FeatureCollection', features: [] });
    routeButtons.forEach(function (b) { b.classList.remove('is-active'); b.setAttribute('aria-pressed', 'false'); });
    stopOrbit();
    map.off('moveend', finishIntro);
    cancelAnimationFrame(beaconFrame);
    map.jumpTo(startView);
    info.textContent = ''; userMoved = false;
    beaconH = 0; intro();
  });
})();
