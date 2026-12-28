/* HBHC print and spreadsheet export tools for the History page (/hbhc-history) and team pages (/varsity, /jv).
   Loaded by the site's custom HTML block after the main HBHC script, which shares its data as window.HBHC.
   Adds:
   - Player profiles: Print profile, Print games (all or one season), Export to Excel
   - Season pages: Export season (Excel)
   - All-time stats pages: Export (Excel)
   - History home: Download all stats, Varsity all-time, JV all-time (Excel)
   - Team pages, Stats and Results tabs: download this season's stats (Excel)
   Spreadsheets are built in the browser with SheetJS (loaded only when someone exports). */
(function () {
  'use strict';
  if (window.__hbhcTools) return;
  window.__hbhcTools = 1;

  var RED = '#9b270c';
  var TN = { varsity: 'Varsity', jv: 'JV', all: 'Combined' };
  var TNL = { varsity: 'Varsity', jv: 'Junior Varsity', all: 'Combined (Varsity + JV)' };
  var XLSX_URL = 'https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js';
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  function B() { return window.HBHC || null; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function sl(s) { return String(s) === '2020-21' ? '2021' : String(s).replace('-', '–'); }
  function n(v) { return v || 0; }
  function d(v) { return v == null ? '—' : v; }
  function num(v) { return v == null || v === '' ? '' : v; }
  function pct(sv, sa) { return sa ? Math.round(sv / sa * 1000) / 1000 : ''; }
  function gaa(ga, min) { return min ? Math.round(ga * 42 / min * 100) / 100 : ''; }
  function pctTxt(sv, sa) { return sa ? (sv / sa).toFixed(3).replace(/^0/, '') : '—'; }
  function gaaTxt(ga, min) { return min ? (ga * 42 / min).toFixed(2) : '—'; }
  function slug(s) { return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
  function fd(d) { var p = String(d).split('-'); if (p.length < 3) return d; var dt = new Date(+p[0], +p[1] - 1, +p[2]); return DOW[dt.getDay()] + ', ' + MON[+p[1] - 1] + ' ' + (+p[2]) + ', ' + p[0]; }
  function seasonsOf(k) { var H = (B() || {}).HIST || {}; return Object.keys(H[k] || {}).sort(); }
  function S(k, s) { var H = (B() || {}).HIST || {}; return (H[k] || {})[s] || null; }
  function today() { var d = new Date(); return MON[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); }

  /* ---------- season files ---------- */
  var JC = {};
  function season(k, s) {
    var id = k + '-' + s;
    if (!JC[id]) JC[id] = fetch(B().SEASON_BASE + id + '.json', { cache: s === B().CUR ? 'no-cache' : 'default' })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function () { return null; });
    return JC[id];
  }
  function hasBox(k, s, J) { var X = S(k, s); return !!(J && J.games && !J.nobox && !(X && X.nostats)); }

  /* ---------- spreadsheet export ---------- */
  var XP = null;
  function xlsx() {
    if (window.XLSX) return Promise.resolve(window.XLSX);
    if (!XP) XP = new Promise(function (ok, no) {
      var s = document.createElement('script'); s.src = XLSX_URL; s.async = true;
      s.onload = function () { window.XLSX ? ok(window.XLSX) : no(); }; s.onerror = function () { XP = null; no(); };
      document.head.appendChild(s);
    });
    return XP;
  }
  function sheetName(t) { return String(t).replace(/[\\\/\?\*\[\]:]/g, ' ').slice(0, 31); }
  function csvDownload(sheets, file) {
    var out = sheets.map(function (sh) {
      return (sheets.length > 1 ? sh.name + '\n' : '') + sh.rows.map(function (r) {
        return r.map(function (v) { v = v == null ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(',');
      }).join('\n');
    }).join('\n\n');
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + out], { type: 'text/csv' }));
    a.download = file.replace(/\.xlsx$/, '.csv'); document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
  }
  /* sheets: [{name, rows:[[...]], head: number of header rows (bold row = last header row)}] */
  function save(sheets, file) {
    return xlsx().then(function (X) {
      var wb = X.utils.book_new(), used = {};
      sheets.forEach(function (sh) {
        var ws = X.utils.aoa_to_sheet(sh.rows);
        var w = [];
        sh.rows.forEach(function (r) { r.forEach(function (v, i) { var l = v == null ? 0 : String(v).length; w[i] = Math.max(w[i] || 4, Math.min(l + 2, 48)); }); });
        ws['!cols'] = w.map(function (x) { return { wch: x }; });
        var nm = sheetName(sh.name), i = 2; while (used[nm]) nm = sheetName(sh.name).slice(0, 28) + ' ' + (i++); used[nm] = 1;
        X.utils.book_append_sheet(wb, ws, nm);
      });
      X.writeFile(wb, file);
    }).catch(function () { csvDownload(sheets, file); });
  }
  function busy(btn, p) {
    var t = btn.textContent; btn.disabled = true; btn.textContent = 'Preparing…';
    return Promise.resolve(p).catch(function (e) { console.warn('[HBHC tools]', e); alert('Sorry, that download could not be prepared. Please try again.'); })
      .then(function () { btn.disabled = false; btn.textContent = t; });
  }

  /* ---------- shared row builders ---------- */
  var SKH = ['GP', 'G', 'A', 'PTS', 'PIM', 'GWG'];
  var GLH = ['GP', 'MIN', 'W', 'L', 'T', 'SO', 'SA', 'GA', 'SV', 'SV%', 'GAA'];
  function skVals(r) { return [num(r[3]), n(r[4]), n(r[5]), n(r[6]), num(r[7]), num(r[8])]; }
  function glVals(r) { return [num(r[2]), num(r[3]), n(r[4]), n(r[5]), n(r[6]), num(r[7]), num(r[8]), num(r[9]), num(r[10]), pct(n(r[10]), n(r[8])), gaa(n(r[9]), n(r[3]))]; }
  function isSkaterRow(r) { return !(r[2] && !r[6]); }
  function opp(g) { return (g.home ? 'vs ' : '@ ') + g.opp; }
  function gType(g) { return g.ty === 'P' ? 'Playoffs' : 'Regular season'; }
  function gScore(g) { return g.hs + '–' + g.os; }
  /* OT/SO only when goals were scored in those periods (some season files list OT columns for every game) */
  function extra(g) {
    var p = g.per || [], hp = g.hp || [], op = g.op || [], ot = '', i;
    for (i = 0; i < p.length; i++) {
      var x = String(p[i]), v = n(hp[i]) + n(op[i]);
      if (x === 'SO' && v) return 'SO';
      if (/OT/.test(x) && v) ot = 'OT';
    }
    return ot;
  }
  function gameRow(k, s, g) {
    var sh = g.hsh ? g.hsh[g.hsh.length - 1] : '', osh = g.osh ? g.osh[g.osh.length - 1] : '';
    return [TN[k], sl(s), g.d, g.tm || '', g.home ? 'Home' : 'Away', g.opp, gType(g), g.r, g.hs, g.os, extra(g), sh, osh, (g.pim || [])[0] == null ? '' : g.pim[0], (g.pim || [])[1] == null ? '' : g.pim[1], g.rk || ''];
  }
  var GAMEH = ['Team', 'Season', 'Date', 'Time', 'Home/Away', 'Opponent', 'Type', 'Result', 'HBHC', 'Opp', 'OT/SO', 'HBHC shots', 'Opp shots', 'HBHC PIM', 'Opp PIM', 'Rink'];
  var BOXH = ['Team', 'Season', 'Date', 'Opponent', 'Side', '#', 'Player', 'G', 'A', 'PTS', 'PIM'];
  var GBOXH = ['Team', 'Season', 'Date', 'Opponent', 'Side', '#', 'Goalie', 'MIN', 'Decision', 'SA', 'GA', 'SV', 'SV%'];
  var GOALH = ['Team', 'Season', 'Date', 'Opponent', 'Period', 'Time', 'Strength', 'Scored by', 'Goal and assists', 'GWG'];
  function addBox(k, s, g, box, gbox, goals) {
    var oname = g.opp;
    (g.hsk || []).forEach(function (r) { box.push([TN[k], sl(s), g.d, oname, 'HBHC', r[0], r[1], n(r[2]), n(r[3]), n(r[4]), n(r[5])]); });
    (g.osk || []).forEach(function (r) { box.push([TN[k], sl(s), g.d, oname, oname, r[0], r[1], n(r[2]), n(r[3]), n(r[4]), n(r[5])]); });
    (g.hg || []).forEach(function (r) { gbox.push([TN[k], sl(s), g.d, oname, 'HBHC', r[0], r[1], num(r[2]), r[3] || '', num(r[4]), num(r[5]), num(r[6]), pct(n(r[6]), n(r[4]))]); });
    (g.og || []).forEach(function (r) { gbox.push([TN[k], sl(s), g.d, oname, oname, r[0], r[1], num(r[2]), r[3] || '', num(r[4]), num(r[5]), num(r[6]), pct(n(r[6]), n(r[4]))]); });
    (g.goals || []).forEach(function (x) { goals.push([TN[k], sl(s), g.d, oname, x.per, x.time, x.str || '', x.team === 'H' ? 'HBHC' : oname, x.desc, x.gwg ? 'GWG' : '']); });
  }

  /* ---------- player data ---------- */
  function playerData(nm) {
    var b = B(), sk = [], gl = [], ro = [];
    ['varsity', 'jv'].forEach(function (k) {
      seasonsOf(k).forEach(function (s) {
        var X = S(k, s);
        (X.sk || []).forEach(function (r) { if (r[0] !== nm) return; if (X.nostats) ro.push([k, s, r[1]]); else if (isSkaterRow(r)) sk.push([k, s, r]); });
        (X.gl || []).forEach(function (r) { if (r[0] !== nm) return; if (X.nostats) ro.push([k, s, r[1]]); else gl.push([k, s, r]); });
      });
    });
    var ord = function (a, c) { return a[1] < c[1] ? 1 : a[1] > c[1] ? -1 : a[0] === 'varsity' ? -1 : 1; };
    sk.sort(ord); gl.sort(ord); ro.sort(ord);
    return { n: nm, sk: sk, gl: gl, ro: ro, psk: (b.ADJ.sk || {})[nm], pgl: (b.ADJ.gl || {})[nm] };
  }
  function careers(P) {
    var C = ['varsity', 'jv'].map(function (k) {
      var t = { gp: 0, g: 0, a: 0, p: 0, pim: 0, gwg: 0, ns: 0 }, q = { gp: 0, min: 0, w: 0, l: 0, t: 0, so: 0, sa: 0, ga: 0, sv: 0, ng: 0 };
      P.sk.forEach(function (x) { if (x[0] !== k) return; var r = x[2]; t.ns++; if (r[3] == null) t.ugp = 1; if (r[7] == null) t.upim = 1; t.gp += n(r[3]); t.g += n(r[4]); t.a += n(r[5]); t.p += n(r[6]); t.pim += n(r[7]); t.gwg += n(r[8]); });
      P.gl.forEach(function (x) { if (x[0] !== k) return; var r = x[2]; q.ng++; if (r[2] == null) q.ugp = 1; if (r[7] == null) q.uso = 1; if (r[3] == null || r[9] == null) q.umin = 1; q.gp += n(r[2]); q.min += n(r[3]); q.w += n(r[4]); q.l += n(r[5]); q.t += n(r[6]); q.so += n(r[7]); q.sa += n(r[8]); q.ga += n(r[9]); q.sv += n(r[10]); });
      if (k === 'varsity' && P.psk) { t.ns++; t.pre = 1; t.ugp = t.upim = 1; t.g += P.psk[0]; t.a += P.psk[1]; t.p += P.psk[0] + P.psk[1]; }
      if (k === 'varsity' && P.pgl) { q.ng++; q.pre = 1; q.ugp = q.uso = q.umin = 1; q.w += P.pgl[0]; q.l += P.pgl[1]; q.t += P.pgl[2]; }
      return { k: k, sk: t.ns ? t : null, gl: q.ng ? q : null };
    });
    // Combined (Varsity + JV): only when the player has lines at both levels
    function add(a, b) { var o = {}; Object.keys(a).forEach(function (x) { o[x] = typeof a[x] === 'number' ? a[x] + (b[x] || 0) : (a[x] || b[x]); }); Object.keys(b).forEach(function (x) { if (!(x in o)) o[x] = b[x]; }); return o; }
    var cs = C[0].sk && C[1].sk ? add(C[0].sk, C[1].sk) : null, cg = C[0].gl && C[1].gl ? add(C[0].gl, C[1].gl) : null;
    if (cs || cg) C.push({ k: 'all', sk: cs, gl: cg });
    return C;
  }
  function playerGames(P, only) {
    var want = {};
    P.sk.concat(P.gl).concat(P.ro).forEach(function (x) { want[x[0] + '|' + x[1]] = [x[0], x[1]]; });
    var L = Object.keys(want).map(function (id) { return want[id]; }).filter(function (w) { return !only || (w[0] + '|' + w[1]) === only; });
    return Promise.all(L.map(function (w) { return season(w[0], w[1]).then(function (J) { return [w[0], w[1], J]; }); })).then(function (R) {
      var G = [], nob = [];
      R.forEach(function (x) {
        var J = x[2]; if (!J || !J.games) return;
        if (!hasBox(x[0], x[1], J)) { nob.push(sl(x[1]) + ' ' + TN[x[0]]); return; }
        J.games.forEach(function (g) {
          var sk = (g.hsk || []).filter(function (r) { return r[1] === P.n; })[0], gl = (g.hg || []).filter(function (r) { return r[1] === P.n; })[0];
          if (sk || gl) G.push({ k: x[0], s: x[1], g: g, sk: sk, gl: gl });
        });
      });
      G.sort(function (a, c) { return a.g.d < c.g.d ? 1 : a.g.d > c.g.d ? -1 : 0; });
      return { G: G, nob: nob };
    });
  }
  function playerLine(x) {
    var ln = [];
    if (x.sk) { if (x.sk[2]) ln.push(x.sk[2] + ' G'); if (x.sk[3]) ln.push(x.sk[3] + ' A'); if (x.sk[5]) ln.push(x.sk[5] + ' PIM'); }
    if (x.gl) ln.push((x.gl[3] ? x.gl[3] + ', ' : '') + (x.gl[4] != null ? (x.gl[4] - x.gl[5]) + ' saves on ' + x.gl[4] : 'in goal'));
    return ln.join(' · ') || 'Played';
  }

  function exportPlayer(nm) {
    var P = playerData(nm), C = careers(P);
    return playerGames(P).then(function (R) {
      var nums = {}; P.sk.concat(P.gl).concat(P.ro).forEach(function (x) { var no = Array.isArray(x[2]) ? x[2][1] : x[2]; if (no != null && no !== '') nums[no] = 1; });
      var prof = [['Player', nm], ['Numbers', Object.keys(nums).map(function (x) { return '#' + x; }).join(', ')], ['Exported', today()], [], ['Career', 'GP', 'G', 'A', 'PTS', 'PIM']];
      C.forEach(function (c) { if (c.sk) prof.push([TNL[c.k] + ' (skater)' + (c.sk.pre ? ' †' : ''), c.sk.ugp ? '' : c.sk.gp, c.sk.g, c.sk.a, c.sk.p, c.sk.upim ? '' : c.sk.pim]); });
      if (C.some(function (c) { return c.gl; })) {
        prof.push([], ['Career', 'GP', 'MIN', 'W', 'L', 'T', 'SO', 'SA', 'GA', 'SV', 'SV%', 'GAA']);
        C.forEach(function (c) { var q = c.gl; if (q) prof.push([TNL[c.k] + ' (goalie)' + (q.pre ? ' †' : ''), q.ugp ? '' : q.gp, q.umin ? '' : q.min, q.w, q.l, q.t, q.uso && !q.so ? '' : q.so, q.sa, q.ga, q.sv, pct(q.sv, q.sa), q.umin ? '' : gaa(q.ga, q.min)]); });
      }
      if (P.psk || P.pgl) prof.push([], ['† Includes Varsity seasons before 2015–16 from the club\'s all-time stat sheet (games played and PIM not available). Blank = not on file.']);
      if (P.ro.length) prof.push([], ['Also on the roster (no player stats on file): ' + P.ro.map(function (x) { return sl(x[1]) + ' ' + TN[x[0]]; }).join(', ')]);
      var sheets = [{ name: 'Profile', rows: prof }];
      if (P.sk.length || P.psk) {
        var r = [['Season', 'Team', '#'].concat(SKH)];
        P.sk.forEach(function (x) { r.push([sl(x[1]), TN[x[0]], x[2][1]].concat(skVals(x[2]))); });
        if (P.psk) r.push(['Before 2015–16', 'Varsity', '', '', P.psk[0], P.psk[1], P.psk[0] + P.psk[1], '', '']);
        sheets.push({ name: 'Skater Stats', rows: r });
      }
      if (P.gl.length || P.pgl) {
        var q = [['Season', 'Team', '#'].concat(GLH)];
        P.gl.forEach(function (x) { q.push([sl(x[1]), TN[x[0]], x[2][1]].concat(glVals(x[2]))); });
        if (P.pgl) q.push(['Before 2015–16', 'Varsity', '', '', '', P.pgl[0], P.pgl[1], P.pgl[2]]);
        sheets.push({ name: 'Goalie Stats', rows: q });
      }
      var gr = [['Team', 'Season', 'Date', 'Opponent', 'Type', 'Result', 'HBHC', 'Opp', 'OT/SO', 'G', 'A', 'PTS', 'PIM', 'Goalie MIN', 'Decision', 'SA', 'GA', 'SV', 'SV%']];
      R.G.forEach(function (x) {
        var g = x.g, s = x.sk, q = x.gl;
        gr.push([TN[x.k], sl(x.s), g.d, opp(g), gType(g), g.r, g.hs, g.os, extra(g),
          s ? n(s[2]) : '', s ? n(s[3]) : '', s ? n(s[4]) : '', s ? n(s[5]) : '',
          q ? num(q[2]) : '', q ? q[3] || '' : '', q ? num(q[4]) : '', q ? num(q[5]) : '', q ? num(q[6]) : '', q ? pct(n(q[6]), n(q[4])) : '']);
      });
      if (R.nob.length) gr.push([], ['No box scores on file for: ' + R.nob.join(', ')]);
      sheets.push({ name: 'Games', rows: gr });
      return save(sheets, 'HBHC ' + nm + ' stats.xlsx');
    });
  }

  /* ---------- season, team and overall exports ---------- */
  function seasonSumRows(k, s, X, sk, gl) {
    (X.sk || []).forEach(function (r) { if (X.nostats) return; if (isSkaterRow(r)) sk.push([TN[k], sl(s), r[1], r[0]].concat(skVals(r))); });
    (X.gl || []).forEach(function (r) { if (X.nostats) return; gl.push([TN[k], sl(s), r[1], r[0]].concat(glVals(r))); });
  }
  function rosterRows(k, s, X, J, ro) {
    var seen = {};
    ((J && J.roster) || []).forEach(function (r) { seen[r[1]] = 1; ro.push([TN[k], sl(s), r[0], r[1], r[2] === 'G' ? 'Goalie' : r[2] || '']); });
    if (X) (X.sk || []).concat(X.gl || []).forEach(function (r) { if (!seen[r[0]]) { seen[r[0]] = 1; ro.push([TN[k], sl(s), r[1], r[0], '']); } });
  }
  function titlesFor(k, s) { var H = (B().HX || {})[k] || {}; return (H.titles || []).filter(function (t) { return t[0] === sl(s); }).map(function (t) { return t[1]; }).join('; '); }
  function teamRow(k, s, X) { var t = (X && X.team) || {}; return [TN[k], sl(s), num(t.gp), num(t.w), num(t.l), num(t.t), num(t.gf), num(t.ga), num(t.pim), titlesFor(k, s)]; }
  var TEAMH = ['Team', 'Season', 'GP', 'W', 'L', 'T', 'GF', 'GA', 'PIM', 'Titles'];
  var SKSH = ['Team', 'Season', '#', 'Player'].concat(SKH), GLSH = ['Team', 'Season', '#', 'Goalie'].concat(GLH);

  function collect(pairs) {
    return Promise.all(pairs.map(function (p) { return season(p[0], p[1]).then(function (J) { return [p[0], p[1], J]; }); })).then(function (R) {
      var o = { teams: [TEAMH], sk: [SKSH], gl: [GLSH], ro: [['Team', 'Season', '#', 'Player', 'Position']], games: [GAMEH], box: [BOXH], gbox: [GBOXH], goals: [GOALH] };
      R.forEach(function (x) {
        var k = x[0], s = x[1], J = x[2], X = S(k, s);
        o.teams.push(teamRow(k, s, X));
        if (X) seasonSumRows(k, s, X, o.sk, o.gl);
        rosterRows(k, s, X, J, o.ro);
        if (J && J.games) J.games.slice().sort(function (a, c) { return a.d < c.d ? -1 : a.d > c.d ? 1 : 0; }).forEach(function (g) {
          o.games.push(gameRow(k, s, g));
          if (hasBox(k, s, J)) addBox(k, s, g, o.box, o.gbox, o.goals);
        });
      });
      return o;
    });
  }
  function exportSeason(k, s) {
    return collect([[k, s]]).then(function (o) {
      var X = S(k, s), sheets = [{ name: 'Summary', rows: [['Highland Bulldogs Hockey Club'], [sl(s) + ' ' + TNL[k]], ['Exported', today()], []].concat([o.teams[0].slice(2), o.teams[1].slice(2)]) }];
      if (o.sk.length > 1) sheets.push({ name: 'Skaters', rows: o.sk.map(function (r) { return r.slice(2); }) });
      if (o.gl.length > 1) sheets.push({ name: 'Goalies', rows: o.gl.map(function (r) { return r.slice(2); }) });
      if (o.ro.length > 1 && (!X || X.nostats || o.sk.length <= 1)) sheets.push({ name: 'Roster', rows: o.ro.map(function (r) { return r.slice(2); }) });
      sheets.push({ name: 'Games', rows: o.games.map(function (r) { return r.slice(2); }) });
      if (o.box.length > 1) sheets.push({ name: 'Box Scores - Skaters', rows: o.box.map(function (r) { return r.slice(2); }) });
      if (o.gbox.length > 1) sheets.push({ name: 'Box Scores - Goalies', rows: o.gbox.map(function (r) { return r.slice(2); }) });
      if (o.goals.length > 1) sheets.push({ name: 'Scoring', rows: o.goals.map(function (r) { return r.slice(2); }) });
      return save(sheets, 'HBHC ' + TNL[k] + ' ' + s + ' stats.xlsx');
    });
  }
  function allTime(k, type) {
    var b = B(), M = {}, ks = k === 'all' ? ['varsity', 'jv'] : [k];
    ks.forEach(function (kk) { seasonsOf(kk).forEach(function (s) {
      var X = S(kk, s); if (X.nostats) return;
      (type === 'sk' ? X.sk : X.gl || []).forEach(function (r) {
        if (type === 'sk') {
          var c = M[r[0]] = M[r[0]] || { n: r[0], ss: [], gp: 0, g: 0, a: 0, p: 0, pim: 0, gwg: 0 };
          if (r[3] == null) c.ugp = 1; if (r[7] == null) c.upim = 1;
          c.gp += n(r[3]); c.g += n(r[4]); c.a += n(r[5]); c.p += n(r[6]); c.pim += n(r[7]); c.gwg += n(r[8]); c.ss.push(s);
        } else {
          var q = M[r[0]] = M[r[0]] || { n: r[0], ss: [], gp: 0, min: 0, w: 0, l: 0, t: 0, so: 0, sa: 0, ga: 0, sv: 0 };
          if (r[2] == null) q.ugp = 1; if (r[7] == null) q.uso = 1; if (r[3] == null || r[9] == null) q.umin = 1;
          q.gp += n(r[2]); q.min += n(r[3]); q.w += n(r[4]); q.l += n(r[5]); q.t += n(r[6]); q.so += n(r[7]); q.sa += n(r[8]); q.ga += n(r[9]); q.sv += n(r[10]); q.ss.push(s);
        }
      });
    }); });
    if (k !== 'jv') {
      var A = type === 'sk' ? b.ADJ.sk : b.ADJ.gl;
      Object.keys(A || {}).forEach(function (nm) {
        var v = A[nm], c = M[nm] || (M[nm] = type === 'sk' ? { n: nm, ss: [], gp: 0, g: 0, a: 0, p: 0, pim: 0, gwg: 0 } : { n: nm, ss: [], gp: 0, min: 0, w: 0, l: 0, t: 0, so: 0, sa: 0, ga: 0, sv: 0 });
        c.pre = 1; c.ugp = c.upim = c.uso = c.umin = 1; if (type === 'sk') { c.g += v[0]; c.a += v[1]; c.p += v[0] + v[1]; } else { c.w += v[0]; c.l += v[1]; c.t += v[2]; }
      });
    }
    var L = Object.keys(M).map(function (x) { return M[x]; });
    if (type === 'sk') L = L.filter(function (c) { return (c.gp && !c.ugp) || c.p || c.pim || c.pre; });
    L.sort(type === 'sk' ? function (a, c) { return c.p - a.p || c.g - a.g || a.n.localeCompare(c.n); } : function (a, c) { return c.w - a.w || a.n.localeCompare(c.n); });
    function yrs(c) { var ss = c.ss.slice().sort(); if (!ss.length) return 'before 2015–16'; var f = ss[0], l = ss[ss.length - 1]; return (f === l ? sl(f) : f.slice(0, 4) + '–' + (+l.slice(0, 4) + 1).toString().slice(2)) + (c.pre ? ' †' : ''); }
    var rows = type === 'sk' ? [['Player', 'Years', 'GP', 'G', 'A', 'PTS', 'PIM']] : [['Goalie', 'Years', 'GP', 'MIN', 'W', 'L', 'T', 'SO', 'SA', 'GA', 'SV', 'SV%', 'GAA']];
    L.forEach(function (c) {
      var only = !c.ss.length;
      rows.push(type === 'sk' ? [c.n, yrs(c), c.ugp ? '' : c.gp, c.g, c.a, c.p, c.upim ? '' : c.pim]
        : [c.n, yrs(c), c.ugp ? '' : c.gp, c.umin ? '' : c.min, c.w, c.l, c.t, only || (c.uso && !c.so) ? '' : c.so, only ? '' : c.sa, only ? '' : c.ga, only ? '' : c.sv, only ? '' : pct(c.sv, c.sa), only || c.umin ? '' : gaa(c.ga, c.min)]);
    });
    rows.push([], [(k !== 'jv' ? '† Includes totals from the club\'s all-time stat sheet. ' : '') + (k === 'all' ? 'Combined = Varsity + JV for the same player. ' : '') + 'Blank = not on file: most seasons before 2015–16 have no games played or penalty minutes.']);
    return rows;
  }
  function earlyRows(ks) {
    var r = [];
    ks.forEach(function (k) { (((B().HX || {})[k] || {}).early || []).forEach(function (e) { r.push([TN[k], e[0], e[1], e[2], e[3] || '']); }); });
    return r.length ? [['Team', 'Season', 'Division', 'Finish', 'Title']].concat(r) : null;
  }
  function exportTeams(ks, file) {
    var pairs = []; ks.forEach(function (k) { seasonsOf(k).slice().reverse().forEach(function (s) { pairs.push([k, s]); }); });
    return collect(pairs).then(function (o) {
      var sheets = [{ name: 'Seasons', rows: o.teams }];
      ks.concat(ks.length > 1 ? ['all'] : []).forEach(function (k) {
        sheets.push({ name: TN[k] + ' All-Time Skaters', rows: allTime(k, 'sk') });
        sheets.push({ name: TN[k] + ' All-Time Goalies', rows: allTime(k, 'gl') });
      });
      sheets.push({ name: 'Skater Seasons', rows: o.sk }, { name: 'Goalie Seasons', rows: o.gl }, { name: 'Rosters', rows: o.ro }, { name: 'Games', rows: o.games },
        { name: 'Box Scores - Skaters', rows: o.box }, { name: 'Box Scores - Goalies', rows: o.gbox }, { name: 'Scoring', rows: o.goals });
      var e = earlyRows(ks); if (e) sheets.push({ name: 'Before 2013-14', rows: e });
      return save(sheets, file);
    });
  }

  /* ---------- printing ---------- */
  var PCSS = '@page{size:letter;margin:0}*{box-sizing:border-box}body{font-family:Poppins,"Segoe UI",Arial,sans-serif;color:#1a1a1a;margin:0;font-size:12px;-webkit-print-color-adjust:exact;print-color-adjust:exact}' +
    '.page{max-width:8.5in;margin:0 auto;padding:0 .5in}table.pw{width:100%;border-collapse:collapse}table.pw>thead>tr>td,table.pw>tfoot>tr>td,table.pw>tbody>tr>td{padding:0;border:0;background:none!important;text-align:left}.pw-sp{height:.5in}table.pw>tbody>tr{page-break-inside:auto;break-inside:auto}.hd{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:4px solid ' + RED + ';padding-bottom:8px;margin-bottom:16px}.club{font:700 15px Oswald,"Arial Narrow",sans-serif;letter-spacing:.08em;text-transform:uppercase;color:' + RED + '}.hd small{color:#777;font-size:10px}' +
    '.top{display:grid;grid-template-columns:2.1in 1fr;gap:22px;align-items:start;margin-bottom:16px}.pic{aspect-ratio:4/5;border-radius:8px;overflow:hidden;background:#141414;display:flex;align-items:center;justify-content:center}.pic img{width:100%;height:100%;object-fit:cover;display:block}.pic span{font:56px Oswald,sans-serif;color:' + RED + '}' +
    '.kick{font:600 10px Poppins,sans-serif;letter-spacing:.16em;text-transform:uppercase;color:' + RED + '}.name{font:700 30px/1.05 Oswald,"Arial Narrow",sans-serif;margin:4px 0 6px;text-transform:uppercase}.sub{color:#555;font-size:12px;margin-bottom:12px;line-height:1.5}' +
    '.grp{margin:0 0 10px}.gl{font:600 10px Poppins,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#555;margin:0 0 4px}.sts{display:flex;flex-wrap:wrap;gap:6px}.st{border:1px solid #ddd;border-radius:6px;padding:5px 10px;min-width:62px;text-align:center}.st b{display:block;font:18px Oswald,sans-serif}.st span{font:600 9px Poppins,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:' + RED + '}' +
    'h2{font:700 16px Oswald,"Arial Narrow",sans-serif;text-transform:uppercase;letter-spacing:.04em;margin:16px 0 6px;color:#141414}h3{font:600 13px Oswald,sans-serif;text-transform:uppercase;margin:14px 0 4px;color:' + RED + '}h3 small{color:#888;font:400 11px Poppins,sans-serif;text-transform:none}' +
    'table{width:100%;border-collapse:collapse;font-size:11px;page-break-inside:auto}tr{page-break-inside:avoid}th{background:#141414;color:#fff;font:600 9px Poppins,sans-serif;letter-spacing:.06em;text-transform:uppercase;padding:5px 6px;text-align:center}td{padding:4px 6px;border-bottom:1px solid #eee;text-align:center}th.l,td.l{text-align:left}tbody tr:nth-child(even) td{background:#faf7f6}tr.tot td{background:#f3e5e1;font-weight:600}' +
    '.W{color:#2e7d32;font-weight:700}.L{color:' + RED + ';font-weight:700}.T{color:#777;font-weight:700}.note{color:#777;font-size:10px;margin-top:10px}';
  /* Prints through a hidden frame on the page, so pop-up blockers don't get in the way. */
  function printDoc(title, body) {
    var old = document.getElementById('hbt-print'); if (old) old.remove();
    var f = document.createElement('iframe'); f.id = 'hbt-print'; f.title = title;
    var review = !!window.__hbtNoPrint;
    f.setAttribute('style', review ? 'position:fixed;inset:40px;width:calc(100% - 80px);height:calc(100% - 80px);z-index:99999;background:#fff;border:2px solid ' + RED + ';box-shadow:0 0 0 9999px rgba(0,0,0,.5)'
      : 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden');
    document.body.appendChild(f);
    var d = f.contentWindow.document;
    d.open();
    d.write('<!doctype html><html><head><meta charset="utf-8"><title>' + esc(title) + '</title><link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Poppins:wght@400;600&display=swap" rel="stylesheet"><style>' + PCSS + '</style></head><body>' +
      '<div class="page"><table class="pw"><thead><tr><td><div class="pw-sp"></div></td></tr></thead><tfoot><tr><td><div class="pw-sp"></div></td></tr></tfoot><tbody><tr><td><div class="hd"><div class="club">Highland Bulldogs Hockey Club</div><small>highlandbulldogshockeyclub.com</small></div>' + body + '</td></tr></tbody></table></div></body></html>');
    d.close();
    if (review) return;
    var w = f.contentWindow, done = 0;
    function go() { if (done++) return; setTimeout(function () { try { w.focus(); w.print(); } catch (e) { } setTimeout(function () { f.remove(); }, 60000); }, 300); }
    var im = [].slice.call(d.images), left = im.length;
    function fonts() { (d.fonts && d.fonts.ready ? d.fonts.ready : Promise.resolve()).then(go); setTimeout(go, 4000); }
    if (!left) fonts(); else im.forEach(function (i) { if (i.complete) { if (--left === 0) fonts(); } else i.onload = i.onerror = function () { if (--left === 0) fonts(); }; });
  }
  function statBox(lab, v) { return '<div class="st"><b>' + esc(v) + '</b><span>' + lab + '</span></div>'; }
  function printProfile(pv, nm) {
    var P = playerData(nm), C = careers(P);
    var img = pv.querySelector('.pv-pic img');
    var nums = {}; P.sk.concat(P.gl).concat(P.ro).forEach(function (x) { var no = Array.isArray(x[2]) ? x[2][1] : x[2]; if (no != null && no !== '') nums[no] = 1; });
    var kick = (pv.querySelector('.ht-kicker') || {}).textContent || 'Player profile', sub = (pv.querySelector('.pv-sub') || {}).textContent || '';
    var both = (P.sk.length || P.psk) && (P.gl.length || P.pgl);
    var big = C.map(function (c) {
      var h = '';
      if (c.gl) { var q = c.gl; h += '<div class="grp"><div class="gl">' + TN[c.k] + ' career' + (both ? ' · goalie' : '') + '</div><div class="sts">' + statBox('Games', q.ugp ? '—' : q.gp || '—') + statBox('Record', q.w + '-' + q.l + '-' + q.t) + statBox('Save %', pctTxt(q.sv, q.sa)) + statBox('Shutouts', q.uso && !q.so ? '—' : q.so) + '</div></div>'; }
      if (c.sk) { var t = c.sk; h += '<div class="grp"><div class="gl">' + TN[c.k] + ' career' + (both ? ' · skater' : '') + '</div><div class="sts">' + statBox('Games', t.ugp ? '—' : t.gp || '—') + statBox('Goals', t.g) + statBox('Assists', t.a) + statBox('Points', t.p) + statBox('PIM', t.upim ? '—' : t.pim) + '</div></div>'; }
      return h;
    }).join('');
    var h = '<div class="top"><div class="pic">' + (img ? '<img src="' + esc(img.currentSrc || img.src) + '" alt="">' : '<span>' + esc(Object.keys(nums)[0] || '') + '</span>') + '</div><div><div class="kick">' + esc(kick) + '</div><div class="name">' + esc(nm) + '</div><div class="sub">' + esc(sub) + '</div>' + big + '</div></div>';
    if (P.sk.length || P.psk) {
      h += '<h2>Skater Stats</h2><table><thead><tr><th class="l">Season</th><th class="l">Team</th><th>#</th><th>GP</th><th>G</th><th>A</th><th>PTS</th><th>PIM</th></tr></thead><tbody>' +
        P.sk.map(function (x) { var r = x[2]; return '<tr><td class="l"><b>' + sl(x[1]) + '</b></td><td class="l">' + TN[x[0]] + '</td><td>' + esc(r[1]) + '</td><td>' + d(r[3]) + '</td><td>' + d(r[4]) + '</td><td>' + d(r[5]) + '</td><td><b>' + d(r[6]) + '</b></td><td>' + d(r[7]) + '</td></tr>'; }).join('') +
        (P.psk ? '<tr><td class="l"><b>Before 2015–16</b></td><td class="l">Varsity</td><td></td><td>—</td><td>' + P.psk[0] + '</td><td>' + P.psk[1] + '</td><td><b>' + (P.psk[0] + P.psk[1]) + '</b></td><td>—</td></tr>' : '') +
        C.map(function (c) { var t = c.sk; return t ? '<tr class="tot"><td class="l" colspan="3">' + TN[c.k] + ' career</td><td>' + (t.ugp ? '—' : t.gp || '—') + '</td><td>' + t.g + '</td><td>' + t.a + '</td><td>' + t.p + '</td><td>' + (t.upim ? '—' : t.pim) + '</td></tr>' : ''; }).join('') + '</tbody></table>';
    }
    if (P.gl.length || P.pgl) {
      h += '<h2>Goalie Stats</h2><table><thead><tr><th class="l">Season</th><th class="l">Team</th><th>#</th><th>GP</th><th>W-L-T</th><th>SO</th><th>SA</th><th>GA</th><th>SV%</th><th>GAA</th></tr></thead><tbody>' +
        P.gl.map(function (x) { var r = x[2]; return '<tr><td class="l"><b>' + sl(x[1]) + '</b></td><td class="l">' + TN[x[0]] + '</td><td>' + esc(r[1]) + '</td><td>' + n(r[2]) + '</td><td>' + n(r[4]) + '-' + n(r[5]) + '-' + n(r[6]) + '</td><td>' + n(r[7]) + '</td><td>' + n(r[8]) + '</td><td>' + n(r[9]) + '</td><td><b>' + pctTxt(n(r[10]), n(r[8])) + '</b></td><td>' + gaaTxt(n(r[9]), n(r[3])) + '</td></tr>'; }).join('') +
        (P.pgl ? '<tr><td class="l"><b>Before 2015–16</b></td><td class="l">Varsity</td><td></td><td>—</td><td>' + P.pgl.join('-') + '</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td></tr>' : '') +
        C.map(function (c) { var q = c.gl; return q ? '<tr class="tot"><td class="l" colspan="3">' + TN[c.k] + ' career</td><td>' + (q.ugp ? '—' : q.gp || '—') + '</td><td>' + q.w + '-' + q.l + '-' + q.t + '</td><td>' + (q.uso && !q.so ? '—' : q.so) + '</td><td>' + q.sa + '</td><td>' + q.ga + '</td><td>' + pctTxt(q.sv, q.sa) + '</td><td>' + gaaTxt(q.ga, q.min) + '</td></tr>' : ''; }).join('') + '</tbody></table>';
    }
    if (P.ro.length) h += '<p class="note">Also on the roster: ' + P.ro.map(function (x) { return sl(x[1]) + ' ' + TN[x[0]]; }).join(', ') + ' (player stats from those seasons aren\'t available).</p>';
    h += '<p class="note">Stats from MVCHA (2015–16 to 2025–26) and GameSheet (2026–27), regular season and playoffs.' + (P.psk || P.pgl ? ' Varsity totals before 2015–16 are from the club\'s all-time stat sheet.' : '') + '</p>';
    printDoc(nm + ' – HBHC player profile', h);
  }
  function printGames(nm, only) {
    var P = playerData(nm);
    return playerGames(P, only).then(function (R) {
      var by = {}, order = [];
      R.G.forEach(function (x) { var id = x.s + '|' + x.k; if (!by[id]) { by[id] = []; order.push(id); } by[id].push(x); });
      var label = only ? sl(only.split('|')[1]) + ' ' + TNL[only.split('|')[0]] : 'All seasons';
      var h = '<div class="kick">Player games · ' + esc(label) + '</div><div class="name">' + esc(nm) + '</div>';
      if (!R.G.length) h += '<p>No box scores on file for this selection.</p>';
      order.forEach(function (id) {
        var L = by[id], x0 = L[0], goalie = L.some(function (x) { return x.gl; }), skater = L.some(function (x) { return x.sk; });
        var w = 0, l = 0, t = 0, tg = 0, ta = 0, tp = 0, tpim = 0, tsa = 0, tga = 0;
        h += '<h3>' + sl(x0.s) + ' ' + TNL[x0.k] + ' <small>' + L.length + ' game' + (L.length > 1 ? 's' : '') + '</small></h3><table><thead><tr><th class="l">Date</th><th class="l">Opponent</th><th>Result</th><th>Score</th>' +
          (skater ? '<th>G</th><th>A</th><th>PTS</th><th>PIM</th>' : '') + (goalie ? '<th>Dec</th><th>SA</th><th>GA</th><th>SV</th><th>SV%</th>' : '') + '</tr></thead><tbody>' +
          L.map(function (x) {
            var g = x.g, s = x.sk, q = x.gl; if (g.r === 'W') w++; else if (g.r === 'L') l++; else t++;
            if (s) { tg += n(s[2]); ta += n(s[3]); tp += n(s[4]); tpim += n(s[5]); }
            if (q) { tsa += n(q[4]); tga += n(q[5]); }
            return '<tr><td class="l">' + fd(g.d) + '</td><td class="l">' + esc(opp(g)) + (g.ty === 'P' ? ' <small>(Playoffs)</small>' : '') + '</td><td class="' + g.r + '">' + g.r + '</td><td>' + gScore(g) + (extra(g) ? ' ' + extra(g) : '') + '</td>' +
              (skater ? (s ? '<td>' + n(s[2]) + '</td><td>' + n(s[3]) + '</td><td><b>' + n(s[4]) + '</b></td><td>' + n(s[5]) + '</td>' : '<td colspan="4">—</td>') : '') +
              (goalie ? (q ? '<td>' + esc(q[3] || '') + '</td><td>' + num(q[4]) + '</td><td>' + num(q[5]) + '</td><td>' + num(q[6]) + '</td><td>' + pctTxt(n(q[6]), n(q[4])) + '</td>' : '<td colspan="5">—</td>') : '') + '</tr>';
          }).join('') +
          '<tr class="tot"><td class="l" colspan="2">Totals</td><td colspan="2">' + w + '-' + l + '-' + t + '</td>' + (skater ? '<td>' + tg + '</td><td>' + ta + '</td><td>' + tp + '</td><td>' + tpim + '</td>' : '') +
          (goalie ? '<td></td><td>' + tsa + '</td><td>' + tga + '</td><td>' + (tsa - tga) + '</td><td>' + pctTxt(tsa - tga, tsa) + '</td>' : '') + '</tr></tbody></table>';
      });
      if (R.nob.length) h += '<p class="note">No box scores on file for: ' + esc(R.nob.join(', ')) + '.</p>';
      h += '<p class="note">Box scores from MVCHA (2015–16 to 2025–26) and GameSheet (2026–27).</p>';
      printDoc(nm + ' – games – ' + label, h);
    });
  }

  /* ---------- buttons ---------- */
  var BCSS = '#hbhc-team .hbt-tools{display:inline-flex;flex-wrap:wrap;gap:6px;align-items:center}#hbhc-team .hbt-tools button,#hbhc-team .hbt-dl button{background:#fff;border:1.5px solid ' + RED + ';color:' + RED + ';border-radius:999px;padding:7px 16px;font:600 13px Poppins,sans-serif;cursor:pointer}' +
    '#hbhc-team .hbt-tools button:hover,#hbhc-team .hbt-dl button:hover{background:' + RED + ';color:#fff}#hbhc-team .hbt-tools button:disabled,#hbhc-team .hbt-dl button:disabled{opacity:.6;cursor:wait}' +
    '#hbhc-team .hbt-menu{position:relative;display:inline-block}#hbhc-team .hbt-pop{position:absolute;right:0;top:calc(100% + 6px);z-index:50;background:#fff;border:1px solid #ddd;border-radius:10px;box-shadow:0 8px 24px rgba(0,0,0,.15);padding:6px;min-width:210px;max-height:320px;overflow:auto}' +
    '#hbhc-team .hbt-pop button{display:block;width:100%;text-align:left;border:0;border-radius:6px;background:#fff;color:#1a1a1a;padding:8px 12px;font:400 13px Poppins,sans-serif;margin:0}#hbhc-team .hbt-pop button:hover{background:#f3e5e1;color:#1a1a1a}#hbhc-team .hbt-pop button.b{font-weight:600}' +
    '#hbhc-team .hbt-dl{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:4px 0 18px}#hbhc-team .hbt-dl span{font-size:13px;color:#555;margin-right:4px}' +
    '#hbhc-team .hs-nav .hbt-tools{margin-left:6px}#hbhc-team .hs-nav .hbt-tools button{margin-left:0}';
  function addCSS() { if (document.getElementById('hbt-css')) return; var s = document.createElement('style'); s.id = 'hbt-css'; s.textContent = BCSS; document.head.appendChild(s); }
  function btn(label, fn, cls) { var b = document.createElement('button'); b.type = 'button'; b.textContent = label; if (cls) b.className = cls; b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); fn(b); }; return b; }
  function closePops() { Array.prototype.forEach.call(document.querySelectorAll('#hbhc-team .hbt-pop'), function (p) { p.remove(); }); }
  document.addEventListener('click', function (e) { if (!(e.target.closest && e.target.closest('.hbt-pop'))) closePops(); });

  function playerTools(pv) {
    var nm = pv.getAttribute('data-n'), nav = pv.querySelector('.hs-nav');
    if (!nm || !nav) return;
    var old = nav.querySelector('.hbt-tools');
    if (old && old.getAttribute('data-n') === nm) return;
    if (old) old.remove();
    var box = document.createElement('span'); box.className = 'hbt-tools'; box.setAttribute('data-n', nm);
    box.appendChild(btn('Print profile', function () { printProfile(pv, nm); }));
    var menu = document.createElement('span'); menu.className = 'hbt-menu';
    menu.appendChild(btn('Print games ▾', function () {
      var open = menu.querySelector('.hbt-pop'); closePops(); if (open) return;
      var P = playerData(nm), ids = {};
      P.sk.concat(P.gl).forEach(function (x) { ids[x[0] + '|' + x[1]] = 1; });
      var pop = document.createElement('div'); pop.className = 'hbt-pop';
      pop.appendChild(btn('All games', function (b) { closePops(); busy(b, printGames(nm)); }, 'b'));
      Object.keys(ids).sort(function (a, c) { var x = a.split('|'), y = c.split('|'); return x[1] < y[1] ? 1 : x[1] > y[1] ? -1 : x[0] === 'varsity' ? -1 : 1; }).forEach(function (id) {
        var p = id.split('|'); pop.appendChild(btn(sl(p[1]) + ' ' + TNL[p[0]], function (b) { closePops(); busy(b, printGames(nm, id)); }));
      });
      menu.appendChild(pop);
    }));
    box.appendChild(menu);
    box.appendChild(btn('Export to Excel', function (b) { busy(b, exportPlayer(nm)); }));
    var share = nav.querySelector('.pv-share'), host = share ? share.parentNode : nav;
    host.insertBefore(box, share || null);
  }
  function seasonTools(sv, k) {
    var s = sv.getAttribute('data-s'), nav = sv.querySelector('.hs-nav');
    if (!s || !nav) return;
    var old = nav.querySelector('.hbt-tools');
    if (old && old.getAttribute('data-id') === k + s) return;
    if (old) old.remove();
    var box = document.createElement('span'); box.className = 'hbt-tools'; box.setAttribute('data-id', k + s);
    box.appendChild(btn('Export season to Excel', function (b) { busy(b, exportSeason(k, s)); }));
    var share = nav.querySelector('.hs-share'), host = share ? share.parentNode : nav;
    host.insertBefore(box, share || null);
  }
  function allTimeTools(atv) {
    var nav = atv.querySelector('.hs-nav'); if (!nav || nav.querySelector('.hbt-tools')) return;
    var box = document.createElement('span'); box.className = 'hbt-tools';
    box.appendChild(btn('Export to Excel', function (b) {
      var on = atv.querySelector('.at-k button.on'), k = on ? on.getAttribute('data-k') : 'varsity';
      busy(b, k === 'all' ? exportTeams(['varsity', 'jv'], 'HBHC combined all-time stats.xlsx') : exportTeams([k], 'HBHC ' + TNL[k] + ' all-time stats.xlsx'));
    }));
    var share = nav.querySelector('.at-share'), host = share ? share.parentNode : nav;
    host.insertBefore(box, share || null);
  }
  function homeTools(main) {
    if (main.querySelector('.hbt-dl')) return;
    var anchor = main.querySelector('.hx-lb'); if (!anchor) return;
    var sec = document.createElement('div'); sec.className = 'ht-sec'; sec.textContent = 'Download Stats';
    var dl = document.createElement('div'); dl.className = 'hbt-dl';
    var lab = document.createElement('span'); lab.textContent = 'Excel spreadsheets with every season, player and game on file:'; dl.appendChild(lab);
    dl.appendChild(btn('All HBHC stats', function (b) { busy(b, exportTeams(['varsity', 'jv'], 'HBHC all stats.xlsx')); }));
    dl.appendChild(btn('Varsity all-time', function (b) { busy(b, exportTeams(['varsity'], 'HBHC Varsity all-time stats.xlsx')); }));
    dl.appendChild(btn('Junior Varsity all-time', function (b) { busy(b, exportTeams(['jv'], 'HBHC Junior Varsity all-time stats.xlsx')); }));
    anchor.parentNode.insertBefore(dl, anchor.nextSibling);
    anchor.parentNode.insertBefore(sec, dl);
  }
  function teamPageTools(root) {
    var k = root.getAttribute('data-team'); if (!k || !B()) return;
    ['stats', 'results'].forEach(function (p) {
      var tab = root.querySelector('[data-p="' + p + '"]'); if (!tab || tab.querySelector('.hbt-dl')) return;
      var dl = document.createElement('div'); dl.className = 'hbt-dl';
      dl.appendChild(btn('Download ' + sl(B().CUR) + ' ' + TNL[k] + ' stats (Excel)', function (b) {
        busy(b, season(k, B().CUR).then(function (J) {
          if (J && J.sum) { var H = B().HIST; H[k] = H[k] || {}; if (!H[k][B().CUR]) H[k][B().CUR] = J.sum; }
          return exportSeason(k, B().CUR);
        }));
      }));
      tab.insertBefore(dl, tab.firstChild);
    });
  }

  function scan() {
    var root = document.getElementById('hbhc-team'); if (!root || !B()) return;
    addCSS();
    if (root.getAttribute('data-team')) { teamPageTools(root); return; }
    if (root.getAttribute('data-page') !== 'hbhc-history') return;
    var pv = root.querySelector('.hx-pv'); if (pv && !pv.hidden) playerTools(pv);
    var atv = root.querySelector('.hx-at'); if (atv && !atv.hidden) allTimeTools(atv);
    var main = root.querySelector('.hx-main'); if (main && !main.hidden) homeTools(main);
    Array.prototype.forEach.call(root.querySelectorAll('.hx-pr'), function (pr) {
      if (pr.hidden) return; var sv = pr.querySelector('.hh-sv'); if (sv && !sv.hidden) seasonTools(sv, pr.getAttribute('data-k'));
    });
  }
  var queued = 0;
  function later() { if (queued) return; queued = 1; setTimeout(function () { queued = 0; scan(); }, 60); }
  function start() {
    var root = document.getElementById('hbhc-team');
    if (!root) return false;
    new MutationObserver(later).observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'data-n', 'data-s'] });
    scan(); return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);

  window.HBHCTools = { exportPlayer: exportPlayer, exportSeason: exportSeason, exportTeams: exportTeams, printProfile: printProfile, printGames: printGames };
})();

/* Past seasons: show "Photo unavailable" instead of "Photo coming soon" */
(function () {
  function current() { var d = new Date(), y = d.getFullYear(); if (d.getMonth() < 6) y -= 1; return y + '-' + String((y + 1) % 100).padStart(2, '0'); }
  function fix() {
    var cur = current();
    var els = document.querySelectorAll('.hs-soon');
    for (var i = 0; i < els.length; i++) {
      var sv = els[i].closest('[data-s]');
      var s = sv ? sv.getAttribute('data-s') : '';
      var want = (s && s !== cur) ? 'Photo unavailable' : 'Photo coming soon';
      if (els[i].textContent !== want) els[i].textContent = want;
    }
  }
  function start() {
    if (!document.body) return false;
    new MutationObserver(function () { fix(); }).observe(document.body, { childList: true, subtree: true });
    fix(); return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* Photo credit: albums.json entries with "cr" (credit) and "u" (original gallery URL) */
(function () {
  var map = null, hosted = {}, urls = {};
  function kind(u) { return /goo\.gl|google\./i.test(u) ? 'g' : /hgfphoto/i.test(u) ? 'h' : /shutterfly/i.test(u) ? 's' : ''; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function load() {
    var src = (document.querySelector('script[src*="history-tools.js"]') || {}).src || '';
    var base = src ? src.replace(/history-tools\.js.*$/, '') : 'https://kevinthole-hbhc.github.io/bulldogs-schedule/';
    fetch(base + 'albums.json').then(function (r) { return r.json(); }).then(function (a) {
      map = {};
      hosted = {}; urls = {};
      (a.albums || []).forEach(function (x) {
        if (x.cr) { var cl = [{ cr: x.cr, u: x.u || '' }]; if (x.cr2) cl.push({ cr: x.cr2, u: x.u2 || '' }); map[x.team + '-' + x.d] = cl; }
        var dt = new Date(x.d + 'T12:00:00');
        var hk = x.team + '|' + dt.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
        hosted[hk] = (hosted[hk] || '') + (x.u ? kind(x.u) || '*' : '*') + (x.u2 ? kind(x.u2) : '');
        if (x.u) urls[x.u.replace(/\/+$/, '')] = 1;
        if (x.u2) urls[x.u2.replace(/\/+$/, '')] = 1;
      });
      fix();
    }).catch(function () {});
  }
  function fix() {
    if (!map) return;
    var cards = document.querySelectorAll('a.hx-card[data-al]');
    for (var i = 0; i < cards.length; i++) {
      var c = map[cards[i].getAttribute('data-al')], ci = cards[i].querySelector('.hx-ci');
      if (!c || !ci || ci.querySelector('.hx-cr')) continue;
      var s = document.createElement('div'); s.className = 'hx-cr hp-s';
      s.style.cssText = 'margin-top:2px;opacity:.75;';
      s.appendChild(document.createTextNode('Photos: '));
      c.forEach(function (it, n) {
        if (n) s.appendChild(document.createTextNode(' & '));
        var sp = document.createElement('span'); sp.textContent = it.cr + (it.u ? ' ↗' : '');
        if (it.u) {
          sp.style.textDecoration = 'underline'; sp.style.cursor = 'pointer';
          sp.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); window.open(it.u, '_blank', 'noopener'); });
        }
        s.appendChild(sp);
      });
      ci.appendChild(s);
    }
    var ext = document.querySelectorAll('a.hx-card:not([data-al])');
    for (var j = 0; j < ext.length; j++) {
      var tx = ext[j].textContent || '';
      if (!/\u2197/.test(tx)) continue;
      var tm = /varsity/i.test((ext[j].querySelector('.hx-tm') || {}).textContent || tx) ? 'varsity' : 'jv';
      var ds = ((ext[j].querySelector('.hp-s') || {}).textContent || '').split('\u00b7')[0].trim();
      var hv = hosted[tm + '|' + ds] || '', href = (ext[j].getAttribute('href') || '').replace(/\/+$/, '');
      var tk = /google/i.test(tx) ? 'g' : /hgf/i.test(tx) ? 'h' : /shutterfly/i.test(tx) ? 's' : (kind(href) || '?');
      var hide = urls[href] || (hv && (hv.indexOf('*') >= 0 || hv.indexOf(tk) >= 0));
      if (hide && ext[j].style.display !== 'none') ext[j].style.display = 'none';
    }
    var g = document.getElementById('hbhc-gal');
    if (g) {
      var m = (location.hash || '').match(/^#photos-(.+)$/), k = m ? decodeURIComponent(m[1]) : '';
      var gs = g.querySelector('.g-s'), cc = map[k];
      if (gs && cc && !gs.querySelector('.g-cr')) {
        var sp = document.createElement('span'); sp.className = 'g-cr';
        sp.innerHTML = ' · Photos by ' + cc.map(function (it) { return it.u ? '<a href="' + esc(it.u) + '" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">' + esc(it.cr) + ' ↗</a>' : esc(it.cr); }).join(' & ');
        gs.appendChild(sp);
      }
    }
  }
  function start() {
    if (!document.body) return false;
    new MutationObserver(function () { fix(); }).observe(document.body, { childList: true, subtree: true });
    window.addEventListener('hashchange', function () { setTimeout(fix, 50); });
    load(); return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* The 2020-21 season was played entirely in spring/summer 2021 (COVID delay), so it is shown as "2021".
   Display only: data keys, file names and page anchors keep "2020-21". */
(function () {
  if (window.__hbhc2021) return; window.__hbhc2021 = 1;
  var RE = /\b2020\s*[-\u2013\u2014]\s*(?:20)?21\b/g;
  function fixNode(root) {
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null), t, L = [];
    while ((t = w.nextNode())) { var p = t.parentNode; if (p && /^(SCRIPT|STYLE|TEXTAREA)$/.test(p.nodeName)) continue; RE.lastIndex = 0; if (RE.test(t.nodeValue)) L.push(t); }
    L.forEach(function (n) { n.nodeValue = n.nodeValue.replace(RE, '2021'); });
    var a = root.querySelectorAll ? root.querySelectorAll('[aria-label],[title]') : [];
    for (var i = 0; i < a.length; i++) ['aria-label', 'title'].forEach(function (k) { var v = a[i].getAttribute(k); if (v && /2020\s*[-\u2013]\s*(?:20)?21/.test(v)) a[i].setAttribute(k, v.replace(RE, '2021')); });
  }
  function go() {
    if (!document.body) return false;
    fixNode(document.body);
    var busy = false;
    new MutationObserver(function () { if (busy) return; busy = true; setTimeout(function () { fixNode(document.body); busy = false; }, 30); }).observe(document.body, { childList: true, subtree: true, characterData: true });
    return true;
  }
  (function wait(i) { if (go()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* Program Book links: team pages (next to Schedule / Coaches / Game Sheets) and history season pages.
   Add a season here when its program book is posted on /program-book. */
(function () {
  if (window.__hbhcPB) return; window.__hbhcPB = 1;
  var PB = { '2026-27': 1, '2025-26': 1, '2001-02': 1, '2000-01': 1 };
  function seasonOf(el) {
    var m = ((el && el.textContent) || '').match(/(20\d\d)\s*[-–]\s*(\d\d)/);
    return m ? m[1] + '-' + m[2] : '';
  }
  function link(s) {
    var a = document.createElement('a');
    a.className = 'hb-pb';
    a.href = '/program-book#' + s;
    a.textContent = s.replace('-', '–') + ' Program Book';
    return a;
  }
  function fix() {
    var tops = document.querySelectorAll('.ht-top');
    for (var i = 0; i < tops.length; i++) {
      var top = tops[i];
      if (top.querySelector('.hb-pb')) continue;
      var s = seasonOf(top.querySelector('.ht-kicker'));
      if (!PB[s]) continue;
      var row = top.querySelector('.ht-links');
      if (!row) {
        var co = top.querySelector('.ht-coaches');
        if (!co || !co.parentNode) continue;
        row = document.createElement('div'); row.className = 'ht-links';
        co.parentNode.appendChild(row);
      }
      row.appendChild(link(s));
    }
  }
  function go() {
    if (!document.body) return false;
    fix();
    var busy = false;
    new MutationObserver(function () { if (busy) return; busy = true; setTimeout(function () { fix(); busy = false; }, 60); }).observe(document.body, { childList: true, subtree: true });
    return true;
  }
  (function wait(i) { if (go()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* Game recap posts: score header under the date line and a box score above "Watch the Replay".
   Games come from recaps.csv (post address -> GameSheet game ids), or automatically from the post's
   first line ("December 13, 2026 · ...") plus "JV" or "Varsity" in the title. Data: seasons/*.json, scores.csv. */
(function () {
  if (window.__hbhcRecap) return; window.__hbhcRecap = 1;
  // Never inject into the TeamSnap site editor: its text editor saves whatever is on the page,
  // so an injected score header or box score would become a flattened copy inside the post.
  if (!/(^|\.)highlandbulldogshockeyclub\.com$/i.test(location.hostname)) return;
  var MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  var TN = { varsity: 'Varsity', jv: 'JV' };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function base() {
    var src = (document.querySelector('script[src*="history-tools.js"]') || {}).src || '';
    return src ? src.replace(/history-tools\.js.*$/, '') : 'https://kevinthole-hbhc.github.io/bulldogs-schedule/';
  }
  function txt(u) { return fetch(base() + u, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.text(); }); }
  var SC = {};
  function seasonOf(d) { var y = +d.slice(0, 4), m = +d.slice(5, 7); var a = m >= 8 ? y : y - 1; return a + '-' + String((a + 1) % 100).padStart(2, '0'); }
  function season(k, s) {
    var id = k + '-' + s;
    if (!SC[id]) SC[id] = fetch(base() + 'seasons/' + id + '.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function () { return null; });
    return SC[id];
  }
  function slug() { return decodeURIComponent(location.pathname.replace(/^\/+|\/+$/g, '')).toLowerCase(); }
  function body() {
    var row = document.querySelector('.blog-post-row'); if (!row) return null;
    var best = null, ps = row.querySelectorAll('.dmNewParagraph');
    for (var i = 0; i < ps.length; i++) if (!best || ps[i].children.length > best.children.length) best = ps[i];
    return best && best.children.length > 3 ? best : null;
  }
  function oppName(o) { return String(o || '').replace(/\s+(Varsity|JV)$/i, ''); }
  function rec(J, g) {
    var w = 0, l = 0, t = 0;
    J.games.forEach(function (x) { if (x.d <= g.d && x.r) { if (x.r === 'W') w++; else if (x.r === 'L') l++; else t++; } });
    return w + '-' + l + '-' + t;
  }
  function fmtDate(d) { var x = new Date(d + 'T12:00:00'); return DOW[x.getDay()] + ', ' + MON[x.getMonth()].slice(0, 3) + ' ' + x.getDate(); }
  function cols(g) {
    var per = g.per || [], keep = [];
    per.forEach(function (p, i) {
      if (p === 'F') return;
      if (/^[123]$/.test(p)) { keep.push(i); return; }
      var v = [g.hp, g.op, g.hsh, g.osh].some(function (a) { return a && +a[i] > 0; });
      if (v) keep.push(i);
    });
    return keep;
  }
  function css() {
    if (document.getElementById('hb-recap-css')) return;
    var s = document.createElement('style'); s.id = 'hb-recap-css';
    s.textContent = '.hb-rh{background:#1c1a1a;color:#fff;border-radius:10px;padding:16px 20px 18px;margin:14px 0 18px;font-family:inherit;position:relative;overflow:hidden}.hb-rh:after{content:"";position:absolute;left:0;right:0;bottom:0;height:4px;background:#cc2622}' +
      '.hb-rh+.hb-rh{margin-top:-8px}.hb-rh .r1{display:flex;align-items:center;justify-content:space-between;gap:10px}' +
      '.hb-rh .tm{flex:1;text-align:center;min-width:0}.hb-rh .lg{display:block!important;width:54px!important;height:54px!important;max-width:none!important;aspect-ratio:1/1!important;object-fit:contain!important;border-radius:0!important;background:transparent!important;box-shadow:none!important;margin:0 auto 6px!important;padding:0!important}.hb-rh .tn{font-size:15px;color:#ddd;line-height:1.25}.hb-rh .tr{font-size:12px;color:#888;margin-top:2px}' +
      '.hb-rh .sc{text-align:center;white-space:nowrap}.hb-rh .sn{font-size:40px;font-weight:700;line-height:1.1;letter-spacing:.03em}.hb-rh .sn span{color:#666;margin:0 4px}' +
      '.hb-rh .fl{display:inline-block;font-size:11px;letter-spacing:.08em;padding:2px 9px;border-radius:10px;background:#9b270c;color:#fff;margin-top:2px}.hb-rh .fl.L,.hb-rh .fl.T{background:#444}' +
      '.hb-rh .mt{font-size:13px;color:#999;text-align:center;margin-top:10px}.hb-rh .bt{text-align:center;margin-top:10px}' +
      '.hb-rh .bt a{display:inline-block;font-size:13px;background:#9b270c;color:#fff!important;text-decoration:none!important;padding:6px 14px;border-radius:6px}' +
      '.hb-bx{margin:18px 0 22px;border-top:3px solid #9b270c;padding-top:10px}.hb-bx h4.hb-bh{margin:0 0 8px}.hb-bx .gl{font-size:14px;font-weight:700;margin:12px 0 4px}' +
      '.hb-bx .tw{overflow-x:auto;margin:0 0 12px}.hb-bx table{width:100%;border-collapse:collapse;font-size:14px}' +
      '.hb-bx th,.hb-bx td{padding:5px 8px;text-align:center;border-bottom:1px solid #e3e3e3;white-space:nowrap}.hb-bx th{font-size:12px;color:#777;font-weight:600;background:#f6f6f6}' +
      '.hb-bx td:first-child,.hb-bx th:first-child{text-align:left}.hb-bx tr.hl td{font-weight:700}' +
      '.hb-gv{margin:18px 0 22px;border-top:3px solid #9b270c;padding-top:10px}.hb-gv h4.hb-bh{margin:0 0 10px}.hb-gv .pl{position:relative;width:100%;aspect-ratio:16/9;background:#111 center/cover no-repeat;border-radius:10px;overflow:hidden}' +
      '.hb-gv .pl iframe{position:absolute!important;inset:0;width:100%!important;height:100%!important;border:0;max-width:none!important}.hb-gv button{font-family:inherit!important;letter-spacing:normal!important;text-transform:none!important;box-shadow:none!important;cursor:pointer}' +
      '.hb-gv .st{position:absolute;inset:0;width:100%;height:100%;background:none;border:0;padding:0;margin:0}.hb-gv .st:hover span{background:#cc2622}.hb-gv .st span{position:absolute;left:14px;bottom:16px;width:48px;height:48px;border-radius:50%;background:#9b270c;color:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 3px 14px rgba(0,0,0,.45)}.hb-gv .st svg{width:18px!important;height:18px!important;margin:0 0 0 3px!important}' +
      '.hb-gv .nt{font-size:12px;color:#6b6b6b;margin:6px 0 0}.hb-gv .ls{margin:10px 0 0;border-top:1px solid #e3e3e3}.hb-gv .go{display:flex;align-items:center;gap:12px;width:100%;min-height:48px;background:none;border:0;border-bottom:1px solid #e3e3e3;border-left:3px solid transparent;border-radius:0;padding:8px 6px;margin:0;text-align:left;color:#1c1a1a}' +
      '.hb-gv .go:hover,.hb-gv .go.on{background:#f7efec}.hb-gv .go.on{border-left-color:#9b270c}.hb-gv button:focus-visible{outline:2px solid #9b270c;outline-offset:-2px}.hb-gv .go i{flex:none;width:30px;height:30px;border-radius:50%;background:#9b270c;color:#fff;display:flex;align-items:center;justify-content:center}.hb-gv .go i svg{margin:0 0 0 2px!important}' +
      '.hb-gv .go .nm{flex:1;min-width:0;font-size:15px;line-height:1.3}.hb-gv .go .nm b{display:block;font-weight:700}.hb-gv .go .nm small{display:block;font-size:13px;color:#666}.hb-gv .go .ck{flex:none;font-size:13px;color:#666;text-align:right;white-space:nowrap}' +
      '@media(max-width:600px){.hb-rh .lg{width:40px!important;height:40px!important}.hb-rh{padding:14px 12px}.hb-rh .sn{font-size:32px}.hb-rh .tn{font-size:13px}.hb-bx table{font-size:13px}.hb-bx th,.hb-bx td{padding:4px 5px}}';
    document.head.appendChild(s);
  }
  var LOGOS = null;
  function logo(k, name) {
    if (!LOGOS || !name) return '';
    var n = String(name).toLowerCase().replace(/\s+(varsity|jv)$/, '').replace(/\s+/g, ' ').trim();
    n = (LOGOS.alias || {})[n] || n;
    var p = (LOGOS[k] || {})[n] || (LOGOS.varsity || {})[n] || (LOGOS.jv || {})[n] || '';
    return p ? '<img class="lg" src="' + esc(base() + p) + '" alt="">' : '';
  }
  var PLAY = '<svg viewBox="0 0 10 10" aria-hidden="true" style="width:11px;height:11px;fill:currentColor;vertical-align:-1px;margin-right:6px"><path d="M1 0l9 5-9 5z"/></svg>';
  function header(k, J, g, vid) {
    var me = '<div class="tm">' + logo(k, 'highland') + '<div class="tn">Highland ' + TN[k] + '</div><div class="tr">' + rec(J, g) + '</div></div>';
    var op = '<div class="tm">' + logo(k, g.opp) + '<div class="tn">' + esc(oppName(g.opp)) + '</div></div>';
    var sc = g.home ? [g.os, g.hs] : [g.hs, g.os];
    var ot = (g.per || []).indexOf('SO') >= 0 && g.hp && g.hp[(g.per || []).indexOf('SO')] != null ? '/SO' : cols(g).some(function (i) { return /OT/.test(g.per[i]); }) ? '/OT' : '';
    var mid = '<div class="sc"><div class="sn">' + sc[0] + '<span>–</span>' + sc[1] + '</div><div class="fl ' + g.r + '">FINAL' + ot + ' · ' + g.r + '</div></div>';
    var r1 = g.home ? op + mid + me : me + mid + op;
    var hs = g.hsh && g.hsh.length ? g.hsh[g.hsh.length - 1] : null, os = g.osh && g.osh.length ? g.osh[g.osh.length - 1] : null;
    var meta = [fmtDate(g.d), esc(g.rk || ''), hs != null && os != null ? 'Shots ' + hs + '–' + os : ''].filter(Boolean).join(' · ');
    var bt = vid ? '<div class="bt"><a href="' + esc(vid) + '" target="_blank" rel="noopener">' + PLAY + 'Watch the replay</a></div>' : '';
    var d = document.createElement('div'); d.className = 'hb-rh'; d.setAttribute('contenteditable', 'false');
    d.innerHTML = '<div class="r1">' + r1 + '</div><div class="mt">' + meta + '</div>' + bt;
    return d;
  }
  function box(k, g, multi) {
    var c = cols(g), opp = esc(oppName(g.opp)), me = 'Highland ' + TN[k];
    var lab = function (p) { return /^[123]$/.test(p) ? ['1st', '2nd', '3rd'][p - 1] : p; };
    function line(name, sc, sh, tot, totsh) {
      return '<tr><td>' + name + '</td>' + c.map(function (i) { return '<td>' + (sc && sc[i] != null ? sc[i] : '') + '</td>'; }).join('') + '<td><b>' + tot + '</b></td><td>' + (totsh != null ? totsh : '') + '</td></tr>';
    }
    var last = function (a) { return a && a.length ? a[a.length - 1] : null; };
    var h = (multi ? '<div class="gl">' + fmtDate(g.d) + ' vs ' + opp + '</div>' : '') +
      '<div class="tw"><table><tr><th>Team</th>' + c.map(function (i) { return '<th>' + lab(g.per[i]) + '</th>'; }).join('') + '<th>T</th><th>SOG</th></tr>' +
      line(me, g.hp, g.hsh, g.hs, last(g.hsh)) + line(opp, g.op, g.osh, g.os, last(g.osh)) + '</table></div>';
    var gl = [];
    (g.hg || []).forEach(function (x) { gl.push([x[1] + ' (' + TN[k] + ')', x]); });
    (g.og || []).forEach(function (x) { gl.push([x[1] + ' (' + opp + ')', x]); });
    if (gl.length) {
      h += '<div class="tw"><table><tr><th>Goalie</th><th>MIN</th><th>SA</th><th>SV</th><th>GA</th><th>SV%</th><th>DEC</th></tr>' + gl.map(function (r) {
        var x = r[1], sa = +x[4] || 0, sv = +x[6] || 0;
        return '<tr><td>' + esc(r[0]) + '</td><td>' + (x[2] != null ? x[2] : '') + '</td><td>' + sa + '</td><td>' + sv + '</td><td>' + (x[5] != null ? x[5] : '') + '</td><td>' + (sa ? (sv / sa).toFixed(3).replace(/^0/, '') : '–') + '</td><td>' + esc(x[3] || '') + '</td></tr>';
      }).join('') + '</table></div>';
    }
    if (g.hsk && g.hsk.length) {
      var sk = g.hsk.slice().sort(function (a, b) { return (b[4] - a[4]) || (b[2] - a[2]) || (+a[0] - +b[0]); });
      h += '<div class="tw"><table><tr><th>' + esc(me) + '</th><th>G</th><th>A</th><th>P</th><th>PIM</th></tr>' + sk.map(function (x) {
        return '<tr' + (x[4] > 0 ? ' class="hl"' : '') + '><td>#' + esc(x[0]) + ' ' + esc(x[1]) + '</td><td>' + x[2] + '</td><td>' + x[3] + '</td><td>' + x[4] + '</td><td>' + (x[5] || 0) + '</td></tr>';
      }).join('') + '</table></div>';
    }
    return h;
  }
  /* Goals section: goals.csv has one line per game (game id, YouTube link, start time of each HBHC goal).
     The scorer list comes from the season file; each row plays the video from that goal. */
  function goalCsv(t) {
    var m = {};
    t.split(/\r?\n/).forEach(function (l) {
      if (!l.trim() || l.charAt(0) === '#') return;
      var p = l.split(','), y = (p[1] || '').match(/(?:youtu\.be\/|v=|embed\/|shorts\/)([\w-]{11})/); if (!y) return;
      var fix = {}; (p[3] || '').trim().split(/\s+/).forEach(function (x) { var q = x.split('='); if (q.length === 2) fix[+q[0]] = q[1]; });
      m[p[0].trim()] = { v: y[1], at: (p[2] || '').trim().split(/\s+/).filter(Boolean).map(function (x) { return x.split(':').reduce(function (a, b) { return a * 60 + (+b || 0); }, 0); }), fix: fix, note: p.slice(4).join(',').trim() };
    });
    return m;
  }
  function goalList(g, V) {
    var gs = (g.goals || []).filter(function (x) { return x.team === 'H'; });
    if (!gs.length || gs.length !== V.at.length) return '';
    var P = { 1: '1st', 2: '2nd', 3: '3rd' };
    return '<div class="ls">' + gs.map(function (x, i) {
      var d = String(x.desc || ''), k = d.indexOf(' ('), who = k < 0 ? d : d.slice(0, k), as = k < 0 ? '' : d.slice(k + 2).replace(/\)\s*$/, '');
      who = who.replace(/^#?(\d+)\s+/, '#$1 '); as = as.split(/,\s*/).map(function (a) { return a.replace(/^#?\d+\s+/, ''); }).filter(Boolean).join(', ');
      if (/^unassisted$/i.test(as)) as = '';
      var tm = V.fix[i + 1] || x.time || '', st = String(x.str || '').split(/\s+/).filter(function (q) { return /^(PP|SH|EN)$/.test(q); }).map(function (q) { return ' · ' + q; }).join('');
      return '<button type="button" class="go" data-t="' + V.at[i] + '" aria-label="Play goal ' + (i + 1) + ', ' + esc(who) + '"><i>' + PLAY + '</i><span class="nm"><b>' + esc(who) + '</b><small>' + (as ? 'Assist' + (as.indexOf(',') > 0 ? 's' : '') + ': ' + esc(as) : 'Unassisted') + '</small></span><span class="ck">' + esc((P[x.per] || x.per || '') + (tm ? ' · ' + tm : '') + st) + '</span></button>';
    }).join('') + '</div>';
  }
  function goalVideo(g, V, multi) {
    var d = document.createElement('div'); d.className = 'hb-gv'; d.setAttribute('contenteditable', 'false');
    d.innerHTML = '<h4 class="hb-bh">Goals' + (multi ? ' vs ' + esc(oppName(g.opp)) : '') + '</h4><div class="pl" style="background-image:url(https://i.ytimg.com/vi/' + V.v + '/hqdefault.jpg)"><button type="button" class="st" aria-label="Play the goals video"><span>' + PLAY + '</span></button></div>' +
      (V.note ? '<div class="nt">' + esc(V.note) + '</div>' : '') + goalList(g, V);
    var pl = d.querySelector('.pl'), rows = d.querySelectorAll('.go');
    function play(t, row) {
      pl.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + V.v + '?autoplay=1&playsinline=1&rel=0' + (t ? '&start=' + t : '') + '" title="HBHC goals video" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>';
      for (var i = 0; i < rows.length; i++) rows[i].classList.toggle('on', rows[i] === row);
      if (row) { var r = pl.getBoundingClientRect(); if (r.top < 0 || r.bottom > innerHeight) pl.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
    }
    pl.querySelector('.st').addEventListener('click', function () { play(0, null); });
    for (var i = 0; i < rows.length; i++) rows[i].addEventListener('click', function () { play(+this.getAttribute('data-t'), this); });
    return d;
  }
  function parseCsv(t) {
    var m = {};
    t.split(/\r?\n/).forEach(function (l) { if (!l.trim() || l.charAt(0) === '#') return; var p = l.split(','); if (p.length >= 3) m[p[0].trim().toLowerCase()] = { k: p[1].trim().toLowerCase(), ids: p[2].trim().split(/\s+/) }; });
    return m;
  }
  function videos(t) {
    var v = {};
    t.split(/\r?\n/).forEach(function (l) { if (!l.trim() || l.charAt(0) === '#') return; var p = l.split(','), u = ''; p.forEach(function (x) { if (/^https?:\/\/(www\.|m\.)?(youtu\.be|youtube\.com)\//i.test(x.trim())) u = x.trim(); }); if (u && p[1]) v[p[0].trim() + '|' + p[1].trim().toLowerCase()] = u; });
    return v;
  }
  function auto(B) {
    var first = B.children[0], m = first && first.textContent.match(/(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(20\d\d)/);
    if (!m) return null;
    var d = m[3] + '-' + String(MON.indexOf(m[1]) + 1).padStart(2, '0') + '-' + String(m[2]).padStart(2, '0');
    var t = (document.title || '') + ' ' + ((document.querySelector('h1') || {}).textContent || '');
    var ks = /\bJV\b/.test(t) ? ['jv'] : /Varsity/i.test(t) ? ['varsity'] : ['varsity', 'jv'];
    return { d: d, ks: ks };
  }
  function run() {
    var B = body(); if (!B || B.querySelector('.hb-rh') || B.__hbRecap) return !!B;
    B.__hbRecap = 1;
    Promise.all([txt('recaps.csv').then(parseCsv).catch(function () { return {}; }), txt('scores.csv').then(videos).catch(function () { return {}; }),
      txt('logos.json').then(JSON.parse).catch(function () { return null; }), txt('goals.csv').then(goalCsv).catch(function () { return {}; })]).then(function (r) {
      LOGOS = r[2];
      var GV = r[3], map = r[0], vid = r[1], e = map[slug()], jobs;
      if (e) {
        var y = new Date().getFullYear(), ss = [];
        for (var a = y - 1; a >= 2015; a--) ss.push(a + '-' + String((a + 1) % 100).padStart(2, '0'));
        ss.unshift(y + '-' + String((y + 1) % 100).padStart(2, '0'));
        jobs = (function find(i) {
          if (i >= ss.length) return Promise.resolve([]);
          return season(e.k, ss[i]).then(function (J) {
            var gs = J ? e.ids.map(function (id) { return J.games.filter(function (g) { return String(g.id) === id; })[0]; }).filter(Boolean) : [];
            return gs.length ? gs.map(function (g) { return [e.k, J, g]; }) : find(i + 1);
          });
        })(0);
      } else {
        var a = auto(B); if (!a) return;
        jobs = Promise.all(a.ks.map(function (k) { return season(k, seasonOf(a.d)).then(function (J) { return J ? J.games.filter(function (g) { return g.d === a.d; }).map(function (g) { return [k, J, g]; }) : []; }); }))
          .then(function (l) { var f = [].concat.apply([], l); return f.length === 1 ? f : []; });
      }
      return jobs.then(function (G) {
        if (!G.length || B.querySelector('.hb-rh')) return;
        css();
        var first = B.children[0], anchor = first && /\b20\d\d\b/.test(first.textContent) && first.textContent.length < 120 ? first : null;
        var ref = anchor ? anchor.nextSibling : B.firstChild;
        G.forEach(function (x) { B.insertBefore(header(x[0], x[1], x[2], vid[x[2].d + '|' + TN[x[0]].toLowerCase()]), ref); });
        var bx = document.createElement('div'); bx.className = 'hb-bx'; bx.setAttribute('contenteditable', 'false');
        bx.innerHTML = '<h4 class="hb-bh">Box Score</h4>' + G.map(function (x) { return box(x[0], x[2], G.length > 1); }).join('');
        var hs = B.querySelectorAll('h1,h2,h3,h4,h5'), at = null;
        for (var i = 0; i < hs.length && !at; i++) if (/^watch the replay/i.test(hs[i].textContent.trim())) at = hs[i];
        for (i = 0; i < hs.length && !at; i++) if (/^up next/i.test(hs[i].textContent.trim())) at = hs[i];
        var h4 = B.querySelector('h4'); if (h4) bx.querySelector('h4').className = 'hb-bh ' + h4.className;
        if (at) B.insertBefore(bx, at); else B.appendChild(bx);
        G.forEach(function (x) {
          var V = GV[String(x[2].id)]; if (!V) return;
          var gv = goalVideo(x[2], V, G.length > 1); if (h4) gv.querySelector('h4').className = 'hb-bh ' + h4.className;
          B.insertBefore(gv, bx);
        });
      });
    }).catch(function () {});
    return true;
  }
  (function wait(i) { if (run()) return; if (i < 60) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* Home page Game Recaps row: each card's picture becomes a score card (GAME RECAP, both logos, score, result),
   built from recaps.csv / seasons/*.json / logos.json. Adds "All game recaps" (opens /news with the Game Recaps
   filter on). On /news, #game-recaps turns that filter on. */
(function () {
  if (window.__hbhcHomeRecaps) return; window.__hbhcHomeRecaps = 1;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function base() {
    var src = (document.querySelector('script[src*="history-tools.js"]') || {}).src || '';
    return src ? src.replace(/history-tools\.js.*$/, '') : 'https://kevinthole-hbhc.github.io/bulldogs-schedule/';
  }
  function get(u, json) { return fetch(base() + u, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return json ? r.json() : r.text(); }); }
  function seasonNow() { var d = new Date(), a = d.getMonth() >= 7 ? d.getFullYear() : d.getFullYear() - 1; return a + '-' + String((a + 1) % 100).padStart(2, '0'); }
  var TN = { varsity: 'Varsity', jv: 'JV' };
  function oppName(o) { return String(o || '').replace(/\s+(Varsity|JV)$/i, ''); }

  /* /news#game-recaps: switch the page's filter to Game Recaps */
  if (/^\/news\/?$/.test(location.pathname) && /^#game-recaps$/i.test(location.hash)) {
    (function wait(i) {
      var b = [].slice.call(document.querySelectorAll('button')).filter(function (x) { return /^\s*game recaps\s*$/i.test(x.textContent); })[0];
      if (b) { b.click(); return; }
      if (i < 80) setTimeout(function () { wait(i + 1); }, 150);
    })(0);
  }

  var DATA = null;
  function data() {
    if (!DATA) DATA = Promise.all([
      get('recaps.csv').catch(function () { return ''; }),
      get('logos.json', true).catch(function () { return null; }),
      get('seasons/varsity-' + seasonNow() + '.json', true).catch(function () { return null; }),
      get('seasons/jv-' + seasonNow() + '.json', true).catch(function () { return null; })
    ]).then(function (r) {
      var map = {};
      r[0].split(/\r?\n/).forEach(function (l) { if (!l.trim() || l.charAt(0) === '#') return; var p = l.split(','); if (p.length >= 3) map[p[0].trim().toLowerCase()] = { k: p[1].trim().toLowerCase(), ids: p[2].trim().split(/\s+/) }; });
      return { map: map, logos: r[1], J: { varsity: r[2], jv: r[3] } };
    });
    return DATA;
  }
  function logo(D, k, name) {
    var L = D.logos; if (!L || !name) return '';
    var n = String(name).toLowerCase().replace(/\s+(varsity|jv)$/, '').replace(/\s+/g, ' ').trim();
    n = (L.alias || {})[n] || n;
    var p = (L[k] || {})[n] || (L.varsity || {})[n] || (L.jv || {})[n] || '';
    return p ? base() + p : '';
  }
  function findGame(D, a) {
    var slug = decodeURIComponent((a.pathname || '').replace(/^\/+|\/+$/g, '')).toLowerCase();
    var e = D.map[slug];
    if (e) { var J = D.J[e.k]; var g = J && J.games.filter(function (x) { return String(x.id) === e.ids[0]; })[0]; if (g) return [e.k, g]; }
    // not listed: match by team (card label), score and opponent in the title
    var cat = ((a.querySelector('.hh-cat') || {}).textContent || '').toUpperCase();
    var title = ((a.querySelector('.hh-rtitle') || {}).textContent || '').toLowerCase();
    if (!/RECAP/.test(cat)) return null;
    var ks = /\bJV\b/.test(cat) ? ['jv'] : /VARSITY/.test(cat) ? ['varsity'] : ['varsity', 'jv'];
    var best = null;
    ks.forEach(function (k) {
      var J = D.J[k]; if (!J) return;
      J.games.forEach(function (g) {
        var sc = new RegExp('(^|\\D)(' + g.hs + '\\s*[\u2013-]\\s*' + g.os + '|' + g.os + '\\s*[\u2013-]\\s*' + g.hs + ')(\\D|$)');
        var o = oppName(g.opp).toLowerCase().split(/[\s/&-]+/)[0];
        if (sc.test(title) && o && title.indexOf(o) >= 0 && (!best || g.d > best[1].d)) best = [k, g];
      });
    });
    return best;
  }
  function tile(D, k, g) {
    var me = { n: 'Highland', l: logo(D, k, 'highland'), s: g.hs }, op = { n: oppName(g.opp), l: logo(D, k, g.opp), s: g.os };
    var L = g.home ? op : me, R = g.home ? me : op;
    function side(t) { return '<div class="s">' + (t.l ? '<img src="' + esc(t.l) + '" alt="">' : '<span class="ph">' + esc(t.n.charAt(0)) + '</span>') + '<span class="n">' + esc(t.n) + '</span></div>'; }
    return '<div class="hb-rt"><div class="k">GAME RECAP \u00b7 ' + TN[k].toUpperCase() + '</div><div class="row">' + side(L)
      + '<div class="sc">' + L.s + '<i>\u2013</i>' + R.s + '</div>' + side(R) + '</div><div class="f ' + g.r + '">FINAL \u00b7 ' + g.r + '</div></div>';
  }
  function css() {
    if (document.getElementById('hb-rt-css')) return;
    var s = document.createElement('style'); s.id = 'hb-rt-css';
    s.textContent = '.hb-rt{position:relative;width:100%;aspect-ratio:16/9;background:#1c1a1a;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6%;box-sizing:border-box;padding:5% 4%;overflow:hidden;font-family:inherit}'
      + '.hb-rt:after{content:"";position:absolute;left:0;right:0;bottom:0;height:2%;min-height:3px;background:#cc2622}'
      + '.hb-rt .k{font-size:11px;letter-spacing:.14em;font-weight:700;color:#e0533c}'
      + '.hb-rt .row{display:flex;align-items:center;justify-content:center;width:100%;gap:4%}'
      + '.hb-rt .s{flex:1;display:flex;flex-direction:column;align-items:center;min-width:0}'
      + '#hbhc-home .hb-rt .s img,.hb-rt .s img,.hb-rt .s .ph{width:46px!important;height:46px!important;max-width:none!important;aspect-ratio:1/1!important;object-fit:contain!important;border-radius:0!important;background:transparent!important;box-shadow:none!important;margin:0!important;padding:0!important;display:block!important}'
      + '.hb-rt .s .ph{border-radius:50%;background:#3a3f46;display:flex;align-items:center;justify-content:center;font-weight:700}'
      + '.hb-rt .n{margin-top:4px;font-size:11px;color:#bbb;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}'
      + '.hb-rt .sc{font-size:30px;font-weight:800;letter-spacing:.02em;white-space:nowrap;line-height:1}.hb-rt .sc i{font-style:normal;color:#666;margin:0 6px}'
      + '.hb-rt .f{font-size:10px;letter-spacing:.1em;font-weight:700;background:#9b270c;border-radius:10px;padding:2px 9px}.hb-rt .f.L,.hb-rt .f.T{background:#444}';
    document.head.appendChild(s);
  }
  function addLink() {
    var h = [].slice.call(document.querySelectorAll('#hbhc-home .hh-head h2')).filter(function (x) { return /^\s*game recaps\s*$/i.test(x.textContent); })[0];
    if (!h || h.parentNode.querySelector('.hb-allrecaps')) return;
    var arrows = h.parentNode.querySelector('.hh-arrows');
    var wrap = document.createElement('div'); wrap.className = 'hh-tvhead';
    var a = document.createElement('a'); a.className = 'hh-more hb-allrecaps'; a.style.margin = '0'; a.href = '/news#game-recaps'; a.textContent = 'All game recaps \u203a';
    wrap.appendChild(a);
    if (arrows) { arrows.parentNode.insertBefore(wrap, arrows); wrap.appendChild(arrows); } else h.parentNode.appendChild(wrap);
  }
  function process(box, D) {
    [].slice.call(box.querySelectorAll('a')).forEach(function (a) {
      if (a.__hbrt) return; a.__hbrt = 1;
      var img = a.querySelector('img'); if (!img) return;
      var m = findGame(D, a); if (!m) return;
      var w = document.createElement('div'); w.innerHTML = tile(D, m[0], m[1]);
      var t = w.firstChild, cs = getComputedStyle(img);
      t.style.borderRadius = cs.borderRadius; t.style.marginBottom = cs.marginBottom;
      img.parentNode.replaceChild(t, img);
    });
  }
  function start() {
    var box = document.querySelector('#hbhc-home .hh-recaps');
    if (!box) return false;
    addLink();
    if (!box.querySelector('a')) return false;
    css();
    data().then(function (D) {
      process(box, D);
      new MutationObserver(function () { process(box, D); }).observe(box, { childList: true, subtree: true });
    }).catch(function () {});
    return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* ---- Game-day "Watch Live" button in the header ----
   Shows on the day of any HBHC game (from games.ics), until the final score is added to scores.csv
   (or 2 hours after the start if no score is added). Games marked canceled/postponed in scores.csv
   are skipped. Test with ?hbtestlive=1 */
(function () {
  if (window.__hbhcLive) return; window.__hbhcLive = 1;
  var FB = 'https://www.facebook.com/HighlandBulldogsHockey/';
  function base() {
    var s = document.querySelector('script[src*="history-tools.js"]'), src = s && s.src;
    return src ? src.replace(/history-tools\.js.*$/, '') : 'https://kevinthole-hbhc.github.io/bulldogs-schedule/';
  }
  function get(u) { return fetch(base() + u, { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.text(); }); }
  function ymd(d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  function teamOf(s) { return /\bJV\b/i.test(s) ? 'jv' : /varsity/i.test(s) ? 'varsity' : 'other'; }
  function games(ics, csv) {
    var off = {};
    csv.split(/\r?\n/).forEach(function (l) {
      var c = l.split(','); if (c.length > 2 && (/^(canceled|cancelled|postponed|ppd)$/i.test((c[2] || '').trim()) || (/^\d+$/.test((c[2] || '').trim()) && /^\d+$/.test((c[3] || '').trim())))) off[c[0].trim() + '|' + c[1].trim().toLowerCase()] = 1;
    });
    var out = [];
    ics.replace(/\r\n[ \t]/g, '').split('BEGIN:VEVENT').slice(1).forEach(function (ev) {
      var m = ev.match(/DTSTART[^:\n]*:(\d{8}T\d{6}Z?)/), sm = ev.match(/SUMMARY:(.*)/); if (!m) return;
      var t = m[1], d = new Date(Date.UTC(+t.slice(0, 4), +t.slice(4, 6) - 1, +t.slice(6, 8), +t.slice(9, 11), +t.slice(11, 13)));
      if (!/Z$/.test(t)) d = new Date(+t.slice(0, 4), +t.slice(4, 6) - 1, +t.slice(6, 8), +t.slice(9, 11), +t.slice(11, 13));
      var s = sm ? sm[1] : '';
      if (off[ymd(d) + '|' + teamOf(s)]) return;
      out.push({ d: d, s: s });
    });
    return out;
  }
  function css() {
    if (document.getElementById('hb-live-css')) return;
    var st = document.createElement('style'); st.id = 'hb-live-css';
    st.textContent = '#hbhc-brand .hb-social a.hb-live,a.hb-live{display:inline-flex!important;align-items:center!important;justify-content:center!important;gap:9px!important;width:auto!important;min-width:0!important;height:44px!important;padding:0 20px!important;border-radius:999px!important;background:#fff!important;color:#9b270c!important;font:700 14px Poppins,sans-serif!important;letter-spacing:.05em!important;text-transform:uppercase!important;text-decoration:none!important;white-space:nowrap!important;box-shadow:0 2px 8px rgba(0,0,0,.25)!important;line-height:1!important}' +
      '#hbhc-brand .hb-social a.hb-live:hover{background:#111!important;color:#fff!important}a.hb-live i{display:block;width:10px;height:10px;border-radius:50%;background:#cc2622;flex:none}a.hb-live.on i{animation:hbpulse 1.2s infinite}' +
      '@keyframes hbpulse{0%{box-shadow:0 0 0 0 rgba(204,38,34,.7)}100%{box-shadow:0 0 0 9px rgba(204,38,34,0)}}' +
      'a.hb-live small{font:500 12px Poppins,sans-serif!important;opacity:.85;text-transform:none;letter-spacing:0}' +
      '@media(max-width:767px){#hbhc-brand .hb-social a.hb-live,a.hb-live{height:34px!important;padding:0 13px!important;font-size:12px!important;gap:6px!important}a.hb-live small{display:none}}';
    document.head.appendChild(st);
  }
  function place(g) {
    var now = new Date(), on = now >= new Date(g.d - 15 * 60000);
    var time = g.d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
    var html = '<i></i>' + (on ? 'Live now' : 'Watch live <small>' + time + '</small>');
    var spots = document.querySelectorAll('#hbhc-brand .hb-social, .hb-live-spot');
    Array.prototype.forEach.call(spots, function (sp) {
      var a = sp.querySelector('.hb-live');
      if (!a) { a = document.createElement('a'); a.className = 'hb-live'; a.href = FB; a.target = '_blank'; a.rel = 'noopener'; sp.insertBefore(a, sp.firstChild); }
      a.classList.toggle('on', on); a.innerHTML = html;
      a.title = 'Watch ' + g.s.replace(/^Game:\s*/, '').replace(/\s*\(.*$/, '').replace(/ 26-27/, '') + ' live on Facebook';
    });
    return spots.length;
  }
  function start() {
    if (!document.querySelector('#hbhc-brand .hb-social')) return false;
    Promise.all([get('games.ics'), get('scores.csv').catch(function () { return ''; })]).then(function (r) {
      var list = games(r[0], r[1]), test = /[?&]hbtestlive=1/.test(location.search);
      function tick() {
        var now = new Date(), today = ymd(now), g = null;
        list.forEach(function (x) { if (!g && ymd(x.d) === today && now < new Date(+x.d + 2 * 3600000)) g = x; });
        if (!g && test) g = { d: new Date(+now + 2 * 3600000), s: 'Varsity vs Test' };
        if (g) { css(); place(g); }
        else Array.prototype.forEach.call(document.querySelectorAll('.hb-live'), function (a) { a.remove(); });
      }
      tick(); setInterval(tick, 60000);
    }).catch(function () {});
    return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();

/* ---- Team page tabs from the address: /varsity#stats, /jv#standings, etc. ---- */
(function () {
  if (window.__hbhcTabHash) return; window.__hbhcTabHash = 1;
  function tabs() { return document.querySelectorAll('#hbhc-team .ht-tabs button[data-t]'); }
  function open(scroll) {
    var h = (location.hash || '').slice(1).toLowerCase(); if (!h) return false;
    var b = Array.prototype.filter.call(tabs(), function (x) { return x.getAttribute('data-t') === h; })[0];
    if (!b) return false;
    b.click();
    if (scroll) { var t = b.parentNode, y = t.getBoundingClientRect().top + window.pageYOffset - 110; window.scrollTo({ top: y, behavior: 'smooth' }); }
    return true;
  }
  function start() {
    if (!tabs().length) return false;
    Array.prototype.forEach.call(tabs(), function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-t'); if (history.replaceState && location.hash.slice(1) !== k) history.replaceState(null, '', '#' + k);
      });
    });
    if (location.hash) setTimeout(function () { open(true); }, 300);
    window.addEventListener('hashchange', function () { open(true); });
    return true;
  }
  (function wait(i) { if (start()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();


/* ---- Instagram icon in the header and footer, between Facebook and YouTube ----
   Change IG here if the club's Instagram account ever changes. */
(function () {
  if (window.__hbhcInsta) return; window.__hbhcInsta = 1;
  var IG = 'https://www.instagram.com/dawgs_hockey_/';
  var SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"></rect><circle cx="12" cy="12" r="4"></circle><path d="M17.2 6.8h.01"></path></svg>';
  function add() {
    var n = 0;
    Array.prototype.forEach.call(document.querySelectorAll('#hbhc-brand .hb-social, #hbhc-foot .hf-social'), function (box) {
      n++;
      if (box.querySelector('a[href*="instagram.com"]')) return;
      var a = document.createElement('a');
      a.href = IG; a.target = '_blank'; a.rel = 'noopener'; a.setAttribute('aria-label', 'Instagram'); a.innerHTML = SVG;
      box.insertBefore(a, box.querySelector('a[aria-label="YouTube"]'));
    });
    return n > 1;
  }
  (function wait(i) { if (add()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();


/* ---- HBHC TV captions on the home page ----
   Replay Maker videos are titled "HBHC Varsity at Edwardsville | Full Game | December 22, 2026".
   Shows just the matchup, with the game's date underneath, and keeps the newest game first. */
(function () {
  if (window.__hbhcTvCaptions) return; window.__hbhcTvCaptions = 1;
  var RE = /^(.+?)\s*\|\s*Full Game\s*\|\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s*$/;
  function fix(tv) {
    var hit = false;
    Array.prototype.forEach.call(tv.querySelectorAll('a'), function (a) {
      var t = a.querySelector('.hh-vtitle'), s = a.querySelector('.hh-vsub'), m = t && s && t.textContent.trim().match(RE);
      if (!m) return;
      var day = new Date(m[2]); if (isNaN(day)) return;
      hit = true; a._d = day; t.textContent = m[1];
      s.textContent = 'Full game replay \u00b7 ' + MON[day.getMonth()] + ' ' + day.getDate() + ', ' + day.getFullYear();
    });
    if (!hit) return;
    var list = Array.prototype.slice.call(tv.querySelectorAll('a'));
    if (list.every(function (a) { return a._d; })) list.sort(function (x, y) { return y._d - x._d; }).forEach(function (a) { tv.appendChild(a); });
  }
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  (function wait(i) {
    var tv = document.querySelector('.hh-tv');
    if (tv) { fix(tv); new MutationObserver(function () { fix(tv); }).observe(tv, { childList: true, subtree: true, characterData: true }); return; }
    if (i < 120) setTimeout(function () { wait(i + 1); }, 250);
  })(0);
})();


/* ---- Phones: Watch Live and social icons in the black menu bar, beside the menu button ----
   The site hides the header's icon row on phones, so this shows a copy of it there.
   Keep this last: it copies the icons above, and the Watch Live code fills any ".hb-live-spot". */
(function () {
  if (window.__hbhcPhoneRow) return; window.__hbhcPhoneRow = 1;
  function add() {
    var src = document.querySelector('#hbhc-brand .hb-social');
    var btn = document.querySelector('#flex-header button.hamburgerButton');
    if (!src || !btn || !src.querySelector('a[href*="instagram.com"]')) return false;
    if (document.querySelector('.hb-phonerow')) return true;
    var bar = btn.closest('section') || btn.parentNode;
    var st = document.createElement('style');
    st.textContent = '.hb-phonerow{display:none}' +
      '@media(max-width:767px){.hb-phonerow{display:flex;align-items:center;gap:7px;position:absolute;left:14px;top:50%;transform:translateY(-50%);z-index:3}' +
      '.hb-phonerow a:not(.hb-live){display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;background:#9b270c}' +
      '.hb-phonerow a:not(.hb-live) svg{width:18px;height:18px}}';
    document.head.appendChild(st);
    var row = document.createElement('div'); row.className = 'hb-phonerow hb-live-spot';
    Array.prototype.forEach.call(src.querySelectorAll('a'), function (a) { row.appendChild(a.cloneNode(true)); });
    if (getComputedStyle(bar).position === 'static') bar.style.position = 'relative';
    bar.appendChild(row);
    return true;
  }
  (function wait(i) { if (add()) return; if (i < 120) setTimeout(function () { wait(i + 1); }, 250); })(0);
})();
