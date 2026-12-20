#!/usr/bin/env python3
"""Sources and coverage for every HBHC season (both teams, 1998-99 to the current season).

Writes history/provenance.json, which the site's season pages use for their uniform
"Sources & Coverage" section and the season table's Source column.

  python3 scripts/build_provenance.py      (build_history.py runs it at the end)

Every season gets the same fields:
  status   official-gamesheet | official-mvcha | reconstructed
  cats     roster / coaches / schedule / box / stats / record -> {"how": ..., "src": [type ids]}
  docs     type id -> [[url, label], ...]   (every source document behind that season)
Counts (players, games, box scores) are not stored here: the page counts them from the
season file itself, so they can never disagree with what is shown.
"""
import glob, gzip, json, os, re
from collections import defaultdict, OrderedDict
from urllib.parse import urlparse, parse_qs, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

TYPES = OrderedDict([
    ('gamesheet', {'name': 'GameSheet', 'long': 'GameSheet game sheets and season stats (the MVCHA\'s official scoring system from 2026–27)', 'home': 'https://gamesheetstats.com/seasons/15701'}),
    ('mvcha', {'name': 'MVCHA', 'long': 'MVCHA box scores and season stats (mvchahockey.org)', 'home': 'https://www.mvchahockey.org'}),
    ('club', {'name': 'HBHC club records', 'long': 'HBHC club documents: game day rosters, schedules, worker and playoff schedules, and scores from the club\'s TeamPages site', 'home': ''}),
    ('stl', {'name': 'STL High School Sports', 'long': 'stats.stlhighschoolsports.com rosters, schedules, box scores and season stats', 'home': 'https://stats.stlhighschoolsports.com'}),
    ('newsleader', {'name': 'Highland News Leader', 'long': 'Highland News Leader articles (Louis Latzer Memorial Public Library digital archive)', 'home': 'https://louislatzermemorialpublic.historyarchives.online'}),
    ('yearbook', {'name': 'Highland High yearbook', 'long': 'Highland High School yearbooks (Highland Public Library digital collection)', 'home': 'https://highlandillibrary.org'}),
    ('program', {'name': 'HBHC program book', 'long': 'HBHC season program books', 'home': '/program-book'}),
    ('website', {'name': 'Old club websites', 'long': 'The club\'s earlier websites (eteamz via the Internet Archive, TeamPages)', 'home': ''}),
    ('mvchahist', {'name': 'MVCHA History', 'long': 'MVCHA History 1995–2015 (league publication)', 'home': ''}),
    ('othernews', {'name': 'Other newspapers', 'long': 'The Telegraph (Alton), EdGlenToday, RiverBender', 'home': ''}),
    ('sheet', {'name': 'Club all-time stat sheet', 'long': 'The club\'s all-time scoring spreadsheet (career totals only)', 'home': ''}),
])
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def stype(u):
    u = u or ''
    if 'gamesheetstats' in u: return 'gamesheet'
    if 'mvchahockey.org' in u: return 'mvcha'
    if 'stlhighschoolsports' in u: return 'stl'
    if 'historyarchives' in u: return 'newsleader'
    if 'highlandillibrary' in u or 'yearbook' in u.lower(): return 'yearbook'
    if 'program-book' in u: return 'program'
    if 'teampages.com' in u or 'eteamz' in u or 'web.archive.org' in u: return 'website'
    if 'MVCHA' in u and 'History' in u: return 'mvchahist'
    if any(d in u for d in ('thetelegraph', 'edglentoday', 'riverbender')): return 'othernews'
    return None


def label(u, ev=None):
    """A short, human description of one source document."""
    t = stype(u); q = parse_qs(urlparse(u).query)
    if t == 'stl':
        f = urlparse(u).path.rsplit('/', 1)[-1]
        kind = {'boxscore.php': 'Box score', 'teamschedule.php': 'Team schedule', 'teamroster.php': 'Team roster',
                'teamstatoverall.php': 'Season stats', 'teamstatplayer.php': 'Player game log'}.get(f, 'Stats page')
        if kind == 'Box score' and ev and q.get('e', [''])[0] in ev:
            d, opp = ev[q['e'][0]]
            return 'Box score, %s vs %s' % (fdate(d), opp) if d else 'Box score vs %s' % opp
        return kind
    if t == 'newsleader':
        m = re.search(r'_(\d{4})(\d\d)(\d\d)_', unquote(u))
        return 'Highland News Leader, %s %d, %s' % (MON[int(m.group(2)) - 1], int(m.group(3)), m.group(1)) if m else 'Highland News Leader article'
    if t == 'yearbook':
        m = re.search(r'HL(\d{4})\.pdf(?:#page=(\d+))?', u)
        return ('Highland High yearbook %s' % m.group(1) + (', p. %s' % m.group(2) if m.group(2) else '')) if m else 'Highland High yearbook'
    if t == 'website':
        if 'eteamz' in u:
            m = re.search(r'/web/(\d{4})(\d\d)(\d\d)', u); part = u.rstrip('/').rsplit('/', 1)[-1]
            return 'eteamz club site, %s (archived %s %d, %s)' % (part, MON[int(m.group(2)) - 1], int(m.group(3)), m.group(1)) if m else 'eteamz club site (archived)'
        return 'TeamPages club site'
    if t == 'mvchahist':
        m = re.search(r'#page=(\d+)', u); return 'MVCHA History 1995–2015' + (', p. %s' % m.group(1) if m else '')
    if t == 'othernews':
        host = urlparse(u).netloc.replace('www.', '').replace('m.', '')
        name = {'thetelegraph.com': 'The Telegraph', 'edglentoday.com': 'EdGlenToday', 'riverbender.com': 'RiverBender'}.get(host, host)
        slug = urlparse(u).path.rstrip('/').rsplit('/', 1)[-1]
        slug = re.sub(r'(-\d+)?\.(php|cfm|html?)$', '', slug).replace('-', ' ')
        return '%s: %s' % (name, slug[:1].upper() + slug[1:]) if slug else name
    return u


def fdate(d):
    try:
        y, m, dd = d.split('-'); return '%s %d, %s' % (MON[int(m) - 1], int(dd), y)
    except Exception:
        return d or ''


def lev(x):
    x = (x or '').lower()
    return 'varsity' if x.startswith('v') else 'jv' if x.startswith('j') else None


def skey(y):
    y = int(y); return '%d-%02d' % (y, (y + 1) % 100)


V = json.load(gzip.open('history/sources/v29/website_import.json.gz'))
D = defaultdict(lambda: {'roster': set(), 'roster_pub': False, 'roster_how': set(), 'coaches': set(), 'schedule': set(), 'box': set(), 'stats': set(),
                         'stats_how': set(), 'record': set(), 'docs': defaultdict(dict)})
EV = {}
for r in V['integrated_schedule']:
    if r.get('box_source') or r.get('source'):
        e = str(r.get('event_id') or '').split('.')[0]
        if e: EV[e] = (r.get('game_date'), re.sub(r'^(vs|at|@)\s+', '', (r.get('event') or '').split(' at ')[0]).strip() or r.get('event'))


def add(t, s, cat, u):
    ty = stype(u)
    if not ty or not t: return
    X = D[(t, s)]
    if cat: X[cat].add(ty)
    X['docs'][ty].setdefault(u, label(u, EV))


def urls(v):
    for p in re.split(r'\s*\|\s*', v or ''):
        if p.startswith('http'): yield p


PUB_ROSTER = {'published roster', 'archived club roster', 'inaugural newspaper roster', 'JV championship photo roster'}
for r in V['integrated_roster_evidence']:
    t, s = lev(r['level']), skey(r['season'])
    for u in urls(r['source']):
        add(t, s, 'roster', u)
    if t and r['evidence_type'] in PUB_ROSTER: D[(t, s)]['roster_pub'] = True
    if t: D[(t, s)]['roster_how'].add(r['evidence_type'])
for r in V['integrated_schedule']:
    t, s = lev(r['level']), skey(r['season'])
    for u in urls(r.get('source')): add(t, s, 'schedule', u)
    for u in urls(r.get('external_result_source')): add(t, s, 'schedule', u)
    for u in urls(r.get('box_source')): add(t, s, 'box', u)
for r in V['integrated_player_season_stats']:
    t, s = lev(r['level']), skey(r['season'])
    for u in (r.get('sources') or []):
        for uu in urls(u): add(t, s, 'stats', uu)
    cov = r.get('published_or_prior_coverage') or ''
    if t: D[(t, s)]['stats_how'].add('published' if cov.startswith('published overall') else 'partial' if 'newspaper' in cov else 'box')
for r in V['integrated_season_history']:
    t = 'jv' if (r['subject'] or '').lower().startswith('jv') else 'varsity'
    s = skey(r['season'])
    for u in urls(r.get('source')):
        add(t, s, 'record' if r['subject'] in ('team', 'JV team') else None, u)
for r in V['photo_index']:
    m = re.match(r'(\d{4})', r.get('season') or '')
    if m:
        for u in urls(r.get('source')): add('varsity', skey(m.group(1)), None, u)
for r in V.get('divisional_history', []):
    for u in urls(r.get('source')): add('varsity', skey(r['season']) if str(r.get('season', '')).isdigit() else None, 'record', u)

PROGRAM = {'2000-01', '2001-02', '2025-26', '2026-27'}
# club documents added after V29 (history/additions): program books, Coach Hawkins' papers
import csv
def _add(name):
    p = os.path.join('history', 'additions', name)
    return list(csv.DictReader(open(p, encoding='utf-8-sig'))) if os.path.exists(p) else []
ASRC = {r['source_id']: r for r in _add('sources.csv')}
ADDED = defaultdict(set)
for name, cat in (('rosters.csv', 'roster'), ('coaches.csv', 'coaches'), ('games.csv', 'schedule'), ('games.csv', 'record'), ('player_season_stats.csv', 'stats')):
    for r in _add(name):
        src = ASRC.get(r.get('source_id'), {})
        ty = 'program' if (src.get('type') == 'program book') else 'club'
        ADDED[(r['team'].lower(), r['season'], cat)].add(ty)
        loc = src.get('url_or_location') or ''
        if loc: D[(r['team'].lower(), r['season'])]['docs'][ty].setdefault(loc, src.get('title') or loc)   # program books posted on /program-book (keep in step with history-tools.js)
OUT = {'types': TYPES, 'seasons': {'varsity': {}, 'jv': {}}}
for f in sorted(glob.glob('seasons/*.json')):
    m = re.match(r'seasons/(varsity|jv)-(\d{4}-\d\d)\.json$', f)
    if not m: continue
    t, s = m.groups(); J = json.load(open(f, encoding='utf-8')); X = D[(t, s)]
    src = (J.get('source') or '')
    if s >= '2026-27' or 'GameSheet' in src: status = 'official-gamesheet'
    elif s >= '2015-16': status = 'official-mvcha'
    else: status = 'reconstructed'
    for g in J.get('games', []):
        for u in g.get('src') or []: add(t, s, 'box', u)
    for u in ((J.get('extra') or {}).get('sources') or []): add(t, s, None, u)
    for u in ((J.get('coaches') or {}).get('src') or []): add(t, s, 'coaches', u)
    P = OrderedDict(status=status)
    if status != 'reconstructed':
        lg = 'gamesheet' if status == 'official-gamesheet' else 'mvcha'
        co = ['club'] if (J.get('coaches') or {}).get('head') else []
        P['cats'] = OrderedDict(roster={'how': 'league', 'src': [lg]}, coaches={'how': 'club' if co else 'none', 'src': co},
                                schedule={'how': 'league', 'src': [lg]}, box={'how': 'league', 'src': [lg]},
                                stats={'how': 'league', 'src': [lg]}, record={'how': 'league', 'src': [lg]})
        P['docs'] = {}
        if lg == 'mvcha':
            P['archive'] = 'https://github.com/kevinthole-HBHC/bulldogs-schedule/blob/main/archive/HBHC_MVCHA_boxscores_2015-2026.json'
    else:
        club = 'TeamPages' in src or 'game day rosters' in src
        if club:
            for c in ('roster', 'coaches', 'schedule', 'record'): X[c].add('club')
        for c in ('roster', 'coaches', 'schedule', 'record', 'stats'): X[c] |= ADDED[(t, s, c)]
        if s in PROGRAM and not X['docs']['program']:
            X['docs']['program'].setdefault('/program-book#' + s, 'HBHC %s program book' % s.replace('-', '–'))
        stats_how = 'program' if 'program' in ADDED[(t, s, 'stats')] else 'published' if 'published' in X['stats_how'] else 'box' if X['box'] else 'partial' if X['stats_how'] else 'none'
        P['cats'] = OrderedDict(
            roster={'how': 'club' if club else 'program' if 'program' in ADDED[(t, s, 'roster')] else 'published' if X['roster_pub'] else 'assembled' if J.get('roster') else 'none', 'src': sorted(X['roster'], key=list(TYPES).index)},
            coaches={'how': 'club' if club or ADDED[(t, s, 'coaches')] else 'documented' if (J.get('coaches') or {}).get('head') or (J.get('coaches') or {}).get('staff') or (J.get('coaches') or {}).get('assistants') else 'none',
                     'src': sorted(X['coaches'], key=list(TYPES).index)},
            schedule={'how': 'club' if club else 'program' if 'program' in ADDED[(t, s, 'schedule')] else 'documented' if J.get('games') else 'none', 'src': sorted(X['schedule'], key=list(TYPES).index)},
            box={'how': 'documented' if X['box'] else 'none', 'src': sorted(X['box'], key=list(TYPES).index)},
            stats=OrderedDict([('how', stats_how), ('src', sorted(X['stats'], key=list(TYPES).index))] + ([('scope', 'regular season')] if any('regular season only' in (r.get('notes') or '') and r['team'].lower() == t and r['season'] == s for r in _add('player_season_stats.csv')) else [])),
            record={'how': 'documented', 'src': sorted(X['record'] | X['schedule'], key=list(TYPES).index)})
        P['docs'] = OrderedDict((k, sorted([[u, l] for u, l in X['docs'][k].items()], key=lambda x: (x[1], x[0]))) for k in TYPES if X['docs'].get(k))
    OUT['seasons'][t][s] = P

json.dump(OUT, open('history/provenance.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
n = sum(len(v) for v in OUT['seasons'].values())
d = sum(len(x) for v in OUT['seasons'].values() for P in v.values() for x in P.get('docs', {}).values())
print('provenance: %d seasons, %d source documents -> history/provenance.json (%d KB)' % (n, d, os.path.getsize('history/provenance.json') // 1024))
