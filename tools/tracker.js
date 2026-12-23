/* Live tracker for jdx/mr-boxington. Paints the snapshot made with the page, then reads GitHub's public API from the
   reader's browser. Without a login GitHub allows 60 requests an hour, so: refresh every 5 minutes, only while the
   block is on screen, share results between tabs and pages, and stop early when the allowance runs low. */
(function () {
  var box = document.querySelector('.live'); if (!box) return;
  var API = 'https://api.github.com/repos/jdx/mr-boxington', WEB = 'https://github.com/jdx/mr-boxington', KEY = 'mbx-tracker-3', EVERY = 300000;
  var full = box.dataset.full === '1', T = JSON.parse(box.querySelector('script').textContent), body = box.querySelector('.cols');
  var filter = 'all', open = {}, more = {}, busy = false, note = '', until = 0, seen = false, slow = 0, extra = {}, tried = 0, cycle = 0, left = 60;
  var US = T.us, known = {}; (T.known || []).forEach(function (n) { known[n] = 1; });
  try { var c = JSON.parse(localStorage.getItem(KEY)); if (c && c.at && (!T.at || c.at > T.at)) take(c); until = +localStorage.getItem(KEY + '-wait') || 0; } catch (e) { }
  function take(c) { ['at', 'issues', 'closed', 'prs', 'merged', 'disc', 'total', 'rel', 'next', 'slow'].forEach(function (k) { if (c[k] !== undefined) T[k] = c[k]; }); slow = T.slow || 0; }
  function e(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function md(s) { return e(s).replace(/`([^`]+)`/g, '<code>$1</code>'); }
  function ago(t) {
    var s = Math.max(0, (Date.now() - Date.parse(t)) / 1000), r = function (n, u) { n = Math.floor(n); return n + ' ' + u + (n === 1 ? '' : 's') + ' ago'; };
    return s < 60 ? 'just now' : s < 3600 ? r(s / 60, 'minute') : s < 86400 ? r(s / 3600, 'hour') : s < 86400 * 45 ? r(s / 86400, 'day') : new Date(t).toISOString().slice(0, 10);
  }
  function strip(s, n) {
    s = String(s || '').replace(/<!--[\s\S]*?-->/g, ' ').replace(/```[\s\S]*?```/g, ' … ').replace(/<[^>]+>/g, ' ').replace(/!\[[^\]]*\]\([^)]*\)/g, ' ').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').replace(/^\s*[#>*-]+\s*/gm, '').replace(/[*]{2}|__/g, '').replace(/\s+/g, ' ').trim();
    return s.length > n ? s.slice(0, n).replace(/\s\S*$/, '') + ' …' : s;
  }
  function refs(s) { var m = String(s || '').match(/(?:^|[\s(])#\d+/g) || []; return m.map(function (x) { return +x.replace(/\D/g, ''); }); }
  function mine(x) { return x.by === US || known[x.n] || (x.refs || []).some(function (n) { return known[n]; }); }
  var P = {
    issue: '<path d="M8 9.500a1.500 1.500 0 1 0 0-3 1.500 1.500 0 0 0 0 3z"/><path d="M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0zM1.500 8a6.500 6.500 0 1 0 13 0 6.500 6.500 0 0 0-13 0z"/>',
    done: '<path d="M11.280 6.780a.75.75 0 0 0-1.060-1.060L7.250 8.690 5.780 7.220a.75.75 0 0 0-1.060 1.060l2 2a.75.75 0 0 0 1.060 0z"/><path d="M16 8A8 8 0 1 1 0 8a8 8 0 0 1 16 0zm-1.500 0a6.500 6.500 0 1 0-13 0 6.500 6.500 0 0 0 13 0z"/>',
    pr: '<path d="M1.500 3.250a2.250 2.250 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.500 0V5.372A2.250 2.250 0 0 1 1.500 3.250zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.500h1A2.500 2.500 0 0 1 13.500 5v5.628a2.251 2.251 0 1 1-1.500 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354z"/>',
    merged: '<path d="M5.450 5.154A4.250 4.250 0 0 0 9.250 7.500h1.378a2.251 2.251 0 1 1 0 1.500H9.250A5.734 5.734 0 0 1 5 7.123v3.505a2.250 2.250 0 1 1-1.500 0V5.372a2.250 2.250 0 1 1 1.950-.218z"/>',
    disc: '<path d="M1.750 1h8.500c.966 0 1.750.784 1.750 1.750v5.500A1.750 1.750 0 0 1 10.250 10H7.061l-2.574 2.573A1.458 1.458 0 0 1 2 11.543V10h-.250A1.750 1.750 0 0 1 0 8.250v-5.500C0 1.784.784 1 1.750 1zM14.500 4.750a.25.25 0 0 0-.250-.250h-.500a.75.75 0 0 1 0-1.500h.500c.966 0 1.750.784 1.750 1.750v5.500A1.750 1.750 0 0 1 14.250 12H14v1.543a1.457 1.457 0 0 1-2.487 1.030L9.220 12.280a.75.75 0 1 1 1.060-1.060l2.220 2.219V11.250a.75.75 0 0 1 .750-.750h1a.25.25 0 0 0 .250-.250z"/>'
  };
  function ic(p, c) { return '<svg class="gi ' + c + '" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">' + P[p] + '</svg>'; }
  function state(x) {
    if (x.k === 'pr') return x.st === 'merged' ? ['merged', 'm', 'Merged'] : x.st === 'closed' ? ['pr', 'r', 'Closed'] : x.st === 'draft' ? ['pr', 'q', 'Draft'] : ['pr', 'g', 'Open'];
    if (x.k === 'disc') return x.st === 'answered' ? ['disc', 'g', 'Answered'] : x.st === 'closed' ? ['disc', 'm', 'Closed'] : ['disc', 'b', 'Open'];
    return x.st === 'open' ? ['issue', 'g', 'Open'] : ['done', 'm', 'Closed'];
  }
  function checks(x, long) {
    var k = x.ck; if (!k || x.st === 'merged' || !(k.ok + k.bad + k.run)) return '';
    var c = k.bad ? 'r' : k.run ? 'y' : 'g', all = k.ok + k.bad + k.run;
    return '<span class="chip ' + c + '">' + (k.bad ? k.bad + ' check' + (k.bad > 1 ? 's' : '') + ' failed' : k.run ? 'checks running' + (long ? ' (' + k.ok + ' of ' + all + ' done)' : '') : 'checks passed') + '</span>';
  }
  function row(x) {
    var s = state(x), id = x.k + x.n, on = !!open[id], l = x.l;
    var h = '<li class="it' + (on ? ' on' : '') + '"><button type="button" class="hd" data-id="' + id + '" aria-expanded="' + on + '">' + ic(s[0], s[1]) +
      '<span class="tx"><span class="ti">' + (T.next && x.k === 'pr' && x.n === T.next.n && x.st === 'open' ? 'Next release: mbx ' + e(T.next.v) : md(x.t)) + '</span><span class="me"><span class="nr">#' + x.n + '</span><span>' + s[2] + (x.st === 'open' || x.st === 'answered' || x.st === 'draft' || x.k === 'disc' ? ', active ' : ' ') + e(ago(x.up)) + '</span><span title="' + x.c + (x.c === 1 ? ' reply' : ' replies') + '" class="co"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 2.800h12v8H7.500L4.200 13.600v-2.800H2z" fill="none" stroke="currentColor" stroke-width="1.500" stroke-linejoin="round"/></svg>' + x.c + '<span class="sr">' + (x.c === 1 ? ' reply' : ' replies') + '</span></span>' +
      (x.ap && x.st === 'open' ? '<span class="chip g">approved</span>' : '') + checks(x) + (x.by === US ? '<span class="chip v">from us</span>' : mine(x) ? '<span class="chip v">in this report</span>' : '') + '</span></span></button>';
    if (on) {
      h += '<div class="bd"><p class="who">by ' + e(x.by) + (x.lb && x.lb.length ? ' · ' + x.lb.map(e).join(', ') : '') + '</p>' + (x.x ? '<p>' + md(x.x) + '</p>' : '') + (x.k === 'pr' && checks(x, 1) ? '<p>' + checks(x, 1) + '</p>' : '');
      var ex = extra[id] || {};
      h += l ? '<blockquote><b>' + e(l.by) + '</b> replied ' + e(ago(l.at)) + '<br>' + md(l.x) + '</blockquote>' : !x.c ? '<p class="who">No replies yet.</p>' : ex.s === 'load' ? '<p class="who">Loading the last reply …</p>' :
        ex.s === 'ok' ? '<p class="who">The newest replies are automatic.</p>' : ex.s === 'fail' ? '<p class="who">The last reply could not be loaded now. It is on GitHub.</p>' : '';
      h += '<a class="go" href="' + e(x.u) + '" target="_blank" rel="noopener">Open #' + x.n + ' on GitHub ↗</a></div>';
    }
    return h + '</li>';
  }
  function keep(a) { return filter === 'us' ? a.filter(mine) : a; }
  function col(key, title, icon, list, tail, tailName, empty, url) {
    var a = keep(list), b = keep(tail || []), lim = full || more[key] ? 99 : 5, tl = full ? 5 : Math.max(0, 4 - a.length);
    var h = '<section class="co-' + key + '"><h3>' + ic(icon[0], icon[1]) + title + (key === 'disc' ? '' : (T.at ? ' <span class="ct">' + a.length + ' open</span>' : '')) + '<a href="' + WEB + url + '" target="_blank" rel="noopener" aria-label="All ' + title.toLowerCase() + ' on GitHub">GitHub ↗</a></h3>';
    h += a.length ? '<ul>' + a.slice(0, lim).map(row).join('') + '</ul>' : '<p class="none">' + (!T.at ? (busy || !tried ? 'Loading …' : 'Not available right now. The link above opens the list on GitHub.') : filter === 'us' ? 'Nothing related to Aurora here.' : empty) + '</p>';
    if (b.length && tl) h += '<p class="sub">' + tailName + '</p><ul class="old">' + b.slice(0, tl).map(row).join('') + '</ul>';
    if (a.length > lim || more[key]) h += '<button type="button" class="mo" data-more="' + key + '">' + (more[key] ? 'Show fewer' : 'Show all ' + a.length) + '</button>';
    return h + '</section>';
  }
  function paint() {
    var act = document.activeElement, fid = act && body.contains(act) && (act.dataset.id || act.dataset.more);
    body.innerHTML = col('issues', 'Issues', ['issue', 'g'], T.issues, T.closed, 'Closed last', 'No open issues right now.', '/issues') +
      col('prs', 'Pull requests', ['pr', 'g'], T.prs, T.merged, 'Merged last', 'No open pull requests right now.', '/pulls') +
      col('disc', full ? 'Latest 10 discussions' : 'Discussions', ['disc', 'b'], T.disc, null, '', 'No discussions.', '/discussions');
    if (fid) { var f = body.querySelector('[data-id="' + fid + '"],[data-more="' + fid + '"]'); if (f) f.focus({ preventScroll: true }); }
    head();
  }
  function head() {
    var r = box.querySelector('.rel'), n = T.next && T.prs.filter(function (p) { return p.n === T.next.n; })[0];
    r.innerHTML = (T.rel ? '<a href="' + e(T.rel.u) + '" target="_blank" rel="noopener">Latest release <b>' + e(T.rel.tag) + '</b>, ' + e(ago(T.rel.at)) + '</a>' : '') + (n ? '<a href="' + e(n.u) + '" target="_blank" rel="noopener">Next <b>' + e(T.next.v) + '</b> is being prepared</a>' : '');
    clock();
  }
  function clock() {
    var fresh = T.at && Date.now() - Date.parse(T.at) < EVERY * 1.6;
    box.classList.toggle('fresh', !!fresh); box.classList.toggle('busy', busy);
    var had = T.at ? 'showing the state of ' + ago(T.at) : 'nothing to show yet', h = '';
    if (until > Date.now()) h = 'GitHub\u2019s hourly limit is used up; ' + had + '; next try at ' + new Date(until).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    else if (note === 'net') h = 'Could not reach GitHub; ' + had;
    else if (note === 'part') h = 'Only partly updated; trying again in a few minutes';
    var el = box.querySelector('.when'), s = busy ? 'Asking GitHub …' : h || (T.at ? 'Updated ' + ago(T.at) : 'Not loaded yet'); if (el.textContent !== s) el.textContent = s;
  }
  function get(p, raw) {
    return fetch(p.indexOf('http') ? API + p : p, { headers: { Accept: 'application/vnd.github+json' } }).then(function (r) {
      if (r.headers.get('x-ratelimit-remaining') !== null) left = +r.headers.get('x-ratelimit-remaining'); var reset = +r.headers.get('x-ratelimit-reset') * 1000;
      if (r.headers.get('x-ratelimit-remaining') !== null && left < 6 && reset) wait(reset);
      if (r.status === 403 || r.status === 429) { wait(reset || Date.now() + 9e5); throw Error('limit'); }
      if (!r.ok) throw Error('HTTP ' + r.status);
      return raw ? r.json().then(function (j) { return [j, r]; }) : r.json();
    });
  }
  function wait(t) { until = t; try { localStorage.setItem(KEY + '-wait', t); } catch (x) { } }
  function conv(x, k) {
    var old = [].concat(T.issues, T.closed, T.prs, T.merged, T.disc).filter(function (o) { return o.k === k && o.n === x.number; })[0] || {}, pr = x.pull_request;
    var o = { n: x.number, k: k, t: x.title, u: x.html_url, by: x.user ? x.user.login : 'ghost', up: x.updated_at, c: x.comments, x: strip(x.body, 300), refs: refs(x.body), lb: (x.labels || []).map(function (l) { return l.name; }) };
    if (k === 'disc') { o.st = x.state === 'closed' ? 'closed' : x.answer_html_url ? 'answered' : 'open'; o.lb = x.category ? [x.category.name] : []; }
    else if (k === 'pr') { o.st = pr.merged_at ? 'merged' : x.state === 'closed' ? 'closed' : x.draft ? 'draft' : 'open'; o.up = pr.merged_at || o.up; o.sha = old.sha; o.ck = old.ck; o.ap = old.ap; }
    else { o.st = x.state; if (x.state === 'closed') o.up = x.closed_at || o.up; }
    if (old.l) { o.l = old.l; o.lc = old.lc === undefined ? old.c : old.lc; }
    return o;
  }
  function byDate(a, b) { return a.up < b.up ? 1 : -1; }
  function all() { return [].concat(T.issues, T.closed, T.prs, T.merged, T.disc); }
  // GitHub lists discussions oldest first: read the last page, and the one before it only now and then
  function threads(old) {
    var pg = Math.max(1, Math.ceil((T.total || 1) / 100)), url = '/discussions?per_page=100&page=';
    return get(url + pg, true).then(function (z) {
      var m = /[?&]page=(\d+)>; rel="last"/.exec(z[1].headers.get('link') || ''), last = m ? +m[1] : pg, list = z[0];
      T.total = (pg - 1) * 100 + list.length;
      var more = last > pg ? last : old && pg > 1 ? pg - 1 : 0;
      return more ? get(url + more).then(function (y) { if (more > pg) T.total = (more - 1) * 100 + y.length; return list.concat(y); }).catch(function () { return list; }) : list;
    });
  }
  function soft(p) { return p.catch(function () { return null; }); }
  function load() {
    if (busy) return; note = ''; tried = Date.now();
    if (until > Date.now()) { paint(); return; }
    busy = true; cycle++; clock(); if (!T.at) paint();
    var old = Date.now() - slow > 12e5, was = T.issues.concat(T.prs).map(function (x) { return x.n; });
    Promise.all([soft(get('/issues?state=open&sort=updated&per_page=100')), soft(get('/pulls?state=open&per_page=50')), soft(threads(old)), old ? soft(get('/releases/latest')) : null]).then(function (r) {
      if (!r[0] && !r[1] && !r[2]) throw Error('none');
      note = r[0] && r[1] && r[2] ? '' : 'part';
      var heads = {};
      if (r[1]) { T.next = null; r[1].forEach(function (p) { heads[p.number] = p.head.sha; var m = /`mbx`: [\d.]+ -> (\d+\.\d+\.\d+)/.exec(p.body || ''); if (m) T.next = { n: p.number, v: m[1] }; }); }
      if (r[2]) {
        var m = {}; T.disc.forEach(function (x) { m[x.n] = x; }); r[2].forEach(function (x) { m[x.number] = conv(x, 'disc'); });
        T.disc = Object.keys(m).map(function (n) { return m[n]; }).sort(byDate).slice(0, 10);
      }
      if (r[3]) T.rel = { tag: r[3].tag_name, at: r[3].published_at, u: r[3].html_url };
      var gone = false;
      if (r[0]) {
        var is = r[0].filter(function (x) { return !x.pull_request; }).map(function (x) { return conv(x, 'issue'); }).sort(byDate), ps = r[0].filter(function (x) { return x.pull_request; }).map(function (x) { return conv(x, 'pr'); }).sort(byDate);
        T.issues = is; T.prs = ps; var now = {}; r[0].forEach(function (x) { now[x.number] = 1; }); gone = was.some(function (n) { return !now[n]; });
      }
      // checks: for a new commit at once; again every second time while they run, failed or are missing; all of them now and then
      var todo = !r[1] || left < 20 ? [] : T.prs.filter(function (p) {
        var h = heads[p.n]; if (!h) return false; var same = p.sha === h, k = p.ck; if (!same) { p.ap = false; p.ck = null; } p.sha = h;
        return !same || !k || old || (cycle % 2 === 0 && (k.run || k.bad || !k.ok));
      }).slice(0, 4);
      return Promise.all(todo.map(function (p) {
        return soft(get('/commits/' + p.sha + '/check-runs?per_page=100').then(function (j) {
          p.ck = { ok: 0, bad: 0, run: 0 }; j.check_runs.forEach(function (c) { p.ck[c.status !== 'completed' ? 'run' : /^(success|neutral|skipped)$/.test(c.conclusion) ? 'ok' : 'bad']++; });
        }));
      }).concat(old || gone ? [soft(get('/issues?state=closed&sort=updated&per_page=40')).then(function (c) {
        if (!c) return; if (old) T.slow = slow = Date.now();
        T.closed = c.filter(function (x) { return !x.pull_request; }).map(function (x) { return conv(x, 'issue'); }).sort(byDate).slice(0, 5);
        T.merged = c.filter(function (x) { return x.pull_request && x.pull_request.merged_at; }).map(function (x) { return conv(x, 'pr'); }).sort(byDate).slice(0, 5);
      })] : []));
    }).then(function () { if (!note) T.at = new Date().toISOString(); else if (!T.at) T.at = new Date().toISOString(); save(); }).catch(function () { note = 'net'; })
      .then(function () { busy = false; paint(); Object.keys(open).forEach(function (id) { var x = open[id] && find(id); if (x) reply(x, id); }); });
  }
  function save() { try { var o = {}; ['at', 'issues', 'closed', 'prs', 'merged', 'disc', 'total', 'rel', 'next', 'slow'].forEach(function (k) { o[k] = T[k]; }); localStorage.setItem(KEY, JSON.stringify(o)); } catch (x) { } }
  function find(id) { return all().filter(function (x) { return x.k + x.n === id; })[0]; }
  function reply(x, id) {
    var ex = extra[id] || {}, known_ = x.l && (x.lc === undefined || x.lc === x.c);
    if (known_ || !x.c || ex.s === 'load' || (ex.s === 'ok' && ex.c === x.c)) return;
    if (until > Date.now()) { extra[id] = { s: 'fail' }; paint(); return; }
    var n = x.c, base = (x.k === 'disc' ? '/discussions/' : '/issues/') + x.n + '/comments?per_page=10&page=', page = Math.max(1, Math.ceil(n / 10));
    extra[id] = { s: 'load' }; paint();
    var human = function (a) { return a.filter(function (c) { return c.user && !/\[bot\]$/.test(c.user.login); }).sort(function (p, q) { return p.created_at < q.created_at ? -1 : 1; }).pop(); };
    get(base + page).then(function (a) { return human(a) || (page > 1 ? get(base + (page - 1)).then(human) : null); }).then(function (c) {
      var y = find(id); extra[id] = { s: 'ok', c: n }; if (c && y) { y.l = { by: c.user.login, at: c.created_at, x: strip(c.body, 260) }; y.lc = n; } save();
    }).catch(function () { extra[id] = { s: 'fail' }; }).then(paint);
  }
  body.addEventListener('click', function (ev) {
    var b = ev.target.closest('button'); if (!b) return;
    if (b.dataset.more) { more[b.dataset.more] = !more[b.dataset.more]; paint(); return; }
    var id = b.dataset.id, x = find(id); if (!x) return; open[id] = !open[id]; paint(); if (open[id]) reply(x, id);
  });
  box.querySelectorAll('[data-f]').forEach(function (b) { b.addEventListener('click', function () { filter = b.dataset.f; box.querySelectorAll('[data-f]').forEach(function (o) { o.setAttribute('aria-pressed', o === b); }); paint(); }); });
  var last = 0; box.querySelector('.re').addEventListener('click', function () { if (Date.now() - last > 15000) { last = Date.now(); load(); } });
  window.addEventListener('storage', function (ev) { if (ev.key === KEY && ev.newValue) try { take(JSON.parse(ev.newValue)); paint(); } catch (x) { } });
  function due() { if (seen && !document.hidden && !busy && until < Date.now() && Date.now() - tried > EVERY && (!T.at || note || Date.now() - Date.parse(T.at) > EVERY)) load(); else clock(); }
  // the first look always asks GitHub, unless another page did so in the last minute
  var begun = false; function first() { seen = true; if (begun) { due(); return; } begun = true; if (!T.at || Date.now() - Date.parse(T.at) > 60000) load(); }
  paint(); setInterval(due, 20000); document.addEventListener('visibilitychange', due);
  if ('IntersectionObserver' in window) new IntersectionObserver(function (es) { if (es[0].isIntersecting) first(); else seen = false; }, { rootMargin: '200px' }).observe(box); else first();
})();
