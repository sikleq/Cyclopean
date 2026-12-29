/* 04: map/stats.html: how many of each object stand on the map, version by version. */
(function (M) {
  'use strict';
  const root = document.getElementById('map-stats');
  if (!root) return;
  const NARROW = 700, TOP = 24, ROW_H = 82, GAP = 40;
  let versions = [], columns = [];

  /* a row: a version whose objects changed, with the later ones that left every object in place */
  function rows() {
    const out = [];
    versions.forEach(function (v, i) {
      if (!i || Object.keys(v.changes).length || v.map !== versions[i - 1].map) out.push({ v: v, end: v });
      else out[out.length - 1].end = v;
    });
    return out.reverse();
  }
  function tiles() {
    const n = versions[versions.length - 1].n;
    const buildings = columns.filter(function (c) { return c[2] === 'Buildings'; }).reduce(function (a, c) { return a + n[c[0]]; }, 0);
    return '<div class="ms-tiles">' + [[n.box, 'wooden crates'], [n.statue, 'statues'], [n.tough, 'tough crates'], [n.camps, 'neutral camps'],
      [buildings, 'buildings'], [versions.length, 'maps since June 2024']].map(function (t) {
      return '<div class="ms-tile"><b>' + Number(t[0]) + '</b>' + t[1] + '</div>';
    }).join('') + '</div>';
  }
  function table() {
    const first = {}, groups = [];
    columns.forEach(function (c) {
      const g = groups[groups.length - 1];
      if (g && g[0] === c[2]) g[1] += 1; else { groups.push([c[2], 1]); first[c[0]] = true; }
    });
    const start = function (c) { return first[c[0]] ? ' class="grp-start"' : ''; };
    function cell(v, c) {
      const d = v.changes[c[0]] || {}, n = Number(v.n[c[0]]) || 0;
      const by = (d.add ? '<span class="a">+' + Number(d.add) + '</span> ' : '') + (d.rem ? '<span class="r">−' + Number(d.rem) + '</span>' : '');
      return '<td data-col="' + M.esc(c[0]) + '" data-sort="' + n + '"' + start(c) + '>' + (n || '<span class="dash">—</span>') +
        (by ? '<span class="d">' + by + '</span>' : '') + (d.moved ? '<span class="d">' + Number(d.moved) + ' moved</span>' : '') + '</td>';
    }
    return '<div class="table-fade"><div class="table-scroll"><table class="stats ms"><thead><tr class="cats"><th class="name"></th>' +
      groups.map(function (g) { return '<th class="cat grp-start" colspan="' + g[1] + '"><span class="cl">' + M.esc(g[0]) + '</span></th>'; }).join('') +
      '</tr><tr class="cols"><th class="name" data-col="date">Date, build</th>' +
      columns.map(function (c) { return '<th data-col="' + M.esc(c[0]) + '"' + start(c) + '>' + M.esc(c[1]).replace(' ', '<br>') + '</th>'; }).join('') +
      '</tr></thead><tbody>' + rows().map(function (r) {
        const a = r.v.build, b = r.end.build, nth = r.v.id.slice(11);
        const under = a ? a + (b !== a ? '–' + b : '') : nth ? 'map ' + nth : '—';
        return '<tr><td class="name" data-col="date" data-sort="' + r.v.id.slice(0, 10).replace(/-/g, '') + '">' + M.esc(r.v.id.slice(0, 10)) +
          '<span class="d">' + M.esc(under) + '</span></td>' + columns.map(function (c) { return cell(r.v, c); }).join('') + '</tr>';
      }).join('') + '</tbody></table></div></div>';
  }

  /* two step lines, each on its own scale from its least to its most; a dashed line where Valve put a new map in */
  function chart() {
    const box = root.querySelector('.ms-chart'), w = box.clientWidth, narrow = w < NARROW, left = narrow ? 36 : 140, right = 10;
    const time = function (v) { return Date.parse(v.seen + 'Z'); }, t0 = time(versions[0]), t1 = time(versions[versions.length - 1]);
    const X = function (t) { return left + (t - t0) / (t1 - t0) * (w - left - right); };
    const lines = [['box', 'Wooden crates', 'crate'], ['statue', 'Statues', 'statue']];
    const top0 = TOP + (narrow ? 26 : 0), foot = top0 + lines.length * ROW_H + (lines.length - 1) * GAP + 12;
    let h = '', free = 0;
    for (let m = 8; Date.UTC(2024, m) < t1; m += narrow ? 12 : 3) {
      const d = new Date(Date.UTC(2024, m)), x = X(+d).toFixed(1);
      h += '<line class="gr" x1="' + x + '" x2="' + x + '" y1="' + TOP + '" y2="' + foot + '"/><text x="' + x + '" y="' + (foot + 22) + '" text-anchor="middle">' +
        d.toLocaleDateString('en-US', { month: 'short', year: 'numeric', timeZone: 'UTC' }) + '</text>';
    }
    versions.forEach(function (v, i) {
      if (!i || v.map === versions[i - 1].map) return;
      const x = X(time(v));
      h += '<line class="mp" x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="0" y2="' + foot + '"/>';
      if (x < free) return;                                   // the label before it still stands here
      h += '<text x="' + (x + 6).toFixed(1) + '" y="10">new map</text>';
      free = x + 70;
    });
    lines.forEach(function (l, i) {
      const n = versions.map(function (v) { return v.n[l[0]]; }), lo = Math.min.apply(null, n), hi = Math.max.apply(null, n);
      const top = top0 + i * (ROW_H + GAP), bot = top + ROW_H;
      const Y = function (k) { return hi === lo ? bot : bot - (k - lo) / (hi - lo) * ROW_H; };
      h += (hi === lo ? [lo] : [lo, hi]).map(function (k) {
        return '<line class="gr" x1="' + left + '" x2="' + (w - right) + '" y1="' + Y(k) + '" y2="' + Y(k) + '"/><text x="' + (left - 8) + '" y="' + (Y(k) + 4) +
          '" text-anchor="end">' + Number(k) + '</text>';
      }).join('');
      h += '<path class="' + l[2] + '" d="' + versions.map(function (v, j) {
        return (j ? 'H' : 'M') + X(time(v)).toFixed(1) + (j ? 'V' : ' ') + Y(n[j]).toFixed(1);
      }).join('') + '"/><text class="nm ' + l[2] + '" x="' + (narrow ? left : 0) + '" y="' + (narrow ? top - 10 : (top + bot) / 2 + 4) + '">' + l[1] + '</text>';
    });
    box.innerHTML = '<svg role="img" aria-label="Wooden crates and statues on the map since June 2024" height="' + (foot + 30) + '">' + h + '</svg>';
  }

  function start() {
    root.innerHTML = '<p class="map-none">Loading</p>';
    M.versions().then(function (j) {
      versions = j.versions; columns = j.columns;
      root.innerHTML = tiles() + '<h2 class="ms-h">Crates and statues on the map</h2><div class="ms-chart"></div><h2 class="ms-h">Every map</h2>' + table();
      chart();
      document.dispatchEvent(new Event('tables-added'));      // site/js sorts the table and fits its box
      let w = window.innerWidth;
      window.addEventListener('resize', function () { if (window.innerWidth !== w) { w = window.innerWidth; chart(); } });
      root.setAttribute('data-ready', '');
    }).catch(function (e) {
      console.error('[cyclopean] map stats', e);
      root.innerHTML = '<div class="map-fail"><p>The map history did not load.</p><button class="px-btn">Try again</button></div>';
      root.querySelector('button').addEventListener('click', start);
    });
  }
  start();
})(window.CyMap);
