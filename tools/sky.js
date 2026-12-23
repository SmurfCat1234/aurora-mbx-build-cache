/* The night sky of the banner: aurora curtains, stars, and shooting stars that carry a finished build to a clone.
   Drawn on two canvases; stops when out of view, and shows one still frame when the reader prefers less motion. */
(function () {
  function start(hero) {
    var a = hero.querySelector('.au'), s = hero.querySelector('.st');
    if (!a || !s || !a.getContext) return;
    var A = a.getContext('2d'), S = s.getContext('2d'), W = 260, H = 100, w, h, dpr, stars = [], met = null, next = 1800, seen = true;
    var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    a.width = W; a.height = H;
    // one column of light per curtain: bright foot, long fading top
    var cols = [['120,236,214', '86,170,240', '120,110,235'], ['110,190,250', '130,130,245', '190,110,225'], ['150,140,250', '200,120,220', '235,120,170']].map(function (c) {
      var k = document.createElement('canvas'); k.width = 1; k.height = 64; var x = k.getContext('2d'), g = x.createLinearGradient(0, 64, 0, 0);
      g.addColorStop(0, 'rgba(' + c[0] + ',0)'); g.addColorStop(.09, 'rgba(' + c[0] + ',.95)'); g.addColorStop(.4, 'rgba(' + c[1] + ',.42)'); g.addColorStop(.75, 'rgba(' + c[2] + ',.14)'); g.addColorStop(1, 'rgba(' + c[2] + ',0)');
      x.fillStyle = g; x.fillRect(0, 0, 1, 64); return k;
    });
    function size() {
      w = hero.clientWidth; h = hero.clientHeight; dpr = Math.min(2, window.devicePixelRatio || 1); s.width = w * dpr; s.height = h * dpr;
      stars = []; var r = 7; function rnd() { r = (r * 16807) % 2147483647; return r / 2147483647; }
      for (var i = 0; i < w * h / 5200; i++) stars.push([rnd() * w, rnd() * h * .8, rnd() * 1.1 + .35, rnd() * 6.3, rnd()]);
    }
    function aurora(t) {
      A.clearRect(0, 0, W, H); A.globalCompositeOperation = 'lighter';
      for (var k = 0; k < 3; k++) for (var x = 0; x < W; x++) {
        var u = x / W, foot = H * (.66 - k * .13) + 9 * Math.sin(u * 5.1 + t * .17 + k * 2.1) + 5 * Math.sin(u * 11.7 - t * .23 + k);
        var fold = .5 + .5 * Math.sin(u * (6.2 + k * 1.9) + t * (.13 + k * .05) + k * 1.7), ray = .72 + .28 * Math.sin(u * 95 + 6 * Math.sin(u * 7 + t * .2) + t * .7);
        var I = Math.pow(fold, 1.8) * ray * (.45 + .55 * u) * [.85, .6, .42][k], len = H * (.34 + .3 * fold);
        if (I < .02) continue; A.globalAlpha = I; A.drawImage(cols[k], x, foot - len, 1.4, len);
      }
      A.globalAlpha = 1;
    }
    function sky(t, ms) {
      S.setTransform(dpr, 0, 0, dpr, 0, 0); S.clearRect(0, 0, w, h);
      stars.forEach(function (p) { S.globalAlpha = (.35 + .5 * p[4]) * (.7 + .3 * Math.sin(t * 1.1 + p[3])); S.fillStyle = '#eef3ff'; S.beginPath(); S.arc(p[0], p[1], p[2], 0, 6.3); S.fill(); });
      S.globalAlpha = 1;
      if (!met && ms > next) {
        var cl = hero.querySelectorAll('.clone'); if (cl.length && cl[0].offsetParent) {
          var n = (met_i++) % cl.length, b = cl[n].getBoundingClientRect(), o = hero.getBoundingClientRect();
          var x1 = b.left - o.left + b.width / 2, y1 = b.top - o.top + 8; met = { x0: x1 - 330, y0: Math.max(40, y1 - 330), x1: x1, y1: y1, s: ms, el: cl[n] };
        } else next = ms + 4000;
      }
      if (met) {
        var q = (ms - met.s) / 900, e = Math.min(1, q * q * .5 + q * .5), tail = Math.max(0, e - .28);
        var X = met.x0 + (met.x1 - met.x0) * e, Y = met.y0 + (met.y1 - met.y0) * e, X0 = met.x0 + (met.x1 - met.x0) * tail, Y0 = met.y0 + (met.y1 - met.y0) * tail;
        var g = S.createLinearGradient(X0, Y0, X, Y); g.addColorStop(0, 'rgba(255,220,140,0)'); g.addColorStop(1, 'rgba(255,240,205,.95)');
        S.strokeStyle = g; S.lineWidth = 2.2; S.lineCap = 'round'; S.beginPath(); S.moveTo(X0, Y0); S.lineTo(X, Y); S.stroke();
        S.fillStyle = '#fff6df'; S.beginPath(); S.arc(X, Y, 2.3, 0, 6.3); S.fill();
        if (q >= 1) { var el = met.el; el.classList.add('lit'); setTimeout(function () { el.classList.remove('lit'); }, 3600); met = null; next = ms + 2600; }
      }
    }
    var met_i = 0, last = 0; size(); aurora(40); sky(0, 0);
    window.addEventListener('resize', function () { size(); aurora(40); sky(0, 0); });
    if (still) return;
    if ('IntersectionObserver' in window) new IntersectionObserver(function (e) { seen = e[0].isIntersecting; if (seen && !run) { run = true; requestAnimationFrame(loop); } }).observe(hero); else requestAnimationFrame(loop);
    var run = false; function loop(ms) { if (!seen) { run = false; return; } run = true; if (ms - last > 30) { last = ms; aurora(40 + ms / 1000); sky(ms / 1000, ms); } requestAnimationFrame(loop); }
  }
  function go() { document.querySelectorAll('.sky').forEach(start); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();
