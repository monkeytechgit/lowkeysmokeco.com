/* =========================================================
   LowKey Smoke Co. — Hero 3D logo
   • Real extruded 3D logo (Three.js ExtrudeGeometry from the traced
     vector logo) with gold metal + white lacquer materials.
   • Falls from above, bounces, puff of smoke, then the neon contour
     turns on flickering like a failing tube.
   • Cursor: logo tilts toward the pointer and a light follows it
     across the metal. Touch: device tilt (when available) + idle sway.
   • Classic <script> (UMD) build: no ES modules, works from any host.
   Requires: three.min.js (r158), gsap.min.js, logo-shapes.js
   ========================================================= */
(function () {
  'use strict';

  var hero = document.getElementById('hero');
  if (!hero) return;
  var canvas = document.getElementById('heroCanvas');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var coarse = window.matchMedia('(pointer: coarse)').matches;

  function fallback(reason) {
    if (reason) console.warn('[hero3d] fallback:', reason);
    hero.classList.add('hero--fallback', 'is-ready');
    window.LK_HERO_OK = true;
  }
  if (!window.THREE || !window.LK_LOGO) { fallback('missing THREE or logo data'); return; }

  var THREE = window.THREE;
  var CONFIG = {
    neon: 0xffc93c,        // neon contour color
    neonCore: 0xfff3cf,    // hot core of the tube
    depth: 0.34,           // extrusion depth (logo width = 6)
    minLight: 0.55,        // how readable the logo stays when the neon is off
  };

  /* ---------- renderer / scene ---------- */
  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch (e) { fallback(e.message); return; }
  if (!renderer.getContext()) { fallback('no context'); return; }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, coarse ? 1.75 : 2));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  camera.position.set(0, 0, 13);
  var camBase = camera.position.clone();

  /* ---------- studio environment for the metal reflections ---------- */
  (function buildEnv() {
    var env = new THREE.Scene();
    env.add(new THREE.Mesh(new THREE.BoxGeometry(12, 12, 12), new THREE.MeshBasicMaterial({ color: 0x0b0a08, side: THREE.BackSide })));
    function panel(w, h, color, k, x, y, z) {
      var m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
        new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k), side: THREE.DoubleSide }));
      m.position.set(x, y, z); m.lookAt(0, 0, 0); env.add(m);
    }
    panel(7, 1.4, 0xfff4e0, 4.0, 0, 5, 2.5);     // top softbox
    panel(1.3, 6, 0xffd585, 2.6, -5, 0.5, 2);    // warm strip left
    panel(1.3, 6, 0xffffff, 1.8, 5, -0.4, 2);    // cool strip right
    panel(9, 0.5, 0xffb340, 2.2, 0, -4.8, -1);   // gold floor bounce
    panel(3, 3, 0xffffff, 1.2, 0, 0.6, 5.5);     // front fill
    var pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(env, 0.03).texture;
    pmrem.dispose();
  })();

  /* ---------- groups: root (layout) → drop (fall) → tilt (cursor) ---------- */
  var root = new THREE.Group(), drop = new THREE.Group(), tilt = new THREE.Group();
  root.add(drop); drop.add(tilt); scene.add(root);

  /* ---------- extruded logo ---------- */
  var L = window.LK_LOGO, LW = L.w, LH = L.h;
  function v2(p) { return new THREE.Vector2(p[0], p[1]); }
  var goldShapes = [], whiteShapes = [];
  L.shapes.forEach(function (sh) {
    var s = new THREE.Shape(sh.o.map(v2));
    sh.h.forEach(function (h) { s.holes.push(new THREE.Path(h.map(v2))); });
    (sh.c === 'gold' ? goldShapes : whiteShapes).push(s);
  });
  var EX = { depth: CONFIG.depth, steps: 1, curveSegments: 1, bevelEnabled: true,
             bevelThickness: 0.035, bevelSize: 0.012, bevelOffset: 0, bevelSegments: 3 };
  var goldGeo = new THREE.ExtrudeGeometry(goldShapes, EX);
  var whiteGeo = new THREE.ExtrudeGeometry(whiteShapes, EX);
  goldGeo.translate(0, 0, -CONFIG.depth); whiteGeo.translate(0, 0, -CONFIG.depth);

  var M = {
    white: new THREE.MeshPhysicalMaterial({ color: 0xf6f2e9, roughness: 0.28, metalness: 0.0, clearcoat: 0.9, clearcoatRoughness: 0.18,
                                            emissive: 0xfff3dc, emissiveIntensity: 0.1 }),
    gold:  new THREE.MeshPhysicalMaterial({ color: 0xe3ba4c, roughness: 0.24, metalness: 1.0, clearcoat: 0.5, clearcoatRoughness: 0.25,
                                            emissive: 0xffb020, emissiveIntensity: 0.0 }),
    side:  new THREE.MeshStandardMaterial({ color: 0xb98f2c, roughness: 0.34, metalness: 1.0,
                                            emissive: 0xff9f10, emissiveIntensity: 0.0 }),
  };
  var WHITE = new THREE.Color(0xf6f2e9);
  var goldMesh = new THREE.Mesh(goldGeo, [M.gold, M.side]);
  var whiteMesh = new THREE.Mesh(whiteGeo, [M.white, M.side]);
  tilt.add(goldMesh, whiteMesh);

  /* ---------- neon contour textures (generated, no image files) ---------- */
  var PAD = 0.45, K = coarse ? 200 : 280;
  var TW = LW + PAD * 2, TH = LH + PAD * 2;
  var cw = Math.round(TW * K), ch = Math.round(TH * K);

  function tracePaths(ctx, k, pad) {
    ctx.beginPath();
    L.shapes.forEach(function (sh) {
      [sh.o].concat(sh.h).forEach(function (poly) {
        for (var i = 0; i < poly.length; i++) {
          var x = (poly[i][0] + LW / 2 + pad) * k, y = (LH / 2 - poly[i][1] + pad) * k;
          if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        }
        ctx.closePath();
      });
    });
  }
  var ring = document.createElement('canvas'); ring.width = cw; ring.height = ch;
  (function () {
    var c = ring.getContext('2d');
    c.lineJoin = 'round'; c.lineCap = 'round';
    c.fillStyle = c.strokeStyle = '#fff';
    tracePaths(c, K, PAD); c.fill('evenodd'); c.lineWidth = 2 * 0.078 * K; c.stroke();
    c.globalCompositeOperation = 'destination-out';
    tracePaths(c, K, PAD); c.fill('evenodd'); c.lineWidth = 2 * 0.05 * K; c.stroke();
  })();
  function lumCanvas(w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; var x = c.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, w, h); return [c, x]; }
  var tubeC = lumCanvas(cw, ch); tubeC[1].drawImage(ring, 0, 0);
  var gw = Math.round(cw / 2), gh = Math.round(ch / 2);
  var glowC = lumCanvas(gw, gh);
  (function () {
    var x = glowC[1], off = gw + 100;
    x.globalCompositeOperation = 'lighter';
    [[8, 0.9], [22, 0.8], [55, 0.75]].forEach(function (b) {
      x.shadowColor = 'rgba(255,255,255,' + b[1] + ')';
      x.shadowBlur = b[0] * (K / 280); x.shadowOffsetX = off;
      x.drawImage(ring, -off, 0, gw, gh);
    });
  })();
  function canvasTex(c) { var t = new THREE.CanvasTexture(c); t.anisotropy = renderer.capabilities.getMaxAnisotropy(); return t; }
  var tubeTex = canvasTex(tubeC[0]), glowTex = canvasTex(glowC[0]);

  var plane = new THREE.PlaneGeometry(TW, TH);
  function additive(map, color) {
    return new THREE.MeshBasicMaterial({ color: color, alphaMap: map, transparent: true, opacity: 0, depthWrite: false,
                                         blending: THREE.AdditiveBlending, toneMapped: false });
  }
  var glowMat = additive(glowTex, CONFIG.neon), tubeMat = additive(tubeTex, CONFIG.neon), coreMat = additive(tubeTex, CONFIG.neonCore);
  var magMat = additive(tubeTex, 0xff2bd6), cyaMat = additive(tubeTex, 0x00f0ff);
  function addPlane(mat, z, parent, scale) { var m = new THREE.Mesh(plane, mat); m.position.z = z; if (scale) m.scale.setScalar(scale); (parent || tilt).add(m); return m; }
  addPlane(glowMat, -CONFIG.depth * 0.7);
  addPlane(tubeMat, -CONFIG.depth * 0.45);
  addPlane(coreMat, -CONFIG.depth * 0.44);
  var mag = addPlane(magMat, -CONFIG.depth * 0.5), cya = addPlane(cyaMat, -CONFIG.depth * 0.5);

  /* ---------- lights ---------- */
  scene.add(new THREE.AmbientLight(0xffffff, 0.35));
  var key = new THREE.DirectionalLight(0xfff3e0, 1.4); key.position.set(-3, 4, 7); scene.add(key);
  var rim = new THREE.DirectionalLight(0xffc35a, 0.6); rim.position.set(4, -2, -3); scene.add(rim);
  var cursorLight = new THREE.PointLight(0xfff0d2, 0, 0, 2); cursorLight.position.set(0, 0, 3); scene.add(cursorLight);
  var neonLight = new THREE.PointLight(0xffb43a, 0, 0, 2); scene.add(neonLight);

  scene.fog = new THREE.Fog(0x000000, 10, 34);

  /* ---------- smoke puffs (impact burst + a few front wisps) ---------- */
  function puffTexture() {
    var c = document.createElement('canvas'); c.width = c.height = 128;
    var x = c.getContext('2d');
    for (var i = 0; i < 28; i++) {
      var r = 12 + Math.random() * 30, px = 64 + (Math.random() - 0.5) * 60, py = 64 + (Math.random() - 0.5) * 60;
      var g = x.createRadialGradient(px, py, 0, px, py, r);
      g.addColorStop(0, 'rgba(255,255,255,0.2)'); g.addColorStop(1, 'rgba(255,255,255,0)');
      x.fillStyle = g; x.fillRect(0, 0, 128, 128);
    }
    x.globalCompositeOperation = 'destination-in';
    var m = x.createRadialGradient(64, 64, 8, 64, 64, 64);
    m.addColorStop(0, 'rgba(0,0,0,1)'); m.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = m; x.fillRect(0, 0, 128, 128);
    var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }
  var puffTex = puffTexture();
  var smokeGray = new THREE.Color(0xb3ada2), neonCol = new THREE.Color(CONFIG.neon);
  var puffs = [];
  function rand(a, b) { return a + Math.random() * (b - a); }
  function makePuff(u) {
    var s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffTex, transparent: true, depthWrite: false, opacity: 0, color: smokeGray.clone(), fog: false }));
    s.userData = u; s.material.rotation = rand(0, 6.28); return s;
  }
  function resetWisp(s, initial) {
    var u = s.userData;
    u.life = rand(9, 16); u.age = initial ? rand(0, u.life) : 0; u.base = rand(0.05, 0.11);
    u.vx = rand(0.08, 0.25) * (Math.random() < 0.5 ? -1 : 1); u.vy = rand(0.05, 0.15); u.vr = rand(-0.1, 0.1);
    u.size = rand(3, 6); u.grow = rand(0.08, 0.2);
    s.position.set(rand(-8, 8), rand(-3.5, 1), rand(1, 4));
  }
  for (var i = 0; i < (coarse ? 6 : 10); i++) { var w = makePuff({ kind: 'wisp' }); resetWisp(w, true); scene.add(w); puffs.push(w); }

  function smokeBurst() {
    var y = -LH * 0.45;
    for (var i = 0; i < (coarse ? 16 : 26); i++) {
      var dir = Math.random() < 0.5 ? -1 : 1;
      var s = makePuff({ kind: 'burst', age: 0, life: rand(1.8, 3.6), base: rand(0.25, 0.45),
                         vx: dir * rand(0.8, 3.4), vy: rand(0.15, 1.0), vr: rand(-0.7, 0.7), size: rand(0.9, 2), grow: rand(1.5, 2.8) });
      s.position.set(rand(-LW * 0.42, LW * 0.42), y + rand(-0.2, 0.3), rand(-0.6, 0.9));
      root.add(s); puffs.push(s);
    }
  }
  function updatePuffs(dt, n) {
    for (var i = puffs.length - 1; i >= 0; i--) {
      var s = puffs[i], u = s.userData;
      u.age += dt;
      var t = u.age / u.life;
      if (t >= 1) {
        if (u.kind === 'wisp') { resetWisp(s, false); continue; }
        s.parent.remove(s); s.material.dispose(); puffs.splice(i, 1); continue;
      }
      if (u.kind === 'burst') { u.vx *= 0.97; u.vy *= 0.985; }
      s.position.x += u.vx * dt; s.position.y += u.vy * dt;
      s.material.rotation += u.vr * dt;
      var size = u.size + u.grow * u.age; s.scale.set(size, size, 1);
      var fade = u.kind === 'burst' ? Math.pow(1 - t, 1.6) * Math.min(1, u.age * 8) : Math.sin(Math.PI * t);
      s.material.opacity = u.base * fade * (0.75 + 0.4 * n);
      s.material.color.copy(smokeGray).lerp(neonCol, 0.3 * n);
    }
  }

  /* ---------- neon state & failing-tube flicker ---------- */
  var neon = { v: 0, glitch: 0 }, timers = [];
  function playSteps(steps, done) {
    var i = 0;
    (function next() {
      if (i >= steps.length) { if (done) done(); return; }
      var s = steps[i++]; neon.v = s[0]; neon.glitch = s[2] || 0;
      timers.push(setTimeout(next, s[1]));
    })();
  }
  function ignite() {
    playSteps([[1, 50], [0, 130], [0.7, 40, 1], [0, 280], [1, 70], [0, 60], [1, 35, 1], [0, 450], [0.5, 50],
               [0, 90], [1, 110], [0.15, 70, 1], [1, 220], [0.3, 40], [1, 10]], function () {
      hero.classList.add('is-ready'); scheduleFault();
    });
  }
  function scheduleFault() {
    timers.push(setTimeout(function () {
      var steps = [], blips = 2 + Math.floor(Math.random() * 4);
      for (var i = 0; i < blips; i++) {
        steps.push([Math.random() < 0.7 ? 0 : 0.35, rand(30, 110), Math.random() < 0.5 ? 1 : 0]);
        steps.push([1, rand(30, 120)]);
      }
      if (Math.random() < 0.18) steps.splice(1, 0, [0, rand(400, 900)]);
      playSteps(steps, function () { neon.v = 1; scheduleFault(); });
    }, rand(2800, 7000)));
  }
  function glitchNow() {
    if (!landed) return;
    playSteps([[0, 60, 1], [1, 50, 1], [0.2, 70, 1], [1, 40]], function () { neon.v = 1; });
  }

  /* ---------- layout: fit the logo between the kicker and the copy ---------- */
  var visH = 1, visW = 1, scaleNow = 1;
  function layout() {
    var w = hero.clientWidth, h = hero.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
    visH = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.position.z;
    visW = visH * camera.aspect;

    var hb = hero.getBoundingClientRect();
    var top = 0.16 * h, bottom = 0.62 * h;
    var kick = hero.querySelector('.hero__kicker'), copy = hero.querySelector('.hero__copy');
    if (kick) top = kick.getBoundingClientRect().bottom - hb.top + h * 0.02;
    if (copy) bottom = copy.getBoundingClientRect().top - hb.top - h * 0.015;
    if (bottom - top < h * 0.22) { top = h * 0.12; bottom = Math.max(bottom, h * 0.42); }

    var px2w = visH / h;
    var boxH = (bottom - top) * px2w, boxW = visW * (w < 700 ? 0.94 : 0.62);
    scaleNow = Math.min(boxH / (LH + 0.25), boxW / (LW + 0.25));
    root.scale.setScalar(scaleNow);
    root.position.y = (h / 2 - (top + bottom) / 2) * px2w;
  }
  window.addEventListener('resize', layout);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);

  /* ---------- pointer / device tilt ---------- */
  var pointer = { x: 0, y: 0, active: 0 };
  hero.addEventListener('pointermove', function (e) {
    var r = hero.getBoundingClientRect();
    pointer.x = ((e.clientX - r.left) / r.width) * 2 - 1;
    pointer.y = ((e.clientY - r.top) / r.height) * 2 - 1;
    pointer.active = 1;
  }, { passive: true });
  hero.addEventListener('pointerleave', function () { pointer.active = 0; });
  hero.addEventListener('pointerdown', function (e) { if (!e.target.closest('a,button')) glitchNow(); });
  window.addEventListener('deviceorientation', function (e) {
    if (e.gamma == null) return;
    pointer.x = Math.max(-1, Math.min(1, e.gamma / 30));
    pointer.y = Math.max(-1, Math.min(1, (e.beta - 45) / 30));
    pointer.active = 0.6;
  }, { passive: true });

  /* ---------- drop animation ---------- */
  var landed = false;
  function shake(strength, duration) {
    var o = { k: 1 };
    gsap.to(o, { k: 0, duration: duration, ease: 'power2.out',
      onUpdate: function () {
        camera.position.x = camBase.x + (Math.random() - 0.5) * strength * o.k;
        camera.position.y = camBase.y + (Math.random() - 0.5) * strength * o.k;
      },
      onComplete: function () { camera.position.copy(camBase); } });
  }
  function start() {
    if (start.done) return; start.done = true;
    layout();
    if (reduce || !window.gsap) {
      drop.position.y = 0; landed = true; neon.v = 1; hero.classList.add('is-ready');
      return;
    }
    var fromY = visH / scaleNow + LH;
    drop.position.y = fromY;
    drop.rotation.set(-1.1, 0.7, 0.18);
    var tl = gsap.timeline();
    tl.to(drop.position, { y: 0, duration: 1.05, ease: 'power3.in' }, 0)
      .to(drop.rotation, { x: 0.08, y: 0, z: -0.02, duration: 1.05, ease: 'power2.in' }, 0)
      .addLabel('impact')
      .call(function () { landed = true; shake(0.28, 0.5); smokeBurst(); timers.push(setTimeout(ignite, 180)); }, null, 'impact')
      .to(drop.scale, { x: 1.05, y: 0.92, z: 1.08, duration: 0.07, ease: 'power1.out' }, 'impact')
      .to(drop.scale, { x: 1, y: 1, z: 1, duration: 0.9, ease: 'elastic.out(1, 0.35)' }, 'impact+=0.07')
      .to(drop.position, { y: 0.32, duration: 0.18, ease: 'power2.out' }, 'impact')
      .to(drop.position, { y: 0, duration: 0.55, ease: 'bounce.out' }, 'impact+=0.18')
      .to(drop.rotation, { x: 0, z: 0, duration: 0.8, ease: 'elastic.out(1, 0.4)' }, 'impact');
  }

  /* ---------- render loop ---------- */
  var clock = new THREE.Clock(), visible = true, shown = 0, lightI = 0;
  if (window.IntersectionObserver) new IntersectionObserver(function (en) { visible = en[0].isIntersecting; }).observe(hero);

  function render() {
    requestAnimationFrame(render);
    var dt = Math.min(clock.getDelta(), 0.05);
    if (!visible || document.hidden) return;
    var t = clock.elapsedTime;

    var hum = 0.94 + 0.06 * Math.sin(t * 90) * Math.sin(t * 13.7);
    var n = neon.v * hum;
    shown += (n - shown) * Math.min(1, dt * 40);

    tubeMat.opacity = n; coreMat.opacity = n * 0.8;
    glowMat.opacity = shown * 0.95;
    var g = neon.glitch && neon.v > 0 ? 0.7 : 0;
    magMat.opacity = g; cyaMat.opacity = g;
    if (g) { mag.position.x = rand(-0.1, -0.02); cya.position.x = rand(0.02, 0.1); mag.position.y = rand(-0.03, 0.03); }

    // the neon lights the logo
    var lit = CONFIG.minLight + (1 - CONFIG.minLight) * shown;
    M.white.emissiveIntensity = 0.06 + 0.1 * shown;
    M.white.color.copy(WHITE).multiplyScalar(lit);
    M.side.emissiveIntensity = 0.03 + 0.22 * shown;
    M.gold.emissiveIntensity = 0.02 + 0.08 * shown;
    neonLight.intensity = 14 * shown * scaleNow;
    neonLight.position.set(0, root.position.y, 2.2);

    // cursor: tilt + travelling light
    if (landed) {
      var sway = pointer.active ? 0.04 : 0.14;
      var ty = pointer.x * 0.42 + Math.sin(t * 0.45) * sway;
      var tx = pointer.y * 0.24 + Math.sin(t * 0.6) * 0.03;
      var k = Math.min(1, dt * 3.2);
      tilt.rotation.y += (ty - tilt.rotation.y) * k;
      tilt.rotation.x += (tx - tilt.rotation.x) * k;
      tilt.position.y = Math.sin(t * 0.9) * 0.05;
    }
    lightI += ((pointer.active ? 34 : 12) - lightI) * Math.min(1, dt * 2);
    var lx = pointer.active ? pointer.x * visW * 0.45 : Math.sin(t * 0.35) * visW * 0.3;
    var ly = pointer.active ? -pointer.y * visH * 0.45 + root.position.y * 0.3 : root.position.y + Math.cos(t * 0.5) * 1.2;
    cursorLight.position.x += (lx - cursorLight.position.x) * Math.min(1, dt * 5);
    cursorLight.position.y += (ly - cursorLight.position.y) * Math.min(1, dt * 5);
    cursorLight.intensity = lightI * scaleNow;

    updatePuffs(dt, shown);
    renderer.render(scene, camera);
  }

  /* ---------- boot ---------- */
  layout();
  drop.position.y = 40;     // parked above until the drop
  window.LK_HERO_OK = true;
  render();
  hero.classList.add('hero--3d');
  if (window.LK_ENTERED) start();
  window.addEventListener('lk:enter', start);
})();
