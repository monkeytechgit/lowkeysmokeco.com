/* =========================================================
   LowKey Smoke Co. — wispy smoke background (raw WebGL 1)
   No libraries. Works in every browser with WebGL; falls back
   to a static CSS gradient when WebGL is unavailable.
   Usage: <canvas class="smoke" data-density="1" data-center=".25"></canvas>
   ========================================================= */
(function () {
  'use strict';

  var VERT = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';

  var FRAG = [
    '#ifdef GL_FRAGMENT_PRECISION_HIGH',
    'precision highp float;',
    '#else',
    'precision mediump float;',
    '#endif',
    'uniform vec2 uRes;uniform float uTime;uniform vec2 uMouse;uniform float uMouseI;',
    'uniform float uDensity;uniform float uCenter;uniform float uGlow;uniform float uSeed;',
    'float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}',
    'float noise(vec2 p){vec2 i=floor(p),f=fract(p);vec2 u=f*f*(3.-2.*f);',
    ' return mix(mix(hash(i),hash(i+vec2(1.,0.)),u.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),u.x),u.y);}',
    'float fbm(vec2 p){float v=0.,a=.5;mat2 R=mat2(.8,.6,-.6,.8);',
    ' for(int i=0;i<OCT;i++){v+=a*noise(p);p=R*p*2.03+vec2(1.7,9.2);a*=.5;}return v;}',
    'void main(){',
    ' vec2 uv=gl_FragCoord.xy/uRes;',
    ' vec2 p=(gl_FragCoord.xy-.5*uRes)/uRes.y;',
    ' float t=uTime*.035+uSeed;',
    // cursor swirl: rotate the domain around the pointer
    ' vec2 d=p-uMouse;float k=exp(-dot(d,d)*7.)*uMouseI;',
    ' float ang=k*1.6;p=uMouse+mat2(cos(ang),-sin(ang),sin(ang),cos(ang))*d;',
    ' float portrait=1.-smoothstep(.5,1.1,uRes.x/uRes.y);',
    ' vec2 sp=p*vec2(1.55,1.25)*mix(1.,1.45,portrait)+vec2(0.,-t*1.4);',
    ' vec2 q=vec2(fbm(sp+vec2(0.,t)),fbm(sp+vec2(5.2,1.3)-t*.7));',
    ' vec2 r=vec2(fbm(sp+3.2*q+vec2(1.7,9.2)+t*.9),fbm(sp+3.2*q+vec2(8.3,2.8)-t*.6));',
    // Layer a diffuse veil behind folded plumes with soft, uneven edges.
    ' vec2 flow=sp+3.6*r;',
    ' float fold=fbm(flow);',
    ' float veil=fbm(sp*1.3+2.5*q+vec2(3.8,1.6-t*.25));',
    ' float detail=noise(flow*6.5+r*2.);',
    ' float edge=abs(fold-.49+(detail-.5)*.065);',
    ' float body=(1.-smoothstep(.035,.23,edge))*mix(.65,1.18,detail);',
    ' float wisps=(1.-smoothstep(.009,.085,edge))*(.3+.7*detail);',
    ' float coverage=smoothstep(.25,.67,fbm(p*.85+vec2(t*.6,-t*1.1)+q*.6));',
    ' float back=smoothstep(.31,.71,veil);',
    ' float s=.115*back+coverage*(.13*body+.075*wisps)*mix(.52,1.,back);',
    // stronger at the sides, softer behind the content, fade at the top
    ' float side=smoothstep(.08,.5,abs(uv.x-.5));',
    ' float center=mix(uCenter,1.,.37);',
    ' float mask=mix(center,1.,side)*(1.-.72*smoothstep(.57,1.12,uv.y+.15*side))*uDensity;',
    // Keep the light behind the logo in the same grayscale range as the smoke.
    ' vec2 light=(uv-vec2(.5,.56))*vec2(1.6,2.2);',
    ' float glow=exp(-dot(light,light)*2.2)*uGlow;',
    ' float vig=1.-smoothstep(.35,1.25,length((uv-.5)*vec2(1.3,1.)));',
    ' float shade=(.032+.012*glow+s*mask)*mix(.64,1.,vig);',
    ' shade+=(hash(gl_FragCoord.xy)-.5)*.004;',
    ' gl_FragColor=vec4(vec3(shade),1.);',
    '}'
  ].join('\n');

  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var mobile = window.matchMedia && window.matchMedia('(max-width: 820px), (pointer: coarse)').matches;

  function Smoke(canvas) {
    var gl = null;
    var opts = { antialias: false, depth: false, stencil: false, alpha: false, preserveDrawingBuffer: false, powerPreference: 'low-power' };
    try { gl = canvas.getContext('webgl', opts) || canvas.getContext('experimental-webgl', opts); } catch (e) { gl = null; }
    if (!gl) { canvas.classList.add('smoke--fallback'); return; }

    var oct = mobile ? 4 : 5;
    function sh(type, src) {
      var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { throw new Error(gl.getShaderInfoLog(s)); }
      return s;
    }
    var prog;
    try {
      prog = gl.createProgram();
      gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT));
      gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, '#define OCT ' + oct + '\n' + FRAG));
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    } catch (e) {
      console.warn('[smoke]', e); canvas.classList.add('smoke--fallback'); return;
    }
    gl.useProgram(prog);
    var buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(prog, 'a');
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

    var U = {};
    ['uRes', 'uTime', 'uMouse', 'uMouseI', 'uDensity', 'uCenter', 'uGlow', 'uSeed'].forEach(function (n) { U[n] = gl.getUniformLocation(prog, n); });
    gl.uniform1f(U.uDensity, parseFloat(canvas.dataset.density || '1'));
    gl.uniform1f(U.uCenter, parseFloat(canvas.dataset.center || '.3'));
    gl.uniform1f(U.uGlow, parseFloat(canvas.dataset.glow || '1'));
    gl.uniform1f(U.uSeed, parseFloat(canvas.dataset.seed || (Math.random() * 50).toFixed(2)));

    // render at reduced resolution: smoke is soft, this keeps it fast everywhere
    var scale = mobile ? 0.38 : 0.5;
    function resize() {
      var r = canvas.getBoundingClientRect();
      var w = Math.max(2, Math.round(r.width * scale)), h = Math.max(2, Math.round(r.height * scale));
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h);
      gl.uniform2f(U.uRes, w, h);
      if (reduce) frame(start + 12000);
    }
    var mouse = { x: 0, y: 0, tx: 0, ty: 0, i: 0, ti: 0 };
    var host = canvas.parentElement;
    host.addEventListener('pointermove', function (e) {
      var r = canvas.getBoundingClientRect();
      mouse.tx = (e.clientX - r.left - r.width / 2) / r.height;
      mouse.ty = -(e.clientY - r.top - r.height / 2) / r.height;
      mouse.ti = 1;
    }, { passive: true });
    host.addEventListener('pointerleave', function () { mouse.ti = 0; });

    var visible = true, start = performance.now(), last = start;
    if (window.IntersectionObserver) new IntersectionObserver(function (en) { visible = en[0].isIntersecting; }).observe(canvas);

    function frame(now) {
      var dt = Math.min((now - last) / 1000, 0.05); last = now;
      mouse.x += (mouse.tx - mouse.x) * Math.min(1, dt * 4);
      mouse.y += (mouse.ty - mouse.y) * Math.min(1, dt * 4);
      mouse.i += (mouse.ti - mouse.i) * Math.min(1, dt * 2);
      mouse.ti *= 0.985;
      gl.uniform1f(U.uTime, (now - start) / 1000);
      gl.uniform2f(U.uMouse, mouse.x, mouse.y);
      gl.uniform1f(U.uMouseI, mouse.i);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    resize();
    if (window.ResizeObserver) new ResizeObserver(resize).observe(canvas);
    else window.addEventListener('resize', resize);
    canvas.classList.add('smoke--ready');
    if (reduce) return;
    (function loop(now) {
      requestAnimationFrame(loop);
      if (visible && !document.hidden) frame(now);
    })(start);
  }

  function init() { Array.prototype.forEach.call(document.querySelectorAll('canvas.smoke'), Smoke); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
