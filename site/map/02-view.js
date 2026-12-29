/* 02: the canvas: where the window looks, the pictures it holds, dragging and zooming. Positions are the game's units;
   `scale` is CSS pixels per unit. */
(function (M) {
  'use strict';
  const HALF = 10752, SPAN = 2 * HALF;    // the pictures show x and y from -10752 to 10752
  const TILE = 512, WHOLE = 4096;
  const UNDER_TILES = 2048;               // the whole picture under the tiles is seen only until they come; a phone never holds more of it
  const MB = 1048576, PHONE_W = 760;

  /* Pictures, each held no larger than it is seen: a tile drawn 40 px wide costs 64 KB, not 1 MB. The ones not drawn for the
     longest time go first once the limit is passed; what the last frame drew always stays. */
  function Pictures(limit, onReady) {
    const all = new Map();
    let frame = 0;
    function held() {
      let sum = 0;
      all.forEach(function (p) { if (p.bmp) sum += p.size * p.size * 4; });
      return sum;
    }
    function trim() {
      let bytes = held();
      if (bytes <= limit) return;
      const old = [...all.entries()].filter(function (e) { return e[1].bmp && e[1].seen < frame; })
        .sort(function (a, b) { return a[1].seen - b[1].seen; });
      while (bytes > limit && old.length) {
        const e = old.shift();
        bytes -= e[1].size * e[1].size * 4;
        e[1].bmp.close();
        all.delete(e[0]);
      }
    }
    function load(url, p, size) {
      const img = new Image();
      p.busy = true;
      img.onload = function () {
        createImageBitmap(img, { resizeWidth: size, resizeHeight: size, resizeQuality: 'medium' }).then(function (bmp) {
          if (all.get(url) !== p) { bmp.close(); return; }       // let go while its larger copy was on the way
          if (p.bmp) p.bmp.close();
          p.bmp = bmp; p.size = size; p.busy = false; p.failed = 0;
          trim();
          onReady();
        }).catch(failed);
      };
      function failed() { p.busy = false; p.failed += 1; onReady(); }
      img.onerror = failed;
      img.src = url;
    }
    return {
      next: function () { frame += 1; },
      bytes: held,
      /* did a picture the last frame wanted fail to come? `again` forgets the failures, so it is asked for once more */
      lost: function () { return [...all.values()].some(function (p) { return p.seen === frame && !p.bmp && p.failed >= 2; }); },
      again: function () { all.forEach(function (p, url) { if (!p.bmp && !p.busy) all.delete(url); }); },
      state: function (url) { const p = all.get(url); return !p ? 'none' : p.bmp ? 'ready' : p.failed >= 2 ? 'failed' : 'loading'; },
      get: function (url, natural, px) {
        let size = natural, p = all.get(url);
        while (size / 2 >= px && size > natural / 8) size /= 2;
        if (!p) { p = { bmp: null, size: 0, busy: false, failed: 0, seen: 0 }; all.set(url, p); }
        p.seen = frame;
        if (p.size < size && !p.busy && p.failed < 2) load(url, p, size);
        return p.bmp;
      },
    };
  }

  M.view = function (stage, canvas, paint) {
    const g = canvas.getContext('2d'), held = new Map(), lastWhole = {};
    const v = { x: 0, y: 0, scale: 0, w: 0, h: 0, left: 0, onMove: function () {}, g: g };
    let due = false;
    const pics = v.pics = Pictures((window.innerWidth <= PHONE_W ? 160 : 480) * MB, function () { v.redraw(); });

    v.redraw = function () { if (!due) { due = true; requestAnimationFrame(draw); } };
    function middle() { return [v.left + (v.w - v.left) / 2, v.h / 2]; }
    v.toX = function (x) { return middle()[0] + (x - v.x) * v.scale; };
    v.toY = function (y) { return middle()[1] - (y - v.y) * v.scale; };
    function room() { return Math.max(1, Math.min(v.w - v.left, v.h)); }
    v.span = function () { return room() / v.scale; };          // units across the shorter side of the free window
    v.look = function (x, y, span) {
      const lim = function (n) { return Math.max(-HALF, Math.min(HALF, n)); };
      v.x = lim(x); v.y = lim(y);
      v.scale = room() / Math.max(400, Math.min(SPAN * 1.4, span));
      v.redraw();
    };
    v.zoom = function (k, px, py) {
      const m = middle(), at = px === undefined ? m : [px, py];
      const ux = v.x + (at[0] - m[0]) / v.scale, uy = v.y - (at[1] - m[1]) / v.scale;
      v.look(v.x, v.y, v.span() / k);
      v.look(ux - (at[0] - m[0]) / v.scale, uy + (at[1] - m[1]) / v.scale, v.span());
      v.onMove();
    };
    v.pan = function (dx, dy) { v.look(v.x - dx / v.scale, v.y + dy / v.scale, v.span()); v.onMove(); };
    v.resize = function (left) {
      const span = v.scale ? v.span() : SPAN;
      v.w = stage.clientWidth; v.h = stage.clientHeight; v.left = left;
      v.look(v.x, v.y, span);
    };

    function draw() {
      due = false;
      const d = window.devicePixelRatio || 1, w = Math.round(v.w * d), h = Math.round(v.h * d);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      g.setTransform(d, 0, 0, d, 0, 0);
      g.imageSmoothingQuality = 'high';
      g.fillStyle = v.ground;
      g.fillRect(0, 0, v.w, v.h);
      pics.next();
      paint();
    }

    /* one picture of the map in the clip that is set, `tiles` gives its tile list once it is here and is asked
       only when tiles are needed (half a megabyte the first view can do without). `slot`: while a version's own
       whole picture is on its way the one shown before it stays, or every step through the versions blinked */
    v.picture = function (slot, id, layer, look, tiles, alpha, clip) {
      const d = window.devicePixelRatio || 1, x0 = v.toX(-HALF), y0 = v.toY(HALF), full = SPAN * v.scale;
      const whole = M.wholeUrl(layer, look, id), key = slot + layer + look, near = full * d > WHOLE * 1.1;
      const index = whole && !near ? null : tiles();
      g.globalAlpha = alpha;
      if (whole) {
        let bmp = pics.get(whole, WHOLE, near || window.innerWidth <= PHONE_W ? Math.min(UNDER_TILES, full * d) : full * d);
        if (bmp) lastWhole[key] = whole;
        else if (lastWhole[key] && pics.state(whole) === 'loading') bmp = pics.get(lastWhole[key], WHOLE, 1);
        if (bmp) g.drawImage(bmp, x0, y0, full, full);
      }
      if (index) {
        const n = index.side / TILE, a = full / n, from = index.from[index.versions.indexOf(id)] || [];
        for (let r = Math.max(0, Math.floor(-y0 / a)); r < Math.min(n, Math.ceil((v.h - y0) / a)); r++) {
          for (let c = Math.max(0, Math.floor((clip[0] - x0) / a)); c < Math.min(n, Math.ceil((clip[1] - x0) / a)); c++) {
            const k = from[r * n + c];
            if (!(k >= 0)) continue;
            const bmp = pics.get(M.tileUrl(layer, look, index.versions[k], r, c), TILE, a * d);
            if (!bmp) continue;
            // whole device pixels: no seams between the tiles
            const l = Math.round((x0 + c * a) * d) / d, t = Math.round((y0 + r * a) * d) / d;
            g.drawImage(bmp, l, t, Math.round((x0 + (c + 1) * a) * d) / d - l, Math.round((y0 + (r + 1) * a) * d) / d - t);
          }
        }
      }
      g.globalAlpha = 1;
    };

    canvas.addEventListener('pointerdown', function (e) {
      canvas.setPointerCapture(e.pointerId);
      held.set(e.pointerId, [e.offsetX, e.offsetY]);
      canvas.classList.add('move');
    });
    canvas.addEventListener('pointermove', function (e) {
      const was = held.get(e.pointerId), now = [e.offsetX, e.offsetY];
      if (!was) return;
      held.set(e.pointerId, now);
      if (held.size === 1) { v.pan(now[0] - was[0], now[1] - was[1]); return; }
      const o = [...held].find(function (p) { return p[0] !== e.pointerId; })[1];
      const far = function (p) { return Math.max(1, Math.hypot(p[0] - o[0], p[1] - o[1])); };
      v.pan((now[0] - was[0]) / 2, (now[1] - was[1]) / 2);         // the middle of the fingers moves by half of what one does
      v.zoom(far(now) / far(was), (now[0] + o[0]) / 2, (now[1] + o[1]) / 2);
    });
    function release(e) { held.delete(e.pointerId); if (!held.size) canvas.classList.remove('move'); }
    canvas.addEventListener('pointerup', release);
    canvas.addEventListener('pointercancel', release);
    canvas.addEventListener('wheel', function (e) {
      e.preventDefault();
      const px = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaMode === 2 ? e.deltaY * v.h : e.deltaY;      // lines, pages
      v.zoom(Math.exp(-Math.max(-300, Math.min(300, px)) * 0.0015), e.offsetX, e.offsetY);
    }, { passive: false });
    canvas.addEventListener('keydown', function (e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;            // the browser's own zoom and back
      const step = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
      if (step) v.pan(step[0], step[1]);
      else if (e.key === '+' || e.key === '=') v.zoom(1.25);
      else if (e.key === '-') v.zoom(0.8);
      else return;
      e.preventDefault();
    });
    return v;
  };
  M.SPAN = SPAN;
  M.PHONE_W = PHONE_W;
})(window.CyMap);
