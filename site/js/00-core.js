/* CYCLOPEAN — page behaviour. Each feature is isolated in its own try block
   so one failure cannot take down the rest (a Sloppy lesson). Colours are
   never hardcoded here: styling happens through classes in styles.css. */
(function () {
  'use strict';

  var modules = {};
  function safe(name, fn) {
    modules[name] = fn;
    try { fn(); } catch (e) { console.error('[cyclopean] ' + name + ' failed', e); }
  }
  /* a page whose only tables come after it loaded (site/map/04-stats.js) says so once: they sort and fit like the rest */
  document.addEventListener('tables-added', function () {
    ['table-sort', 'table-fit', 'table-fade'].forEach(function (name) { safe(name, modules[name]); });
  }, { once: true });

  /* a unit family's member page points to the family's page, keeping the #p-<patch> anchor */
  var redirect = document.body && document.body.getAttribute('data-redirect');
  if (redirect) { location.replace(redirect + location.hash); return; }

  /* a build page's picker (builds_pages.build_page): the list of every build comes from builds/list.json on first
     use; choosing one opens its page */
  safe('build-pick', function () {
    var sel = document.querySelector('select.build-pick[data-list]');
    if (!sel) return;
    var loaded = false;
    function load() {
      if (loaded) return;
      loaded = true;
      fetch(sel.getAttribute('data-list')).then(function (r) { return r.json(); }).then(function (list) {
        var cur = location.pathname.split('/').pop().replace(/\.html$/, '');
        var frag = document.createDocumentFragment();
        list.forEach(function (row) {
          var o = document.createElement('option');
          o.value = row[0] + '.html';
          o.textContent = row[1];
          if (row[0] === cur) o.selected = true;
          frag.appendChild(o);
        });
        sel.textContent = '';
        sel.appendChild(frag);
      }).catch(function (e) { loaded = false; console.error('[cyclopean] build list failed', e); });
    }
    sel.addEventListener('pointerdown', load);
    sel.addEventListener('focus', load);
    sel.addEventListener('change', function () { if (sel.value.slice(-5) === '.html') location.href = sel.value; });
  });

  /* a patch strip shows the newest tiles that fit whole (styles.css .ps-tile), the older ones
     `ps-out`: a scrolled strip cut its oldest tile in sight at the left edge (owner 2026-10-21); the history below
     has every patch. Again when the strip's column changes width */
  safe('strip-end', function () {
    function fit(s) {
      var tiles = s.querySelectorAll('.ps-tile'), cs, gap, step, n, i;
      for (i = 0; i < tiles.length; i++) tiles[i].classList.remove('ps-out');
      if (!tiles.length) return;
      cs = getComputedStyle(s);
      gap = parseFloat(cs.columnGap) || 0;
      step = (parseFloat(getComputedStyle(tiles[0]).flexBasis) || tiles[0].offsetWidth) + gap;     // a curve's tiles grow past it
      n = Math.max(1, Math.floor((s.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) + gap) / step));
      for (i = 0; i < tiles.length - n; i++) tiles[i].classList.add('ps-out');
      if (s.classList.contains('curve')) {
        // tiles to spare, or a hero's curve of a dozen patches and more: the row reaches both edges
        s.classList.toggle('full', tiles.length >= n || (s.classList.contains('curve') && tiles.length >= 12));
        curve(s, Array.prototype.slice.call(tiles, Math.max(0, tiles.length - n)));
      }
    }
    // a hero's curve (builders/patch_strip.py): each shown patch adds its net weight to the last, from 0
    function curve(s, tiles) {
      var svg = s.querySelector('.crv'), sum = 0, lo = 0, hi = 0;
      if (!svg) return;
      var h = svg.clientHeight - 14, v = tiles.map(function (t) {
        sum += parseFloat(t.getAttribute('data-s')) || 0;
        lo = Math.min(lo, sum); hi = Math.max(hi, sum);
        return sum;
      });
      // the first tile on screen says its month even when the label stands on a hidden one before it
      var all = Array.prototype.slice.call(s.querySelectorAll('.ps-tile')), at = all.indexOf(tiles[0]);
      all.forEach(function (t) { t.removeAttribute('data-f'); });
      while (at > 0 && !all[at].getAttribute('data-m')) at--;
      if (all[at] !== tiles[0]) tiles[0].setAttribute('data-f', all[at].getAttribute('data-m') || '');
      function y(q) { return Math.round((7 + h * (hi - q) / (hi - lo || 1)) * 10) / 10; }
      var line = tiles.map(function (t, i) {
        t.style.setProperty('--y', y(v[i]) + 'px');
        return (i ? 'L' : 'M') + (t.offsetLeft + t.offsetWidth / 2) + ' ' + y(v[i]);
      }).join('');
      var a = tiles[0].offsetLeft + tiles[0].offsetWidth / 2, last = tiles[tiles.length - 1];
      var b = last.offsetLeft + last.offsetWidth / 2, z = y(0);
      // the scale: a line down to every tile, lines across at a round step of the weight, five at most
      var step = [.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500].filter(function (q) { return (hi - lo) / q <= 5; })[0] || hi - lo;
      var grid = tiles.map(function (t) { return 'M' + (t.offsetLeft + t.offsetWidth / 2) + ' 0V' + svg.clientHeight; }).join('');
      for (var q = Math.ceil(lo / step); q * step <= hi && hi > lo; q++) {
        if (q) grid += 'M' + tiles[0].offsetLeft + ' ' + y(q * step) + 'H' + (last.offsetLeft + last.offsetWidth);
      }
      svg.querySelector('.g').setAttribute('d', grid);
      svg.querySelector('.l').setAttribute('d', line);
      svg.querySelector('.a').setAttribute('d', line + 'L' + b + ' ' + z + 'L' + a + ' ' + z + 'Z');
      svg.querySelector('.z').setAttribute('d', 'M' + tiles[0].offsetLeft + ' ' + z + 'H' + (last.offsetLeft + last.offsetWidth));
    }
    document.querySelectorAll('.patch-strip').forEach(function (s) {
      fit(s);
      if (window.ResizeObserver) {
        var w = s.parentNode.clientWidth;
        new ResizeObserver(function () {
          if (s.parentNode.clientWidth !== w) { w = s.parentNode.clientWidth; fit(s); }
        }).observe(s.parentNode);
      }
    });
  });

  /* the fonts' stylesheet arrives as media="print" so it never holds the first paint (builders/common.page):
     switched on once it has loaded */
  safe('fonts', function () {
    document.querySelectorAll('link[data-fonts]').forEach(function (l) {
      function on() { l.media = 'all'; }
      if (l.sheet) on(); else l.addEventListener('load', on);
    });
  });

  /* a toolbar's separator stands between two groups of one line: where the bar wraps right after it, it would hang at the
     line's end with nothing behind it. It is hidden, not taken out, so hiding it never moves the wrap */
  safe('toolbar seps', function () {
    document.querySelectorAll('.toolbar').forEach(function (bar) {
      var seps = [].slice.call(bar.querySelectorAll('.sep'));
      if (!seps.length) return;
      function mark() {
        var ends = seps.map(function (s) {
          var next = s.nextElementSibling, r = next && next.getClientRects()[0];
          return !r || r.top >= s.getBoundingClientRect().bottom;
        });
        seps.forEach(function (s, i) { s.classList.toggle('eol', ends[i]); });
      }
      mark();
      if (window.ResizeObserver) new ResizeObserver(mark).observe(bar);
    });
  });

  /* an element that acts on a click (a sortable header, a foldable group) answers Enter and Space too */
  function pressable(el) {
    if (el.__press) return;
    el.__press = true;
    el.addEventListener('keydown', function (ev) {
      if ((ev.key === 'Enter' || ev.key === ' ') && ev.target === el) { ev.preventDefault(); el.click(); }
    });
  }

  // "+3.5%", "+17%": a tenth says something under 10% only (builders/render.py pct_words)
  function pctText(q) {
    var a = Math.abs(q), sign = q > 0 ? '+' : q < 0 ? '-' : '';
    return sign + (a < 9.95 ? a.toFixed(1) : Math.floor(a + 0.5)) + '%';
  }
  function fmtNum(v, digits) {
    if (v === null || v === undefined || v === '') return '—';
    if (typeof v !== 'number') return String(v);
    var d = digits === undefined ? 2 : digits;
    var s = v.toFixed(d);
    if (s.indexOf('.') >= 0) s = s.replace(/0+$/, '').replace(/\.$/, '');
    return s;
  }

