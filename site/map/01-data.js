/* CYCLOPEAN — the Map section's own script (dist/map.js, only on map/*.html; its parts are joined like site/js).
   01: the published map data. Three GitHub Pages sites of ours hold it (docs/data-sources.md, "The map"); it is read when
   the page opens, so a new map shows without a build of this site. */
window.CyMap = (function () {
  'use strict';
  const HOST = 'https://sikleq.github.io/';
  const METRE = 39.37;                    // units in a metre; an object nudged by less stands where it stood
  const kept = {};                        // address -> its promise; a failed one is forgotten, so it can be asked again

  function ask(path, isGood) {
    if (!kept[path]) {
      kept[path] = fetch(HOST + path).then(function (r) {
        if (!r.ok) throw new Error(path + ': ' + r.status);
        return r.json();
      }).then(function (j) {
        if (!isGood(j)) throw new Error(path + ': not the shape this page reads');
        return j;
      });
      kept[path].catch(function (e) { delete kept[path]; console.error('[cyclopean] map', e); });
    }
    return kept[path];
  }

  const isList = Array.isArray;
  function versions() {
    return ask('Brownstone/versions.json', function (j) {
      return isList(j.columns) && j.columns.length > 0 && isList(j.versions) && j.versions.length > 1 &&
        j.versions.every(function (v) { return v.id && v.n && v.changes; });
    });
  }
  /* {kind: [[x, y, z]]} of one version, every kind the table has */
  function places(v) {
    return ask('Brownstone/versions/' + v.id + '/objects.json', function (j) {
      return Object.keys(v.n).every(function (k) { return isList(j[k]) && j[k].length === v.n[k]; });
    });
  }
  /* which version holds each tile of a picture: {versions, side, from} */
  function tiles(layer, look) {
    return ask(repo(look) + layer + '_' + look + '.json', function (j) {
      return isList(j.versions) && isList(j.from) && j.side > 0 && j.from.length === j.versions.length;
    });
  }
  function repo(look) { return look === 'game' ? 'Brownstone-light/' : 'Brownstone-zoom/'; }
  function tileUrl(layer, look, day, r, c) { return HOST + repo(look) + layer + '_' + look + '/' + day + '/' + r + '_' + c + '.webp'; }
  /* the whole map in one picture of 4096 px; the blueprint has none */
  function wholeUrl(layer, look, id) {
    if (look === 'plan') return null;
    return HOST + (look === 'game' ? 'Brownstone-zoom/whole/' : 'Brownstone/versions/') + id + '/' + layer + '_' + look + '.webp';
  }

  /* what changed between two lists of places, by the rule the published counts use (tools/check_map_data.py holds the two
     together): each new place takes the nearest old one still free; within a metre it is the same object. As many as went
     and came stand elsewhere now: moved */
  function change(old, now) {
    const used = new Set(), came = [];
    now.forEach(function (p) {
      let best = -1, least = Infinity;
      old.forEach(function (o, i) {
        if (used.has(i)) return;
        const d = Math.hypot(o[0] - p[0], o[1] - p[1], o[2] - p[2]);
        if (d < least) { least = d; best = i; }
      });
      if (best >= 0 && least <= METRE) used.add(best); else came.push(p);
    });
    const went = old.filter(function (_, i) { return !used.has(i); });
    const moved = Math.min(came.length, went.length);
    return { came: came, went: went, moved: moved, add: came.length - moved, rem: went.length - moved };
  }

  function day(v, withYear) {
    return new Date(v.id.slice(0, 10) + 'T00:00Z').toLocaleDateString('en-US',
      { month: 'short', day: 'numeric', year: withYear === false ? undefined : 'numeric', timeZone: 'UTC' });
  }
  /* "Dec 22, 2026, 6938"; before August 2024 no build is known, so a day's second map says which it is */
  function label(v) {
    const nth = v.id.slice(11);
    return day(v) + (v.build ? ', ' + v.build : nth ? ', map ' + nth : '');
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; });
  }
  function colour(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

  return { versions: versions, places: places, tiles: tiles, tileUrl: tileUrl, wholeUrl: wholeUrl, change: change,
    label: label, esc: esc, colour: colour, METRE: METRE };
})();
