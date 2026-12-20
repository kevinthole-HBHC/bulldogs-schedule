#!/usr/bin/env python3
"""Post-import audit of the HBHC historical database.

Checks every season file, the History index, the player registry, careers and
leaderboards, titles and photos. Writes history/audit/post_import_audit.csv
(one row per finding) and prints a summary. Rerun after any change:

    python3 scripts/audit_history.py [old_site_export_dir]

old_site_export_dir (optional) holds HIST.json and ADJ.json exported from the
site's old inline script; with it, every player's old career is checked
against the new one so no existing statistic is lost.
"""
import csv, glob, json, os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OLD = sys.argv[1] if len(sys.argv) > 1 else None
F = []  # findings: [severity, area, team, season, item, detail]


def add(sev, area, team, season, item, detail):
    F.append([sev, area, team, season, item, detail])


IX = json.load(open('history/index.json'))
PL = json.load(open('history/players.json'))
DEC = json.load(open('history/decisions.json'))
ALT = {}
for p in PL:
    for a in p.get('alternates', []):
        if a != p['name']:
            ALT[a.lower()] = p['name']
NAMES = {p['name'] for p in PL}

# ---------- seasons ----------
SE = {}
for f in sorted(glob.glob('seasons/*.json')):
    m = re.match(r'seasons/(varsity|jv)-(\d{4}-\d\d)\.json$', f)
    if not m:
        continue
    t, s = m.groups()
    try:
        J = json.load(open(f, encoding='utf-8'))
    except Exception as e:
        add('error', 'season file', t, s, f, 'does not parse: %s' % e)
        continue
    SE[(t, s)] = J
    hist = s <= '2014-15'
    R = J.get('roster') or []
    seen = {}
    for r in R:
        nm = r[1]
        k = nm.lower()
        if k in seen:
            add('error', 'roster', t, s, nm, 'listed twice on the roster')
        seen[k] = 1
        if k in ALT:
            add('error' if hist else 'review', 'identity', t, s, nm, 'alternate spelling of %s used on the roster' % ALT[k])
        if hist and nm not in NAMES:
            add('error', 'identity', t, s, nm, 'roster name has no player identity in players.json')
    rn = {r[1] for r in R}
    for g in J.get('games', []):
        tag = '%s %s' % (g.get('d'), g.get('opp'))
        hs, os_, res = g.get('hs'), g.get('os'), g.get('r')
        if hs is not None and os_ is not None and res in ('W', 'L', 'T'):
            exp = 'W' if hs > os_ else 'L' if hs < os_ else 'T'
            if exp != res and not g.get('so') and 'SO' not in (g.get('per') or []):
                add('review', 'game result', t, s, tag, 'result %s but score %s-%s' % (res, hs, os_))
        if hs is not None and g.get('hsk'):
            gs = sum((x[2] or 0) for x in g['hsk'])
            if gs > hs:
                noted = any('MVCHA' in x for x in (g.get('notes') or []))
                add('error' if hist else 'info' if noted else 'pre-existing', 'box score', t, s, tag, 'player goals %d exceed team score %d%s' % (gs, hs, ' (as MVCHA recorded it; explained in the game note)' if noted else ''))
        for x in (g.get('hsk') or []) + (g.get('hg') or []):
            if hist and x[1] not in rn:
                add('review', 'box score', t, s, tag, '%s appears in a box score but not on the roster' % x[1])
    keys = [(g.get('d'), (g.get('opp') or '').lower(), g.get('tm')) for g in J.get('games', [])]
    for k in set(keys):
        if keys.count(k) > 1:
            add('error', 'games', t, s, '%s %s' % k[:2], 'same game listed %d times' % keys.count(k))
    if hist:
        H = IX['hist'][t].get(s)
        if not H:
            add('error', 'history index', t, s, '', 'season file has no History index row (not displayed in season table)')
            continue
        if J.get('sum') and J['sum'].get('team') != H.get('team'):
            add('error', 'history index', t, s, 'record', 'season file and index disagree: %s vs %s' % (J['sum'].get('team'), H.get('team')))
        if not R and not H.get('nostats'):
            add('review', 'roster', t, s, '', 'no roster on file')
        if H.get('partial'):
            add('info', 'record', t, s, '', H.get('recnote', '')[:160])
        for row in H['sk']:
            if row[0] not in rn:
                add('review', 'season stats', t, s, row[0], 'stat row for a player not on the roster')
            if row[3] is None and row[4] is not None:
                pass  # GP unknown is expected when box scores are incomplete
            if row[6] is not None and row[4] is not None and row[5] is not None and row[6] != row[4] + row[5]:
                add('error', 'season stats', t, s, row[0], 'PTS %s != G+A %s' % (row[6], row[4] + row[5]))
        for row in H['gl']:
            sa, ga, sv = row[8], row[9], row[10]
            if None not in (sa, ga, sv) and sa != ga + sv:
                add('review', 'goalie stats', t, s, row[0], 'SA %s != GA %s + SV %s (published scope kept)' % (sa, ga, sv))
for t in ('varsity', 'jv'):
    for s in IX['hist'][t]:
        if (t, s) not in SE:
            add('error', 'season file', t, s, '', 'History index row but no season file (season page will not open)')

# ---------- player registry ----------
used = defaultdict(set)
for (t, s), J in SE.items():
    if s <= '2014-15':
        for r in J.get('roster') or []:
            used[r[1]].add(t)
for p in PL:
    if p['name'] not in used and not p.get('seasons'):
        add('review', 'identity', '', '', p['name'], 'identity with no seasons')
    st = p.get('identity_status', '')
    if 'provisional' in st or 'unconfirmed' in json.dumps(p).lower():
        add('info', 'identity', '', '', p['name'], 'flagged for review: %s %s' % (st, ','.join(p.get('alternates', []))))
both = sorted(n for n, ts in used.items() if len(ts) == 2)
add('info', 'identity', '', '', '%d players' % len(both), 'appear on both varsity and JV rosters under one identity')

# ---------- careers / leaderboards (mirrors team-pages.js) ----------
def careers(HIST, ADJ, team):
    C = defaultdict(lambda: [0, 0]); G = defaultdict(lambda: [0, 0, 0])
    for s, S in HIST[team].items():
        if S.get('cur'):
            continue
        for r in S.get('sk', []):
            C[r[0]][0] += r[4] or 0; C[r[0]][1] += r[5] or 0
        for r in S.get('gl', []):
            G[r[0]][0] += r[4] or 0; G[r[0]][1] += r[5] or 0; G[r[0]][2] += r[6] or 0
    if team == 'varsity':
        for nm, v in ADJ['sk'].items():
            C[nm][0] += v[0]; C[nm][1] += v[1]
        for nm, v in ADJ['gl'].items():
            G[nm][0] += v[0]; G[nm][1] += v[1]; G[nm][2] += v[2]
    return C, G

if OLD:
    OH = json.load(open(os.path.join(OLD, 'HIST.json'))); OA = json.load(open(os.path.join(OLD, 'ADJ.json')))
    NH = {t: dict(OH[t]) for t in OH}
    for t in ('varsity', 'jv'):
        NH[t].update(IX['hist'][t])
    approved = set(DEC.get('career_corrections', {}).get('approved_from_season_lines', []))
    over = set(DEC.get('career_corrections', {}).get('workbook_overridden', {}) or {})
    for t in ('varsity', 'jv'):
        oc, og = careers(OH, OA, t); nc, ng = careers(NH, IX['adj'], t)
        def canon(n):
            return ALT.get(n.lower(), n)
        for nm, v in oc.items():
            n2 = canon(nm); w = nc.get(n2)
            if w is None:
                add('error', 'career', t, '', nm, 'player missing from new careers (old %s-%s)' % tuple(v)); continue
            if (w[0] < v[0] or w[1] < v[1]):
                sev = 'info' if (nm in approved or n2 in approved or nm in over or n2 in over) else 'error'
                add(sev, 'career', t, '', n2, 'career %s-%s, was %s-%s%s' % (w[0], w[1], v[0], v[1], ' (approved correction)' if sev == 'info' else ' (LOST STATS)'))
            elif w != v:
                add('info', 'career', t, '', n2, 'career %s-%s, was %s-%s' % (w[0], w[1], v[0], v[1]))
        for nm, v in og.items():
            n2 = canon(nm); w = ng.get(n2)
            if w is None:
                add('error', 'career', t, '', nm, 'goalie missing from new careers'); continue
            if w[0] < v[0] or w[1] < v[1] or w[2] < v[2]:
                sev = 'info' if (nm in approved or n2 in approved) else 'error'
                add(sev, 'career', t, '', n2, 'goalie %s-%s-%s, was %s-%s-%s' % (*w, *v))
        for nm in nc:
            if nm not in {canon(x) for x in oc}:
                add('info', 'career', t, '', nm, 'new career on the site: %s-%s' % tuple(nc[nm]))
        top = sorted(nc.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:10]
        add('info', 'leaderboard', t, '', 'Points top 10', '; '.join('%s %d' % (k, v[0] + v[1]) for k, v in top))
    # names on the leaderboards that are alternate spellings
    for t in ('varsity', 'jv'):
        nc, ng = careers(NH, IX['adj'], t)
        for nm in list(nc) + list(ng):
            if nm.lower() in ALT:
                add('error', 'leaderboard', t, '', nm, 'alternate spelling of %s shown as a separate player' % ALT[nm.lower()])

# ---------- titles and photos ----------
for t, L in DEC.get('titles_added', {}).items():
    if t.startswith('_'):
        continue
    for tt in L:
        if not any(tt[0] == x[0] and tt[1] == x[1] for x in IX['titles'].get(t, [])):
            add('error', 'titles', t, tt[0], tt[1], 'approved title missing from History index')
        else:
            add('info', 'titles', t, tt[0], tt[1], 'shown in Championships (%s)' % (tt[3] if len(tt) > 3 else ''))
for (t, s), J in SE.items():
    for u in [J.get('photo')] + [((J.get('champ') or {}).get('img'))]:
        if u and not u.startswith('https://'):
            add('error', 'photo', t, s, u, 'photo URL is not https')

os.makedirs('history/audit', exist_ok=True)
with open('history/audit/post_import_audit.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh); w.writerow(['severity', 'area', 'team', 'season', 'item', 'detail']); w.writerows(F)
from collections import Counter
print(Counter(x[0] for x in F))
for x in F:
    if x[0] == 'error':
        print(' | '.join(map(str, x)))
