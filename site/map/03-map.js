/* 03: map/index.html: the panel, the objects, the comparison of two versions, the address. */
(function (M) {
  'use strict';
  const app = document.getElementById('map-app');
  if (!app) return;
  const $ = function (s) { return app.querySelector(s); };
  // the blueprint's own groups and colours, so its marks and ours say the same
  const GROUPS = [
    ['Camps and Mid Boss', '--map-camp', ['camp_small', 'camp_medium', 'camp_strong', 'camp_vault', 'midboss']],
    ['Lanes and bases', '--map-base', ['guardian', 'walker', 'base_guardian', 'shrine', 'patron', 'sentry']],
    ['Movement', '--map-move', ['rope', 'pad', 'teleport', 'passage', 'vent']],
    ['Crates', '--map-crate', ['box', 'tough']],
    ['Statues', '--map-statue', ['statue']],
    ['Shops, healing, urn', '--map-shop', ['shop', 'broker', 'health', 'powerup', 'urn_spawn', 'urn']],
  ];
  const NOT_LISTED = ['camps', 'lane', 'creatures'];         // the tiers' sum; a line, not a place; a camp's own creatures
  const NOT_COMPARED = ['camps', 'lane'];
  const LAYERS = { under: [-Infinity, 180], street: [180, 1300], roofs: [1300, Infinity] };     // heights a layer shows
  const CHOICES = { layer: Object.keys(LAYERS), look: ['pic', 'plan'], mode: ['objects', 'changes'] };
  const ON_AT_FIRST = GROUPS[0][2].concat(GROUPS[1][2]);
  const LIGHT_AT_FIRST = 35;

  const stage = $('.map-stage'), panel = $('.map-panel'), list = $('.map-list'), cut = $('.map-cut'), light = $('.map-light input');
  const sides = { old: $('.map-side.old'), now: $('.map-side.new') };
  const st = { layer: 'street', look: 'pic', mode: 'objects', light: LIGHT_AT_FIRST, now: 0, old: 0, cut: 0.6,
    on: new Set(ON_AT_FIRST), off: new Set(), open: new Set() };
  let V = null, names = {}, view = null, colours = {}, compared = [], groups = GROUPS;
  const here = {}, broken = {}, memo = {};                    // files that came / failed, by name

  /* ---- files: `have` gives one if it is here, else asks for it and draws again when it comes ---- */
  function have(key, promise) {
    if (here[key]) return here[key];
    if (broken[key]) return null;
    if (here[key] === undefined) {
      here[key] = null;
      promise().then(function (j) { here[key] = j; }, function () { delete here[key]; broken[key] = true; })
        .then(function () { fill(); view.redraw(); });
    }
    return null;
  }
  function places(i) { return have('objects ' + V[i].id, function () { return M.places(V[i]); }); }
  function tiles(look) { return have(st.layer + ' ' + look, function () { return M.tiles(st.layer, look); }); }
  const SAME = { came: [], went: [], moved: 0, add: 0, rem: 0 };
  function changed(kind) {
    const a = places(st.old), b = places(st.now), key = st.old + ' ' + st.now + ' ' + kind;
    if (!a || !b) return null;
    // a kind only one of the two versions was counted for says nothing about a change
    if (!memo[key]) memo[key] = a[kind] && b[kind] ? M.change(a[kind], b[kind]) : SAME;
    return memo[key];
  }

  /* ---- the picture ---- */
  function background(slot, i, clip) {
    const id = V[i].id;
    if (st.look === 'plan') { view.picture(slot, id, st.layer, 'plan', tiles.bind(null, 'plan'), 1, clip); return; }
    if (st.light < 100) view.picture(slot, id, st.layer, 'game', tiles.bind(null, 'game'), 1, clip);
    if (st.light > 0) view.picture(slot, id, st.layer, 'even', tiles.bind(null, 'even'), st.light / 100, clip);
  }
  function marks(ps, colour, ring) {
    const g = view.g, zone = LAYERS[st.layer], r = Math.max(3, Math.min(9, 1.5 + view.scale * 20));
    ps.forEach(function (p) {
      const x = view.toX(p[0]), y = view.toY(p[1]), q = ring ? r + 3 : r;
      if (x < -20 || y < -20 || x > view.w + 20 || y > view.h + 20) return;
      g.globalAlpha = p[2] >= zone[0] && p[2] < zone[1] ? 1 : 0.3;             // on another layer: faint
      if (ring) {
        g.lineWidth = 5; g.strokeStyle = colours.edge; g.strokeRect(x - q, y - q, 2 * q, 2 * q);
        g.lineWidth = 2.5; g.strokeStyle = colour; g.strokeRect(x - q, y - q, 2 * q, 2 * q);
      } else {
        g.fillStyle = colours.edge; g.fillRect(x - q - 1.5, y - q - 1.5, 2 * q + 3, 2 * q + 3);
        g.fillStyle = colour; g.fillRect(x - q, y - q, 2 * q, 2 * q);
      }
    });
    g.globalAlpha = 1;
  }
  let lostPicture = false;
  function paint() {
    scene();
    $('.map-wait').hidden = view.pics.bytes() > 0 || view.pics.lost();
    if (view.pics.lost() !== lostPicture) { lostPicture = !lostPicture; note(); }
  }
  function scene() {
    if (st.mode === 'objects') {
      background('now', st.now, [0, view.w]);
      const at = st.look === 'pic' && places(st.now);         // the blueprint has its objects drawn
      if (at) groups.forEach(function (gr) { gr[2].forEach(function (k) { if (st.on.has(k)) marks(at[k] || [], colours[gr[1]], false); }); });
      return;
    }
    const x = Math.round(st.cut * view.w);
    [['old', st.old, 0, x, 'went', colours.went], ['now', st.now, x, view.w, 'came', colours.came]].forEach(function (s) {
      view.g.save();
      view.g.beginPath(); view.g.rect(s[2], 0, s[3] - s[2], view.h); view.g.clip();
      background(s[0], s[1], [s[2], s[3]]);
      compared.forEach(function (k) { const c = !st.off.has(k) && changed(k); if (c) marks(c[s[4]], s[5], true); });
      view.g.restore();
    });
  }

  /* ---- the panel ---- */
  function row(o) {
    return '<div class="map-row' + (o.kid ? ' kid' : '') + '"><button class="tg" data-' + o.act + '="' + M.esc(o.key) + '"' +
      (o.legend ? ' disabled' : ' aria-pressed="' + o.on + '"') + '><i' + (o.colour ? ' class="' + o.colour.slice(2) + '"' : '') + '></i>' +
      M.esc(o.name) + '<span class="n">' + o.n + '</span></button>' +
      (o.folds === undefined ? '' : '<button class="op" data-open="' + M.esc(o.key) + '" aria-expanded="' + o.folds + '" aria-label="' +
        M.esc(o.name) + ', each kind"></button>') + '</div>';
  }
  function objectRows() {
    const n = V[st.now].n, legend = st.look === 'plan';
    return groups.map(function (gr, i) {
      const kinds = gr[2].filter(function (k) { return n[k]; }), open = st.open.has(i);
      if (!kinds.length) return '';
      const sum = kinds.reduce(function (a, k) { return a + Number(n[k]); }, 0), many = gr[2].length > 1;
      return row({ act: 'group', key: i, name: gr[0], n: sum, colour: gr[1], legend: legend,
        on: kinds.some(function (k) { return st.on.has(k); }), folds: many ? open : undefined }) +
        (many && open ? kinds.map(function (k) {
          return row({ act: 'kind', key: k, name: names[k], n: Number(n[k]), colour: gr[1], legend: legend, on: st.on.has(k), kid: true });
        }).join('') : '');
    }).join('');
  }
  function changeRows() {
    if (broken['objects ' + V[st.old].id] || broken['objects ' + V[st.now].id]) {
      return '<p class="map-none">The objects did not load.</p><button class="px-btn" data-retry>Try again</button>';
    }
    if (!places(st.old) || !places(st.now)) return '<p class="map-none">Loading</p>';
    return compared.map(function (k) {
      const c = changed(k);
      if (!c.came.length && !c.went.length) return '';
      return row({ act: 'change', key: k, name: names[k], on: !st.off.has(k),
        n: (c.add ? '<span class="a">' + c.add + ' added</span>' : '') + (c.rem ? '<span class="r">' + c.rem + ' removed</span>' : '') +
          (c.moved ? '<span>' + c.moved + ' moved</span>' : '') });
    }).join('') || '<p class="map-none">Every object stands where it stood.</p>';
  }
  function fill() {
    const was = document.activeElement, had = was && list.contains(was) && ['group', 'kind', 'change', 'open'].map(function (a) {
      return was.hasAttribute('data-' + a) ? '[data-' + a + '="' + was.getAttribute('data-' + a) + '"]' : '';
    }).join('');
    list.classList.toggle('legend', st.mode === 'objects' && st.look === 'plan');
    list.innerHTML = st.mode === 'objects' ? objectRows() : changeRows();
    if (had && list.querySelector(had)) list.querySelector(had).focus();         // the list is written anew: keep the keyboard's place
    note();
  }
  function note() {
    const lost = lostPicture || ['game', 'even', 'plan'].some(function (l) { return broken[st.layer + ' ' + l]; }) ||
      (st.mode === 'objects' && broken['objects ' + V[st.now].id]);
    $('.map-lost').hidden = !lost;
  }
  function pickers() {
    [['now', st.now, st.mode === 'changes' ? 1 : 0, V.length - 1], ['old', st.old, 0, st.now - 1]].forEach(function (p) {
      const box = $('[data-ver=' + p[0] + ']'), sel = box.querySelector('select');
      sel.innerHTML = V.map(function (v, i) {
        return i < p[2] || i > p[3] ? '' : '<option value="' + i + '">' + M.esc(M.label(v)) + '</option>';
      }).reverse().join('');
      sel.value = p[1];
      box.querySelector('[data-step="-1"]').disabled = p[1] <= p[2];
      box.querySelector('[data-step="1"]').disabled = p[1] >= p[3];
    });
  }
  function placeCut() {
    const on = st.mode === 'changes', x = Math.round(st.cut * 100);
    cut.hidden = sides.old.hidden = sides.now.hidden = !on;
    [cut, sides.old, sides.now].forEach(function (e) { e.style.left = st.cut * 100 + '%'; });
    cut.setAttribute('aria-valuenow', x);
    [['old', 'OLD'], ['now', 'NEW']].forEach(function (s) { sides[s[0]].innerHTML = '<b>' + s[1] + '</b> ' + M.esc(M.label(V[st[s[0]]])); });
  }
  function sync() {
    app.querySelectorAll('[data-seg]').forEach(function (seg) {
      [].forEach.call(seg.children, function (b) { b.setAttribute('aria-pressed', b.dataset.v === st[seg.dataset.seg]); });
    });
    $('.map-light').hidden = st.look === 'plan';
    light.value = st.light;
    $('[data-ver=old]').hidden = st.mode !== 'changes';
    pickers(); placeCut(); fill(); view.redraw(); write();
  }
  /* the old version follows the new one while it is the one before it */
  function pick(which, i) {
    if (which === 'old') st.old = i;
    else {
      const next = st.old === st.now - 1;
      st.now = i;
      if (next || st.old >= i) st.old = Math.max(0, i - 1);
    }
    sync();
  }
  function flip(set, key) { if (set.has(key)) set.delete(key); else set.add(key); }

  panel.addEventListener('click', function (e) {
    const b = e.target.closest('button'), d = b && b.dataset, seg = b && b.closest('[data-seg]');
    if (!b) return;
    if (seg) {
      st[seg.dataset.seg] = d.v;
      if (st.mode === 'changes' && st.now === 0) { st.now = 1; st.old = 0; }
      sync();
    } else if (d.step) {
      const which = b.closest('[data-ver]').dataset.ver;
      pick(which, st[which] + Number(d.step));
    } else if (d.open !== undefined) { flip(st.open, Number(d.open)); fill(); }
    else if (d.group !== undefined) {
      const kinds = groups[d.group][2], on = kinds.some(function (k) { return st.on.has(k); });
      kinds.forEach(function (k) { if (on) st.on.delete(k); else st.on.add(k); });
      fill(); view.redraw(); write();
    } else if (d.kind) { flip(st.on, d.kind); fill(); view.redraw(); write(); }
    else if (d.change) { flip(st.off, d.change); fill(); view.redraw(); }
    else if (d.retry !== undefined) { Object.keys(broken).forEach(function (k) { delete broken[k]; }); view.pics.again(); fill(); view.redraw(); }
    else if (b.classList.contains('map-fold')) b.setAttribute('aria-expanded', !panel.classList.toggle('shut'));
  });
  panel.addEventListener('change', function (e) {
    const box = e.target.closest('[data-ver]');
    if (box) pick(box.dataset.ver, Number(e.target.value));
  });
  light.addEventListener('input', function () { st.light = Number(light.value); view.redraw(); write(); });

  /* ---- the line between old and new ---- */
  function cutAt(x) { st.cut = Math.max(0.03, Math.min(0.97, x)); placeCut(); view.redraw(); }
  let dragging = false;
  cut.addEventListener('pointerdown', function (e) { cut.setPointerCapture(e.pointerId); dragging = true; });
  cut.addEventListener('pointermove', function (e) { if (dragging) cutAt((e.clientX - stage.getBoundingClientRect().left) / view.w); });
  ['pointerup', 'pointercancel'].forEach(function (n) { cut.addEventListener(n, function () { dragging = false; }); });
  cut.addEventListener('keydown', function (e) {
    const by = !e.altKey && { ArrowLeft: -0.02, ArrowRight: 0.02 }[e.key];
    if (by) { e.preventDefault(); cutAt(st.cut + by); }
  });

  /* ---- the address: #layer=roofs&look=plan&mode=changes&now=<id>&old=<id>&light=60&on=box,tough&at=<x>,<y>,<units across>;
     what is as at first is left out ---- */
  let writing = 0;
  function write() {
    clearTimeout(writing);
    writing = setTimeout(function () {
      const h = [], last = V.length - 1, on = [...st.on].sort().join(',');
      if (st.layer !== 'street') h.push('layer=' + st.layer);
      if (st.look !== 'pic') h.push('look=' + st.look);
      if (st.mode !== 'objects') h.push('mode=' + st.mode);
      if (st.now !== last) h.push('now=' + V[st.now].id);
      if (st.mode === 'changes' && st.old !== st.now - 1) h.push('old=' + V[st.old].id);
      if (st.light !== LIGHT_AT_FIRST) h.push('light=' + st.light);
      if (on !== ON_AT_FIRST.slice().sort().join(',')) h.push('on=' + on);
      if (view.x || view.y || Math.abs(view.span() - M.SPAN) > 1) h.push('at=' + [view.x, view.y, view.span()].map(Math.round).join(','));
      try { history.replaceState(null, '', location.pathname + location.search + (h.length ? '#' + h.join('&') : '')); }
      catch (e) { /* file:// in some browsers */ }
    }, 200);
  }
  function read() {
    const q = new URLSearchParams(location.hash.slice(1)), last = V.length - 1;
    const at = function (id) { return V.findIndex(function (v) { return v.id === id; }); };
    Object.keys(CHOICES).forEach(function (k) { st[k] = CHOICES[k].includes(q.get(k)) ? q.get(k) : CHOICES[k][k === 'layer' ? 1 : 0]; });
    st.now = at(q.get('now')) >= 0 ? at(q.get('now')) : last;
    if (st.mode === 'changes' && st.now === 0) st.now = 1;
    st.old = at(q.get('old')) >= 0 && at(q.get('old')) < st.now ? at(q.get('old')) : Math.max(0, st.now - 1);
    const lit = q.has('light') ? Number(q.get('light')) : NaN, w = (q.get('at') || '').split(',').map(Number);
    st.light = lit >= 0 && lit <= 100 ? lit : LIGHT_AT_FIRST;
    st.on = new Set(q.has('on') ? q.get('on').split(',').filter(function (k) { return names[k]; }) : ON_AT_FIRST);
    if (w.length === 3 && w.every(isFinite) && w[2] > 0) view.look(w[0], w[1], w[2]); else view.look(0, 0, M.SPAN);
  }

  /* ---- start ---- */
  function size() {
    const phone = window.innerWidth <= M.PHONE_W;
    view.resize(phone ? 0 : panel.offsetLeft + panel.offsetWidth);
  }
  function start() {
    $('.map-err').hidden = true;
    $('.map-wait').hidden = false;
    M.versions().then(function (j) {
      V = j.versions;
      j.columns.forEach(function (c) { names[c[0]] = c[1]; });
      compared = j.columns.map(function (c) { return c[0]; }).filter(function (k) { return !NOT_COMPARED.includes(k); });
      const known = GROUPS.reduce(function (a, gr) { return a.concat(gr[2]); }, NOT_LISTED);
      const more = Object.keys(names).filter(function (k) { return !known.includes(k); });       // a kind added to the data later
      groups = more.length ? GROUPS.concat([['Other', '--map-other', more]]) : GROUPS;
      groups.forEach(function (gr) { colours[gr[1]] = M.colour(gr[1]); });
      colours.edge = M.colour('--bg-page'); colours.came = M.colour('--tag-buff'); colours.went = M.colour('--tag-nerf');
      view = M.view(stage, $('canvas'), paint);
      view.ground = M.colour('--hole');
      view.onMove = write;
      if (window.innerWidth <= M.PHONE_W) { panel.classList.add('shut'); st.cut = 0.5; }
      panel.hidden = false;
      size(); read(); sync();
      window.addEventListener('resize', size);
      window.addEventListener('hashchange', function () { read(); sync(); });
      app.setAttribute('data-ready', '');
      M.current = view;
    }).catch(function (e) {
      console.error('[cyclopean] map', e);
      panel.hidden = $('.map-wait').hidden = true;
      $('.map-err').hidden = false;
    });
  }
  $('.map-err button').addEventListener('click', start);
  start();
})(window.CyMap);
