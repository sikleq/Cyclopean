/* ---------- Valve replies (temporary tab, builders/dev_posts_page.py): filter the posts by text, fix mark, developer
   and board; a thread with no post left goes, a day with no thread left goes, the counts follow what is shown. Its own
   IIFE after the site's one (08-tabs-search.js closes that), so removing the tab removes this file whole ---------- */
(function () {
  'use strict';
  try {
    var bar = document.querySelector('.dv-bar');
    if (!bar) return;
    var q = bar.querySelector('[data-dv-q]');
    var who = bar.querySelector('[data-dv-author]');
    var board = bar.querySelector('[data-dv-forum]');
    var fixes = bar.querySelectorAll('[data-dv-fix]');
    var count = bar.querySelector('.dv-count');
    var empty = document.querySelector('.dv-empty');
    var bands = document.querySelectorAll('.dv-band');
    var fix = '', timer = 0;

    function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }

    function run() {
      var terms = q.value.trim().toLowerCase().split(',').map(function (s) { return s.trim(); }).filter(Boolean);
      var a = who.value, f = board.value, posts = 0, threads = 0;
      bands.forEach(function (band) {
        var bandThreads = 0, bandPosts = 0;
        band.querySelectorAll('.dv-row').forEach(function (row) {
          var title = row.querySelector('.dv-t .tt').textContent.toLowerCase(), shown = 0;
          row.querySelectorAll('.dv-reply').forEach(function (r) {
            var hay = title + ' ' + r.textContent.toLowerCase();
            var hit = (!fix || r.getAttribute('data-x') === fix) && (!a || r.getAttribute('data-a') === a) &&
              (!f || r.getAttribute('data-f') === f || 'src:' + r.getAttribute('data-s') === f) &&
              (!terms.length || terms.some(function (t) { return hay.indexOf(t) >= 0; }));
            r.classList.toggle('hidden-el', !hit);
            if (hit) shown++;
          });
          row.classList.toggle('hidden-el', !shown);
          if (shown) { bandThreads++; bandPosts += shown; }
        });
        band.classList.toggle('hidden-el', !bandThreads);
        var n = band.querySelector('.dv-n');
        if (n) n.textContent = plural(bandThreads, 'thread', 'threads') + ', ' + plural(bandPosts, 'post', 'posts');
        threads += bandThreads;
        posts += bandPosts;
      });
      count.textContent = plural(posts, 'post', 'posts') + ' in ' + plural(threads, 'thread', 'threads');
      empty.hidden = posts > 0;
    }

    q.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(run, 100); });
    who.addEventListener('change', run);
    board.addEventListener('change', run);
    fixes.forEach(function (b) {
      b.addEventListener('click', function () {
        fix = b.getAttribute('data-dv-fix');
        fixes.forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
        run();
      });
    });
    // a field the browser restored on "back" filters at once
    if (q.value || who.value || board.value) run();
  } catch (e) {
    console.error('[cyclopean] dev-posts failed', e);
  }
})();
