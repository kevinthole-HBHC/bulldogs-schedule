#!/usr/bin/env python3
"""Build the HBHC historical seasons (1998-99 to 2014-15) for the History page.

Run from the repo root:  python3 scripts/build_history.py

Inputs (never written by this script):
  history/sources/v29/website_import.json.gz   V29 reconstructed database (canonical import)
  history/baseline/                            what the site showed before the import (2013-15 season files,
                                               inline HIST/HX/ADJ) - kept so the build can be rerun at any time
  history/sources/workbook_all_time_2025-02.csv the club's all-time stat sheet (reference only)
  history/decisions.json                       approved merges, corrections, titles, records, photos
  history/additions/*.csv                      new evidence added after V29 (e.g. Coach Hawkins' MVCHA papers)

Outputs (rebuilt every run):
  seasons/{varsity,jv}-YYYY-YY.json for 1998-99 .. 2014-15
  history/index.json      season summaries, titles, division finishes and leftover workbook totals for the site
  history/players.json    one identity per player: display name, alternate spellings, numbers, seasons, flags
  history/audit/*.csv     coverage, conflicts, career accounting, identity decisions

Rules (from the V29 import guide and the 2026-12-19 approvals):
  - Missing values are null (shown as a dash), never zero. Partial stats are documented minimums.
  - Published season totals take precedence; game-only evidence fills seasons/fields with no published value.
    The two are never added together, and duplicate observations of one game are counted once.
  - A player can be on both the varsity and JV roster in a season under one identity; stats stay separate.
  - Existing site data for 2013-14 and 2014-15 is kept; V29 adds to it. Nothing from 2015-16 on is touched,
    except the approved 2015-16 team photo swap (done in that season's file by hand).
"""
import csv, glob, gzip, json, os, re, unicodedata
from collections import defaultdict, OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(ROOT, 'history')
V = json.load(gzip.open(os.path.join(H, 'sources/v29/website_import.json.gz'), 'rt', encoding='utf-8'))
DEC = json.load(open(os.path.join(H, 'decisions.json'), encoding='utf-8'))
BASE = json.load(open(os.path.join(H, 'baseline/site_inline.json'), encoding='utf-8'))
FIRST, LAST = 1998, 2014
TEAMS = {'Varsity': 'varsity', 'JV': 'jv'}
PAGES = 'https://kevinthole-hbhc.github.io/bulldogs-schedule/'
IMG = 'https://irp.cdn-website.com/5f49ebc6/dms3rep/multi/'

def sk(y): return '%d-%02d' % (y, (y + 1) % 100)
def norm(n):
    n = unicodedata.normalize('NFKD', str(n or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', n)
def num(v):
    if v is None or v == '': return None
    try:
        f = float(v); return int(f) if f == int(f) else f
    except (TypeError, ValueError): return None
def jn(v):
    v = num(v); return '' if v is None else str(v)

# ---------------------------------------------------------------- additions (new evidence after V29)
def read_add(name):
    p = os.path.join(H, 'additions', name)
    if not os.path.exists(p): return []
    rows = [r for r in csv.DictReader(open(p, encoding='utf-8-sig')) if any((v or '').strip() for v in r.values())]
    return [r for r in rows if not (r.get(next(iter(r)), '') or '').startswith('#')]
ADD = {n: read_add(n + '.csv') for n in ('sources', 'players', 'rosters', 'games', 'player_game_stats', 'player_season_stats', 'honors', 'standings', 'notes', 'photos')}
ADD_SRC = {r['source_id']: r for r in ADD['sources']}

# ---------------------------------------------------------------- identities
PL = {p['hbhc_player_id']: p for p in V['integrated_players']}
CANON = {}        # any id -> canonical id
DISPLAY = {}      # canonical id -> display name
ALTS = defaultdict(set)
FLAGS = {}
for m in DEC['merges']:
    cid = m['ids'][0]
    for i in m['ids']: CANON[i] = cid
    DISPLAY[cid] = m['name']
    for i in m['ids']:
        if i in PL:
            ALTS[cid].add(PL[i]['player_display_name'])
            for n in (PL[i]['source_names'] or '').split(';'):
                if n.strip(): ALTS[cid].add(n.strip())
    ALTS[cid].update(m['alternates'])
    FLAGS[cid] = {'spelling_status': m['spelling_status'], 'merge_reason': m['reason']}
for i, p in PL.items():
    CANON.setdefault(i, i)
    c = CANON[i]
    DISPLAY.setdefault(c, p['player_display_name'])
    ALTS[c].add(p['player_display_name'])
for r in ADD['players']:  # new identities or extra spellings from added records
    c = r.get('hbhc_player_id') or ('add-' + norm(r['display_name']))
    CANON.setdefault(c, c); DISPLAY.setdefault(c, r['display_name'])
    for n in (r.get('alternates') or '').split(';'):
        if n.strip(): ALTS[c].add(n.strip())
def cid(i): return CANON.get(i, i) if i else None

# alias lookup: normalized name -> canonical id (V29 aliases + merges + display names)
ALIAS = defaultdict(set)
for a in V['player_aliases']:
    ALIAS[norm(a['source_name'])].add(cid(a['hbhc_player_id']))
for c, names in ALTS.items():
    for n in names: ALIAS[norm(n)].add(c)
for c, n in DISPLAY.items(): ALIAS[norm(n)].add(c)
def find_id(name):
    ids = {x for x in ALIAS.get(norm(name), set()) if x}
    return next(iter(ids)) if len(ids) == 1 else None

# Site names win for players already on the site (keeps post-2015 seasons and photos joined up)
SITE_NAMES = set(BASE['adj']['sk']) | set(BASE['adj']['gl'])
for k in BASE['hist']:
    for s, S in BASE['hist'][k].items():
        for r in S['sk'] + S['gl']: SITE_NAMES.add(r[0])
BASESEASON = {}
for f in glob.glob(os.path.join(H, 'baseline/seasons/*.json')):
    J = json.load(open(f, encoding='utf-8')); BASESEASON[(J['team'], J['season'])] = J
    for r in J['roster']: SITE_NAMES.add(r[1])
merge_named = {m['name'] for m in DEC['merges']}
SITE_ONLY = {}    # site names with no V29 identity -> synthetic id
for n in sorted(SITE_NAMES):
    c = find_id(n)
    if c:
        if DISPLAY[c] not in merge_named: DISPLAY[c] = n
        ALTS[c].add(n)
    else:
        c = 'site-' + norm(n); CANON[c] = c; DISPLAY[c] = n; ALTS[c].add(n); SITE_ONLY[n] = c
        ALIAS[norm(n)].add(c)
def site_id(name):
    return find_id(name) or SITE_ONLY.get(name)

# ---------------------------------------------------------------- season / level containers
S = defaultdict(lambda: {'roster': OrderedDict(), 'games': [], 'other': [], 'club': [], 'notes': [], 'honors': defaultdict(list),
                         'coaches': {'head': None, 'assistants': [], 'notes': []}, 'standings': [], 'sources': set()})
def seas(team, s): return S[(team, s)]

# ---------------------------------------------------------------- rosters
ROSTER_ALT = defaultdict(list)   # (cid) -> alternate jersey notes
for r in V['integrated_rosters']:
    s = sk(r['season']); c = cid(r['hbhc_player_id'])
    if r['level'] not in TEAMS:
        seas('club', s)['club'].append((c, r)); continue
    t = TEAMS[r['level']]; R = seas(t, s)['roster']
    pos = (r['position1'] or '').upper()
    g = pos.startswith('G')
    if c in R:  # merged duplicate inside one season: keep the better-documented entry, remember the other
        old = R[c]
        if not old['jersey'] and r['jersey']: old['jersey'] = jn(r['jersey'])
        old['evidence'] |= set(r['evidence_types']); old['goalie'] = old['goalie'] or g
        if r['swing_status'] and 'swing' in str(r['swing_status']).lower(): old['swing'] = r['swing_status']
        continue
    R[c] = {'jersey': jn(r['jersey']), 'goalie': g, 'status': r['membership_status'], 'swing': r['swing_status'],
            'evidence': set(r['evidence_types']), 'grad': r['graduation_year'], 'sources': r['sources']}
for r in ADD['rosters']:
    t = r['team'].lower(); s = r['season']; c = site_id(r['player']) or ('add-' + norm(r['player']))
    if c not in DISPLAY: CANON[c] = c; DISPLAY[c] = r['player']
    R = seas(t, s)['roster']; jr = str(r.get('jersey', '') or '').strip(); gk = (r.get('position', '') or '').upper().startswith('G')
    src = ADD_SRC.get(r.get('source_id'), {}).get('type') or 'added record'
    if c in R:   # known player: fill a missing number, never overwrite one (the conflict is recorded instead)
        e = R[c]; e['evidence'] = set(e['evidence']) | {src}; e['goalie'] = e['goalie'] or gk
        e['sources'] = list(e.get('sources') or []) + [r.get('source_id', '')]
        if jr and not e['jersey']: e['jersey'] = jr
        elif jr and e['jersey'] != jr: ROSTER_ALT[c].append('%s %s: %s #%s, kept #%s' % (s, t, ADD_SRC.get(r.get('source_id'), {}).get('title') or r.get('source_id'), jr, e['jersey']))
    else:
        R[c] = {'jersey': jr, 'goalie': gk, 'status': 'added record', 'swing': '', 'evidence': {src}, 'grad': None, 'sources': [r.get('source_id', '')]}

# site rosters for 2013-14 / 2014-15 win on jersey numbers and membership
for (t, s), J in BASESEASON.items():
    R = seas(t, s)['roster']
    for row in J['roster']:
        c = site_id(row[1])
        if c in R and R[c]['jersey'] and R[c]['jersey'] != str(row[0]):
            ROSTER_ALT[c].append('%s %s: site #%s, V29 #%s' % (s, t, row[0], R[c]['jersey']))
        e = R.get(c) or {'goalie': False, 'status': 'site game-day roster', 'swing': '', 'evidence': set(), 'grad': None, 'sources': []}
        e['jersey'] = str(row[0]); e['goalie'] = e['goalie'] or row[2] == 'G'
        e['evidence'] = set(e['evidence']) | {'site game-day roster'}
        R[c] = e
# approved: Trevor Klostermann is a goalie in 2013-14 varsity (STL 2-1-0); he stays #34

# ---------------------------------------------------------------- games
LEVEL_FIX = {}
for k, v in DEC['game_levels'].items():
    if k.startswith('_'): continue
    LEVEL_FIX[k] = TEAMS[v] if v in TEAMS else v.lower()
def level_for(r):
    if r['level'] in TEAMS: return TEAMS[r['level']]
    for pat, t in LEVEL_FIX.items():
        if re.fullmatch(pat.replace('*', '.*'), r['game_key']): return t
    return None

GP = defaultdict(list)
for r in V['integrated_game_players']: GP[r['game_key']].append(r)
PER = defaultdict(list)
for r in V['integrated_period_scores']:
    if r['period_available']: PER[r['game_key']].append(r)
CTX = defaultdict(list)
for r in V['integrated_context_observations']: CTX[r['game_key']].append(r)
EVT = defaultdict(list)
for r in V['newspaper_scoring_events']: EVT[(int(r['season']), str(r['event_id']))].append(r)
CORR = defaultdict(list)
for r in V['statistical_correction_audit']: CORR[(str(r['season']), str(r['game_date']))].append(r)
NCONF = defaultdict(list)
for r in V['varsity_newspaper_conflicts_final']: NCONF[(str(r['season']), str(r['game_date']))].append(r)
BOXCHK = {(str(r['season']), str(r['event_id'])): r for r in V['source_box_goal_reconciliation']}

def opp_name(ev):
    ev = re.sub(r'^(vs\.?|at|@)\s+', '', ev or '').strip()
    ev = re.sub(r'\s+at\s+.*$', '', ev)
    return ev

def rink(ev):
    m = re.search(r'\s+at\s+(.+)$', ev or ''); return m.group(1) if m else ''

game_keys_used = set()
for r in sorted(V['integrated_schedule'], key=lambda r: (r['game_date'] or '9999', r['game_key'])):
    s = sk(int(r['season']))
    t = level_for(r)
    if not r['count_in_documented_games']:
        tgt = t or 'club'
        seas(tgt, s)['other'].append([r['game_date'], opp_name(r['event']), r['entry_type'], r.get('score_raw') or '', r.get('source') or '', r.get('external_result_note') or ''])
        continue
    if t is None:
        seas('club', s)['other'].append([r['game_date'], opp_name(r['event']), r['entry_type'], r.get('score_raw') or '', r.get('source') or '', ''])
        continue
    hs, os_ = num(r['highland_goals']), num(r['opponent_goals'])
    res = r['result'] if r['count_in_known_scores'] else None
    cls = (r.get('classification_raw') or '').lower()
    g = OrderedDict()
    g['key'] = r['game_key']; g['d'] = r['game_date']; g['tm'] = r.get('time_raw') or ''
    g['rk'] = rink(r['event']); g['ty'] = 'P' if cls in ('p', 'playoff') else 'R'
    g['home'] = None; g['opp'] = opp_name(r['event'])
    g['hs'] = hs; g['os'] = os_; g['r'] = res
    if not g['d']: g['dnote'] = 'Date unknown'
    per = PER.get(r['game_key'], [])
    hrow = [p for p in per if str(p['highland']) in ('1', 'True', 'true')]
    orow = [p for p in per if str(p['highland']) not in ('1', 'True', 'true')]
    if hrow and orow:
        h0, o0 = hrow[0], orow[0]
        cols = ['1', '2', '3'] + (['OT'] if (h0['extra_period'] is not None or o0['extra_period'] is not None) else []) + ['F']
        def pr(x): return [num(x['period_1']), num(x['period_2']), num(x['period_3'])] + ([num(x['extra_period'])] if 'OT' in cols else []) + [num(x['final_raw'])]
        g['per'] = cols; g['hp'] = pr(h0); g['op'] = pr(o0)
    else:
        g['per'] = []
    hsk, hg, osk, og = [], [], [], []
    seen = set()
    for p in GP.get(r['game_key'], []):
        key = (p['side'], cid(p['player_id']) if p['side'] == 'Highland' else p['player_id'], p['stat_type'])
        if key in seen: continue
        seen.add(key)
        if p['side'] == 'Highland':
            c = cid(p['player_id']); nm = DISPLAY.get(c, p['player_display_name'])
            jer = seas(t, s)['roster'].get(c, {}).get('jersey', '')
        else:
            nm = p['player_display_name']; jer = ''
        if p['stat_type'] == 'goalie':
            dec = 'W' if p.get('wins') else 'L' if p.get('losses') else 'T' if p.get('ties') else None
            sa, ga, sv = num(p.get('shots_against')), num(p.get('goals_against')), num(p.get('saves'))
            if sa is None and ga is not None and sv is not None: sa = ga + sv
            row = [jer, nm, num(p.get('minutes')), dec, sa, ga, sv]
            (hg if p['side'] == 'Highland' else og).append(row)
        else:
            row = [jer, nm, num(p.get('goals')), num(p.get('assists')), num(p.get('conventional_points')), None]
            (hsk if p['side'] == 'Highland' else osk).append(row)
    g['hsk'] = hsk; g['hg'] = hg; g['osk'] = osk; g['og'] = og
    g['pim'] = [None, None]
    ev = EVT.get((int(r['season']), str(r['event_id'])), [])
    if ev:
        g['goals'] = [{'per': e['period'] or '', 'time': e['time_raw'] or '', 'str': '', 'team': 'H' if (e['team'] or '').lower().startswith('high') else 'O',
                       'desc': (DISPLAY.get(cid(e['scorer_hbhc_player_id']), e['scorer']) if e['scorer_hbhc_player_id'] else e['scorer'] or '') +
                       ((' (' + ', '.join(x for x in [DISPLAY.get(cid(e['assist1_hbhc_player_id']), e['assist1']) if e['assist1_hbhc_player_id'] else e['assist1'],
                                                      DISPLAY.get(cid(e['assist2_hbhc_player_id']), e['assist2']) if e['assist2_hbhc_player_id'] else e['assist2']] if x) + ')') if (e['assist1'] or e['assist2']) else '')} for e in ev]
    notes = []
    shots = {}
    for c in CTX.get(r['game_key'], []):
        if c.get('identity_link_status') == 'unassigned_team_row_candidate':
            for lab, val in c['values'] or []:
                if lab == 'Sht' and num(val) is not None: shots['H' if str(c['highland']) in ('1', 'True') else 'O'] = num(val)
    if shots: notes.append('Team shots (source team row): Highland %s, %s %s.' % (shots.get('H', '—'), g['opp'], shots.get('O', '—')))
    chk = BOXCHK.get((str(r['season']), str(r['event_id'])))
    if chk and str(chk['status']).startswith('goal sum differs'):
        notes.append('Player goals in the source box score (%s) add up to less than the team score (%s); the box score is incomplete.' % (num(chk['sum_published_skater_goals']), num(chk['highland_goals'])))
    done = set()
    for c in NCONF.get((str(r['season']), str(r['game_date'])), []):
        done.add((norm(c['name']), c['field']))
        notes.append('Sources disagree on %s\'s %s: box score %s (shown), newspaper %s.' % (c['name'], c['field'].replace('_', ' '), c['stl_value'], c['newspaper_value']))
    for c in CORR.get((str(r['season']), str(r['game_date'])), []):
        if (norm(c['player']), c['field']) in done: continue
        notes.append('Source check on %s\'s %s: %s shown (other source: %s); %s.' % (c['player'], c['field'].replace('_', ' '), c['preferred_value'], c['alternate_value'], c['decision']))
    if r['game_key'].startswith('teampages:2013') and r['level'] not in TEAMS:
        notes.append('Level confirmed as JV from the club 2013-14 JV schedule (V29 listed it as unconfirmed).')
    if not r['count_in_known_scores']: notes.append('Final score not documented.')
    if r.get('external_result_note'): notes.append(r['external_result_note'])
    if notes: g['notes'] = notes
    g['src'] = [x for x in [r.get('source'), r.get('box_source')] if x]
    for x in g['src']: seas(t, s)['sources'].add(x)
    seas(t, s)['games'].append(g); game_keys_used.add(r['game_key'])

for r in ADD['games']:   # added games: a new game_key, or extra detail for a known one
    t = r['team'].lower(); s = r['season']; L = seas(t, s)['games']
    k = r.get('game_key') or ('add:%s:%s:%s' % (s, r['date'], norm(r['opponent'])))
    g = next((x for x in L if x['key'] == k), None)
    if g is None:
        g = OrderedDict(key=k, d=r['date'] or None, tm=r.get('time', ''), rk=r.get('rink', ''), ty='P' if r.get('type', '').upper().startswith('P') else 'R',
                        home=None, opp=r['opponent'], hs=num(r.get('highland_score')), os=num(r.get('opponent_score')), r=None, per=[], hsk=[], hg=[], osk=[], og=[], pim=[None, None])
        if g['hs'] is not None and g['os'] is not None: g['r'] = 'W' if g['hs'] > g['os'] else 'L' if g['hs'] < g['os'] else 'T'
        L.append(g)
        g.setdefault('notes', []).append('Added from %s.' % (ADD_SRC.get(r.get('source_id'), {}).get('title') or r.get('source_id') or 'later evidence'))
    else:   # known game: fill what is missing, never overwrite a score; differences are noted on the game
        sn = ADD_SRC.get(r.get('source_id'), {}).get('title') or r.get('source_id') or 'later evidence'; fill = []
        hs, os_ = num(r.get('highland_score')), num(r.get('opponent_score'))
        if hs is not None and os_ is not None and g['hs'] is not None and g['os'] is not None and (hs, os_) != (g['hs'], g['os']):
            g.setdefault('notes', []).append('%s lists the score as %s-%s.' % (sn, hs, os_))
        if g.get('hs') is None and hs is not None: g['hs'] = hs; fill.append('score')
        if g.get('os') is None and os_ is not None: g['os'] = os_; 'score' in fill or fill.append('score')
        if g['hs'] is not None and g['os'] is not None and not g.get('r'): g['r'] = 'W' if g['hs'] > g['os'] else 'L' if g['hs'] < g['os'] else 'T'
        if r.get('time') and not g.get('tm'): g['tm'] = r['time']; fill.append('time')
        elif r.get('time') and g.get('tm') and g['tm'].replace(' ', '').lower() != r['time'].replace(' ', '').lower():
            g.setdefault('notes', []).append('%s lists the start time as %s.' % (sn, r['time']))
        if r.get('rink') and not g.get('rk'): g['rk'] = r['rink']; fill.append('rink')
        if r.get('date') and not g.get('d'): g['d'] = r['date']; fill.append('date')
        ty = r.get('type', '').upper()[:1]
        if ty in ('P', 'R') and g.get('ty') != ty: g['ty'] = ty; fill.append('post-season' if ty == 'P' else 'regular season')
        if fill: g.setdefault('notes', []).append('%s from %s.' % (' and '.join(fill).capitalize(), sn))
    hm = (r.get('home') or '').strip().upper()[:1]
    if hm in ('Y', 'N') and g.get('home') is None: g['home'] = hm == 'Y'
    if r.get('notes'): g.setdefault('notes', []).append(r['notes'])

for r in ADD['player_game_stats']:   # added box-score lines for a known or added game (never doubled: replaces the same player's line)
    t = r['team'].lower(); s = r['season']; g = next((x for x in seas(t, s)['games'] if x['key'] == r['game_key']), None)
    if g is None: continue
    c = site_id(r['player']); nm = DISPLAY.get(c, r['player']); jer = seas(t, s)['roster'].get(c, {}).get('jersey', '')
    if (r.get('stat_type') or 'skater') == 'goalie':
        g['hg'] = [x for x in g['hg'] if x[1] != nm] + [[jer, nm, num(r.get('minutes')), r.get('decision') or None, num(r.get('shots_against')), num(r.get('goals_against')), num(r.get('saves'))]]
    else:
        G_, A_ = num(r.get('goals')), num(r.get('assists'))
        g['hsk'] = [x for x in g['hsk'] if x[1] != nm] + [[jer, nm, G_, A_, (G_ or 0) + (A_ or 0) if (G_ is not None or A_ is not None) else None, num(r.get('pim'))]]
    g.setdefault('notes', []).append('%s line added from %s.' % (nm, r.get('source_id') or 'later evidence'))

# site games for 2013-15 are the baseline; V29 games carry the extra detail (same date + score = same game)
for (t, s), J in BASESEASON.items():
    L = seas(t, s)['games']
    merged = []
    for bg in J['games']:
        m = [g for g in L if g['d'] == bg['d'] and g['hs'] == bg['hs'] and g['os'] == bg['os']]
        g = m[0] if m else OrderedDict(key='site:%s:%s:%s' % (t, s, bg['d']), per=[], hsk=[], hg=[], osk=[], og=[], pim=[None, None])
        for f in ('d', 'rk', 'ty', 'home', 'opp', 'hs', 'os', 'r'):
            if f in bg: g[f] = bg[f]
        merged.append(g)
    extra = [g for g in L if g not in merged]
    for g in extra: g.setdefault('notes', []).append('Listed in V29 only; not on the club schedule.')
    seas(t, s)['games'] = sorted(merged + extra, key=lambda g: g['d'] or '9999')

# ---------------------------------------------------------------- season stats (selected values; merged identities recomputed)
SST = defaultdict(list)
for r in V['integrated_player_season_stats']:
    if r['level'] not in TEAMS: continue
    SST[(sk(r['season']), TEAMS[r['level']], cid(r['hbhc_player_id']), r['stat_type'])].append(r)
FIELDS = {'skater': ['goals', 'assists', 'shots', 'pim', 'gwg'], 'goalie': ['wins', 'losses', 'ties', 'minutes', 'goals_against', 'saves', 'shutouts', 'shots_against']}
def game_evidence(t, s, c, st, field):
    vals = {}
    for g in seas(t, s)['games']:
        for p in GP.get(g['key'], []):
            if p['side'] == 'Highland' and cid(p['player_id']) == c and p['stat_type'] == st and p.get(field) is not None:
                vals[g['key']] = max(vals.get(g['key'], 0), p[field])
    return sum(vals.values()) if vals else None
STAT = {}
for (s, t, c, st), rows in SST.items():
    out = {}
    for f in FIELDS[st]:
        if len(rows) == 1:
            out[f] = num(rows[0].get(f))
        else:   # merged identities: published value wins, otherwise count each game once
            pub = [num(r.get('published_or_prior_' + f)) for r in rows if num(r.get('published_or_prior_' + f)) is not None]
            out[f] = max(pub) if pub else game_evidence(t, s, c, st, f)
    out['pub_sa'] = any(num(r.get('published_or_prior_shots_against')) is not None for r in rows)
    out['coverage'] = '; '.join(sorted({r['coverage'] or '' for r in rows} - {''}))
    out['sources'] = sorted({x for r in rows for x in (r['sources'] or [])})
    STAT[(s, t, c, st)] = out
SUPER = []
for r in ADD['player_season_stats']:
    c = site_id(r['player']) or ('add-' + norm(r['player'])); st = r.get('stat_type', 'skater') or 'skater'
    key = (r['season'], r['team'].lower(), c, st); cur = STAT.get(key, {'coverage': '', 'sources': []})
    for f in FIELDS[st]:
        v = num(r.get(f))
        if v is not None and (cur.get(f) is None or (r.get('supersedes', '').lower() == 'yes')):
            if cur.get(f) is not None and cur[f] != v:
                SUPER.append([r['season'], r['team'].lower(), DISPLAY.get(c, r['player']), f.replace('_', ' '), cur[f], v, 'replaced by %s: %s' % (ADD_SRC.get(r.get('source_id'), {}).get('title') or r.get('source_id'), r.get('notes') or 'more complete season total')])
            cur[f] = v
        elif v is not None and cur.get(f) != v:
            SUPER.append([r['season'], r['team'].lower(), DISPLAY.get(c, r['player']), f.replace('_', ' '), v, cur[f], 'kept; %s lists %s' % (ADD_SRC.get(r.get('source_id'), {}).get('title') or r.get('source_id'), v)])
    cur['coverage'] = (cur['coverage'] + '; added: ' + r.get('source_id', '')).strip('; ')
    STAT[key] = cur

SCOPE = list(SUPER)
for r in V['integrated_player_season_stats']:
    for k, v in r.items():
        if k.endswith('_comparison') and v and 'exceeds' in str(v):
            f = k[:-11]; SCOPE.append([sk(r['season']), TEAMS.get(r['level'], r['level']), DISPLAY.get(cid(r['hbhc_player_id']), r['player_display_name']), f.replace('_', ' '), r.get('game_evidence_' + f), r.get(f), 'game evidence exceeds the published season total; published total shown (' + str(v) + ')'])

def box_complete(t, s):
    G = [g for g in seas(t, s)['games'] if g['r']]
    return bool(G) and all(g['hsk'] or g['hg'] for g in G)

def full_lineups(t, s):
    # Most old box scores list only players who scored; GP from them would be 'games with a point'.
    rows = [x for g in seas(t, s)['games'] for x in (g['hsk'] or [])]
    zero = [x for x in rows if not (x[2] or 0) and not (x[3] or 0)]
    return bool(rows) and len(zero) >= 0.1 * len(rows)

def summary(t, s):
    X = seas(t, s); R = X['roster']; comp = box_complete(t, s); gp_ok = comp and full_lineups(t, s)
    app = defaultdict(int); gapp = defaultdict(int); gwg = defaultdict(int)
    for g in X['games']:
        for p in GP.get(g['key'], []):
            if p['side'] != 'Highland': continue
            c = cid(p['player_id'])
            if p['stat_type'] == 'goalie': gapp[c] += 1
            else:
                app[c] += 1; gwg[c] += p.get('game_winning_goals') or 0
    ids = list(R.keys())
    for (s2, t2, c, st) in STAT:
        if s2 == s and t2 == t and c not in ids: ids.append(c)
    sk_rows, gl_rows, anystat = [], [], False
    for c in ids:
        e = R.get(c, {'jersey': '', 'goalie': False}); nm = DISPLAY.get(c, c)
        st_s = STAT.get((s, t, c, 'skater')); st_g = STAT.get((s, t, c, 'goalie'))
        if st_g or e.get('goalie'):
            v = st_g or {}
            if st_g: anystat = True
            sa = v.get('shots_against')
            if v.get('saves') is not None and v.get('goals_against') is not None and sa != v['saves'] + v['goals_against'] and not v.get('pub_sa'):
                if sa is not None: SCOPE.append([s, t, nm, 'shots against', sa, v['saves'] + v['goals_against'], 'shots against set to saves + goals against so save % uses one consistent source'])
                sa = v['saves'] + v['goals_against']
            elif v.get('pub_sa') and v.get('saves') is not None and v.get('goals_against') is not None and sa != v['saves'] + v['goals_against']:
                SCOPE.append([s, t, nm, 'shots against vs saves + goals against', v['saves'] + v['goals_against'], sa, 'published shots against kept; saves/goals against come from a different scope'])
            gl_rows.append([nm, e.get('jersey', ''), gapp[c] if comp and st_g else None, v.get('minutes'), v.get('wins'), v.get('losses'), v.get('ties'),
                            v.get('shutouts'), sa, v.get('goals_against'), v.get('saves')])
        if st_s or not (st_g or e.get('goalie')):
            v = st_s or {}
            if st_s: anystat = True
            gl_flag = 1 if (st_g or e.get('goalie')) else 0
            G_, A_ = v.get('goals'), v.get('assists')
            P_ = (G_ or 0) + (A_ or 0) if (G_ is not None or A_ is not None) else None
            sk_rows.append([nm, e.get('jersey', ''), gl_flag, app[c] if gp_ok and st_s else None, G_, A_, P_, v.get('pim'), v['gwg'] if v.get('gwg') is not None else gwg[c] if comp and st_s else None])
    for row in sk_rows + gl_rows:
        if row[1] is None: row[1] = ''
    W = sum(1 for g in X['games'] if g['r'] == 'W'); L = sum(1 for g in X['games'] if g['r'] == 'L'); T = sum(1 for g in X['games'] if g['r'] == 'T')
    known = [g for g in X['games'] if g['r']]
    team = {'w': W, 'l': L, 't': T, 'gf': sum(g['hs'] for g in known), 'ga': sum(g['os'] for g in known)} if known else {'w': None, 'l': None, 't': None, 'gf': None, 'ga': None}
    out = OrderedDict(team=team, sk=sk_rows, gl=gl_rows)
    if not anystat: out['nostats'] = 1
    out['hist'] = 1
    return out

# ---------------------------------------------------------------- coaches, honors, standings, notes
HONOR_LABEL = {'captain': 'Captain', 'alternate_captain': 'Alternate captain', 'All-Star selection': 'MVCHA All-Star', 'all_star': 'MVCHA All-Star',
               'All-Star participation': 'All-Star Game', 'all_star_participation': 'All-Star Game', 'club_award': 'Club award', 'club_award_honorable_mention': 'Club award, honorable mention',
               'team_award': 'Team award', 'award': 'Award', '110% award': '110% Award', 'america_showcase_team_selection': 'America Showcase team', 'hat_trick': 'Hat trick',
               'All-Star coaching': 'All-Star coach', 'All-Star goaltending': 'All-Star goalie', 'achievement': 'Achievement', 'goalie_starts': 'Goalie starts'}
COACH_FIELDS = {'head_coach': 'head', 'head coach': 'head', 'assistant_coach': 'asst', 'assistant coach': 'asst', 'JV coach': 'jv', 'coach_role': 'role'}
TEAM_NOTE_FIELDS = {'regular_season_record', 'reported_record', 'published_final_record', 'retrospective_record', 'reported inaugural season record', 'reported regular-season record',
                    'interim_record', 'interim_regular_season_record', 'published_interim_record', 'playoff_exit', 'playoff_result', 'playoff_series_win', 'playoff_finish',
                    'playoffs', 'season_opener', 'practice_start', 'home_rink', 'first_annual_meeting_announced', 'reported_roster_size', 'team existence', 'reported_division_place',
                    'postseason_participation', 'reported_wins', 'regular_season_goaltending', 'playoff_result_candidate', 'game_result_candidate', 'undated_game_result', 'partial_game_result'}
def team_of_subject(subj, field):
    s = (subj or '').lower(); f = (field or '').lower()
    if s.startswith('jv') or f.startswith('jv'): return 'jv'
    return 'varsity' if s.startswith('varsity') or s == 'team' else None
for r in V['integrated_season_history']:
    s = sk(int(r['season'])); f = r['field']; val = str(r['value'] or '').strip(); note = (r['note'] or '').strip()
    c = cid(r['hbhc_player_id']) if r['hbhc_player_id'] else find_id(r['subject'])
    who = DISPLAY.get(c, r['subject']) if c else r['subject']
    if f in COACH_FIELDS:
        X = seas('jv' if COACH_FIELDS[f] == 'jv' or 'JV' in val else 'varsity', s); kind = COACH_FIELDS[f]
        if kind == 'role': kind = 'head' if 'Head' in val else 'asst'
        if kind in ('head',) and not X['coaches']['head']: X['coaches']['head'] = who
        elif kind == 'jv':
            if who not in X['coaches']['assistants'] and who != X['coaches']['head']: X['coaches']['assistants'].append(who)
        elif who not in X['coaches']['assistants'] and who != X['coaches']['head']: X['coaches']['assistants'].append(who)
        X['coaches']['notes'].append('%s: %s%s' % (who, val, (' (' + note + ')') if note else ''))
        X['coaches'].setdefault('src', set()).add(r['source'] or '')
        continue
    # yearbook / newspaper staff lines stored as field 'role' (e.g. 'head coach', 'coach', 'JV coach'); All-Star coaching is an honor, not team staff
    if f == 'role' and 'coach' in val.lower() and 'all-star' not in val.lower():
        lv = val.lower(); team = 'jv' if lv.startswith('jv') else 'varsity'
        X = seas(team, s); nm = re.sub(r'^Coach\s+', '', who)
        # yearbook spellings / surname-only captions -> the coach's full name used elsewhere (unconfirmed spelling kept in coach notes)
        nm = {'Jeff Deortch': 'Jeff Dortch', 'Kirsch': 'Jeremy Kirsch', 'Duffin': 'Tim Duffin'}.get(nm, nm)
        if 'head' in lv and 'assistant' not in lv:
            if not X['coaches']['head']: X['coaches']['head'] = nm
        elif 'assistant' in lv:
            if nm not in X['coaches']['assistants'] and nm != X['coaches']['head']: X['coaches']['assistants'].append(nm)
        else:
            st = X['coaches'].setdefault('staff', [])
            if nm not in st: st.append(nm)
        X['coaches'].setdefault('src', set()).add(r['source'] or '')
        continue
    if f in HONOR_LABEL:
        team = 'varsity'
        rr = seas('jv', s)['roster']
        if c and c in rr and c not in seas('varsity', s)['roster']: team = 'jv'
        if 'JV' in val or 'JV' in note: team = 'jv'
        lab = HONOR_LABEL[f] + (' — ' + val if f in ('club_award', 'club_award_honorable_mention', 'team_award', 'award', 'america_showcase_team_selection', 'achievement') and val else '')
        if f in ('captain',) and 'JV' in note: team = 'jv'
        seas(team, s)['honors'][lab].append([who, note, r['source']])
        continue
    if f in TEAM_NOTE_FIELDS or f in ('championship', 'playoff_champion', 'division_title', 'crossover tournament championship'):
        t = team_of_subject(r['subject'], f) or 'varsity'
        lab = f.replace('_', ' ').capitalize()
        seas(t, s)['notes'].append(['%s: %s' % (lab, val), note, r['source']]); continue
    if f in ('homepage_team_photo_caption', 'team_photo', 'club roster photograph', 'photo_roster_source', 'schedule_source'):
        seas('varsity', s)['notes'].append(['Photo/source note: %s' % val, note, r['source']]); continue
    # anything else (roles, grades, jersey observations, conflicts): keep as a source note under the player's team
    t = 'jv' if (c and c in seas('jv', s)['roster'] and c not in seas('varsity', s)['roster']) else 'varsity'
    seas(t, s)['notes'].append(['%s — %s: %s' % (who, f.replace('_', ' '), val), note, r['source']])

for r in ADD['honors']:
    seas(r['team'].lower(), r['season'])['honors'][r['honor']].append([r['player'], r.get('note', ''), ADD_SRC.get(r.get('source_id'), {}).get('url_or_location') or r.get('source_id', '')])
for r in ADD['notes']:
    seas(r['team'].lower(), r['season'])['notes'].append([r['note'], '', ADD_SRC.get(r.get('source_id'), {}).get('url_or_location') or r.get('source_id', '')])

DIV = {}
for r in V['divisional_history']:
    s = sk(int(r['season'])); t = TEAMS.get(r['level'], 'varsity'); DIV[(t, s)] = r
def parse_vals(v):
    try: return json.loads(v) if isinstance(v, str) else v
    except Exception: return []
for r in V['published_full_standings'] + V['published_league_standings']:
    s = sk(int(r['season'])); vals = parse_vals(r['values_json'])
    seas('varsity', s)['standings'].append({'table': '%s-%s' % (r['source'], r.get('table_index')), 'section': r.get('section') or '', 'row': vals, 'src': r['source']})
for r in V['dated_newspaper_standings']:
    s = sk(int(r['season']))
    seas('varsity', s)['notes'].append(['Standings as of %s (interim, not final): %s %s-%s-%s, %s pts, GF %s GA %s' % (r['as_of'], r['team'], r['wins'], r['losses'], r['ties'], r['points'], r['goals_for'], r['goals_against']), r['note'] or '', r['source']])
for r in ADD['standings']:
    seas(r['team'].lower(), r['season'])['notes'].append(['Standings (%s): %s' % (r.get('as_of') or 'final', r['text']), r.get('note', ''), ADD_SRC.get(r.get('source_id'), {}).get('url_or_location', '')])

COV = {(sk(int(r['season'])), TEAMS.get(r['level'], 'club')): r for r in V['integrated_coverage']}
PHOTOS = V['photo_index']
PREF = {p['photo_id'] for p in V['preferred_photo_index']}

# coaches from added club documents (program books, Coach Hawkins' papers)
ADD['coaches'] = read_add('coaches.csv')
for r in ADD['coaches']:
    co = seas(r['team'].lower(), r['season'])['coaches']; nm = r['name'].strip(); role = (r.get('role') or '').lower()
    if role.startswith('head'):
        if co['head'] and co['head'] != nm: co['notes'].append('%s: head coach per %s (also recorded: %s)' % (nm, r.get('source_id'), co['head']))
        co['head'] = co['head'] or nm
    elif nm != co['head'] and nm not in co['assistants']: co['assistants'].append(nm)
    if nm in co.get('staff', []): co['staff'].remove(nm)
    u = ADD_SRC.get(r.get('source_id'), {}).get('url_or_location') or ''
    co.setdefault('src', set()).add(u or r.get('source_id', ''))

# ---------------------------------------------------------------- write season files
def season_file(t, s):
    X = seas(t, s); base = BASESEASON.get((t, s))
    J = OrderedDict(team=t, season=s)
    J['source'] = (base['source'] + '; ' if base else '') + 'HBHC V29 historical reconstruction (stlhighschoolsports.com box scores and season stats, Highland News Leader, Highland High yearbooks, club archives)'
    J['photo'] = base.get('photo') if base else None
    co = X['coaches']
    if base and base.get('coaches'): J['coaches'] = base['coaches']
    elif co['head'] or co['assistants'] or co.get('staff'):
        st = [x for x in co.get('staff', []) if x != co['head'] and x not in co['assistants']]
        J['coaches'] = {'head': co['head'], 'assistants': co['assistants']}
        if st: J['coaches']['staff'] = st
        J['coaches']['src'] = sorted(x for x in co.get('src', []) if x)
    J['roster'] = [[e['jersey'], DISPLAY.get(c, c), 'G' if e['goalie'] else ''] for c, e in X['roster'].items()]
    if base:
        for f in ('pp', 'unk', 'champ'):
            if base.get(f): J[f] = base[f]
    games = []
    for g in X['games']:
        g2 = OrderedDict((k, v) for k, v in g.items() if k != 'key')
        g2['id'] = g['key']
        if g2.get('home') is None: g2.pop('home', None)
        if g2.get('notes'): g2['notes'] = list(OrderedDict.fromkeys(g2['notes']))
        games.append(g2)
    J['games'] = games
    if not any(g['hsk'] or g['hg'] for g in X['games']):
        J['nobox'] = True
        J['nbtxt'] = 'Scores from %s. Box scores and player stats aren\'t available for this season.' % ('the club\'s old TeamPages site' if base else 'the sources listed below')
    J['sum'] = summary(t, s)
    # a player with a goalie line and no skater points is listed as a goalie on the roster
    glrows = {r[0] for r in J['sum']['gl']}
    skpts = {r[0] for r in J['sum']['sk'] if (r[4] or 0) + (r[5] or 0) > 0}
    for r in J['roster']:
        if r[1] in glrows and r[1] not in skpts and r[2] != 'G' and not base:
            r[2] = 'G'
    cov = COV.get((s, t))
    ex = OrderedDict()
    notes = []
    if cov: notes.append(cov['coverage_note'] or '')
    pr = DEC['primary_records'].get('%s|%s' % (t, s))
    if pr:
        notes.append('Record: ' + (pr['primary'] or 'no reliable full-season record') + '. ' + pr['conflict'] + ' ' + pr['finding'])
        J['sum']['recnote'] = (pr['primary'] or 'Record incomplete') + ' · ' + pr['conflict']
        m = re.match(r'(\d+)-(\d+)(?:-(\d+))?', pr['primary'] or '')
        tm = J['sum']['team']
        if m:
            w, l, tt = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
            if (w, l, tt) != (tm.get('w'), tm.get('l'), tm.get('t') or 0):
                # the approved primary (published) record is the season record; documented games go in the note
                J['sum']['recnote'] += ' Documented games: %s-%s-%s, %s goals for, %s against.' % (tm.get('w'), tm.get('l'), tm.get('t'), tm.get('gf'), tm.get('ga'))
                J['sum']['team'] = {'w': w, 'l': l, 't': tt, 'gf': None, 'ga': None}
    # Partial records: never present a few documented games as a full-season record
    ng = len([g for g in J['games'] if g.get('r') != 'PPD']); nsc = len([g for g in J['games'] if g.get('r')])
    if nsc and (nsc < ng or ng < 12) and not (pr and pr.get('primary')):
        J['sum']['partial'] = 1
        why = ('%d of %d scheduled entries have a final score' % (nsc, ng)) if nsc < ng else ('only %d game%s documented' % (nsc, '' if nsc == 1 else 's'))
        rn = 'Documented games only (%s); the full-season record isn\'t on file.' % why
        J['sum']['recnote'] = rn + (' ' + J['sum']['recnote'] if J['sum'].get('recnote') else '')
    elif pr and not pr.get('primary') and nsc:
        J['sum']['partial'] = 1
    if not box_complete(t, s) and J['sum'].get('nostats') is None:
        notes.append('Player stats are documented minimums: box scores or published totals are missing for part of the season, so games played are left blank.')
    ex['notes'] = [n for n in notes if n]
    d = DIV.get((t, s))
    if d:
        ex['division'] = [d['division'], d['region'] or '', d['place'], d['verification']]
    hon = [[lab, [[w[0], w[1], w[2]] for w in L]] for lab, L in X['honors'].items()]
    if hon: ex['honors'] = hon
    if co['notes']: ex['coachnotes'] = co['notes']
    other = [t2 for t2 in ('varsity', 'jv') if t2 != t][0]
    swing = [DISPLAY[c] for c in X['roster'] if c in seas(other, s)['roster']]
    if swing: ex['swing'] = {'other': other, 'names': swing}
    club = [[DISPLAY.get(c, c), r['membership_status'], (r['evidence_types'] or [''])[0]] for c, r in seas('club', s)['club'] if c not in X['roster'] and c not in seas(other, s)['roster']]
    if club and t == 'varsity': ex['club'] = club
    oth = X['other'] + (seas('club', s)['other'] if t == 'varsity' else [])
    if oth: ex['other'] = oth
    if X['standings'] and t == 'varsity': ex['standings'] = X['standings']
    if X['notes']: ex['srcnotes'] = X['notes']
    arch = []
    for p in PHOTOS:
        if p['season'] != s.replace('-', '-20') and p['season'] != '%s-%s' % (s[:4], int(s[:4]) + 1): continue
        if p['photo_id'] in ('P060', 'P061', 'P062'): continue
        if t != 'varsity': continue
        arch.append([p['photo_id'], p['description'], p['event_date'] or p['publication_date'] or '', p['dating_precision'] or '', p['source'] or '', p['duplicate_status'] or '', p['rights'] or ''])
    if arch: ex['archive'] = arch
    ex['sources'] = sorted(X['sources'])
    J['extra'] = ex
    return J

# photos that go on the site (club originals)
PH = DEC['photos']['use_club_originals']
def apply_photos(J):
    for pid, u in PH.items():
        if u['team'] == J['team'] and u['season'] == J['season']:
            url = IMG + 'hbhc-hist-%s.jpg' % pid.lower()
            if u['use'] == 'champ': J['champ'] = {'img': url, 't': 'MVCHA JV North Tier 2 Champions', 'cap': u['caption']}
            elif u['use'] == 'team photo': J['photo'] = url
    # club-owned program book photos (history/additions/photos.csv), hosted in this repo under programs/<season>/photos/
    for r in ADD['photos']:
        if r['team'].lower() != J['team'] or r['season'] != J['season']: continue
        url = PAGES + 'programs/%s/photos/%s' % (r['season'], r['file'])
        if r['use'] == 'team': J['photo'] = url; J['photocap'] = r.get('caption', '')
        elif r['use'] == 'champ': J['champ'] = {'img': url, 't': r.get('title') or 'MVCHA Champions', 'cap': r.get('caption', '')}
        elif r['use'] == 'player':
            nm = DISPLAY.get(site_id(r['player']), r['player'])
            if any(x[1] == nm for x in J.get('roster', [])): J.setdefault('pp', OrderedDict())[nm] = url
            else: print('photo: %s not on the %s %s roster' % (nm, r['season'], r['team']))
    return J

os.makedirs(os.path.join(ROOT, 'seasons'), exist_ok=True)
INDEX = OrderedDict(hist={'varsity': OrderedDict(), 'jv': OrderedDict()})
written = []
for y in range(FIRST, LAST + 1):
    s = sk(y)
    for t in ('varsity', 'jv'):
        X = S.get((t, s))
        if not X or not (X['roster'] or X['games']):
            continue
        J = apply_photos(season_file(t, s))
        p = os.path.join(ROOT, 'seasons', '%s-%s.json' % (t, s))
        json.dump(J, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        written.append(p)
        INDEX['hist'][t][s] = J['sum']

# ---------------------------------------------------------------- career accounting against the workbook / old site totals
WB_SK, WB_GL = {}, {}
for r in csv.DictReader(open(os.path.join(H, 'sources/workbook_all_time_2025-02.csv'), encoding='utf-8')):
    if r['skater'] and r['goals'] not in ('', None) and r['skater'] not in ('Name',):
        try: WB_SK[r['skater'].strip()] = (float(r['goals']), float(r['assists'] or 0))
        except ValueError: pass
    if r['goalie'] and r['goalie'] not in ('Goalie',) and r['wins'] not in ('', None):
        try: WB_GL[r['goalie'].strip()] = (float(r['wins']), float(r['losses'] or 0), float(r['ties'] or 0))
        except ValueError: pass
over = DEC['career_corrections']['workbook_overridden']
def pre_sum(name, st):
    tot = [0, 0] if st == 'skater' else [0, 0, 0]
    pre_sum.found = False
    for s, Sm in INDEX['hist']['varsity'].items():
        rows = Sm['sk'] if st == 'skater' else Sm['gl']
        for r in rows:
            if r[0] != name: continue
            pre_sum.found = True
            if st == 'skater': tot[0] += r[4] or 0; tot[1] += r[5] or 0
            else: tot[0] += r[4] or 0; tot[1] += r[5] or 0; tot[2] += r[6] or 0
    return tot
ADJ_NEW = {'sk': {}, 'gl': {}}
acct = [['type', 'site_name', 'display_name', 'old_site_pre2015', 'reconciled_season_sum', 'carried_forward', 'status']]
for st, old in (('skater', BASE['adj']['sk']), ('goalie', BASE['adj']['gl'])):
    for nm, v in old.items():
        c = site_id(nm); disp = DISPLAY.get(c, nm); have = pre_sum(disp, st)
        if nm in over:
            keep = [0] * len(v); status = 'workbook overridden (approved): ' + over[nm]
        else:
            keep = [max(0, int(a) - int(b)) for a, b in zip(v, have)]
            status = 'fully accounted for in season lines' if not any(keep) else ('partly carried forward: seasons on file are incomplete' if any(have) else 'carried forward: no season lines on file')
        if not pre_sum.found and nm not in over:
            status = 'carried forward: no season lines on file'  # keep the player on the site even with an all-zero line
        if any(keep) or (not pre_sum.found and nm not in over): ADJ_NEW['sk' if st == 'skater' else 'gl'][disp] = keep
        acct.append([st, nm, disp, '-'.join(map(str, v)), '-'.join(map(str, have)), '-'.join(map(str, keep)), status])
INDEX['adj'] = ADJ_NEW

# ---------------------------------------------------------------- titles, playoffs/division column, photos labels
titles = {k: [list(t) for t in BASE['hx'][k]['titles']] for k in ('varsity', 'jv')}
for k, L in DEC['titles_added'].items():
    for t in L:
        if not any(x[0] == t[0] and x[1] == t[1] for x in titles[k]): titles[k].append(t[:3])
for k in titles: titles[k].sort(key=lambda x: x[0], reverse=True)
po = {'varsity': {}, 'jv': {}}
for (t, s), d in DIV.items():
    txt = '%s %s: %s%s' % (d['division'], d['region'] or '', {1: '1st', 2: '2nd', 3: '3rd'}.get(num(d['place']), '%sth' % num(d['place'])), ' (tie)' if num(d['tie_for_place']) else '')
    extra = []
    if num(d['playoff_champion']): extra.append('★ MVCHA playoff champions')
    if num(d['regular_season_champion']): extra.append('regular-season champions')
    po[t][s] = txt + (' · ' + ', '.join(extra) if extra else '')
po['varsity']['2001-02'] = po['varsity'].get('2001-02', '') + ' · ★ Crossover tournament champions'
po['varsity']['2007-08'] = (po['varsity'].get('2007-08', '') + ' · Lost first round to Alton Marquette (0–2)').strip(' ·')
po['jv']['2008-09'] = 'Division champions · Class 1A playoff runner-up (lost final 5–6 to Bethalto)'
po['jv']['2010-11'] = '★ MVCHA JV North Tier 2 champions'
po['jv']['2007-08'] = 'Tied for West division points (Bethalto won on goal differential); 4–0–1 playoff round robin'
INDEX['titles'] = titles
INDEX['po'] = po
phs = {}
for (t, s) in S:
    if t not in ('varsity', 'jv'): continue
    J = INDEX['hist'][t].get(s)
for pid, u in PH.items():
    if u['season'] < '2015-16': phs[u['season']] = 'Team photo' if u['use'] == 'team photo' else 'Championship photo'
for p in PHOTOS:
    s = p['season'][:5] + p['season'][-2:]
    if s < '2015-16' and s not in phs: phs[s] = 'Archive photos (links)'
INDEX['phs'] = phs
INDEX['srcnote'] = ('Sources: MVCHA league stats and scores (mvchahockey.org), regular season and playoffs; MVCHA History 1995–2015; HBHC Facebook posts for title names. '
                    '1998–99 to 2014–15: stlhighschoolsports.com box scores and season stats, the Highland News Leader, Highland High yearbooks and the club\'s old websites (HBHC V29 historical reconstruction).')
INDEX['disclaimer'] = ('Seasons before 2015–16 are rebuilt from surviving box scores, newspapers, yearbooks and club records. Their stats are documented minimums, not complete official totals: '
                       'a dash means the value isn\'t on file. Career totals and leaders include these seasons where records exist.')
INDEX['built'] = 'V29 + approved decisions 2026-12-19' + (' + %d added records' % sum(len(v) for v in ADD.values()) if any(ADD.values()) else '')
json.dump(INDEX, open(os.path.join(H, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

# ---------------------------------------------------------------- player registry + audits
seen_ids = set()
for (t, s), X in S.items():
    for c in X['roster']: seen_ids.add(c)
    for c, r in X['club']: seen_ids.add(c)
reg = []
for c in sorted(seen_ids | set(SITE_ONLY.values()), key=lambda c: DISPLAY.get(c, c).split()[-1] + DISPLAY.get(c, c)):
    seasons = sorted({'%s %s' % (s, t) for (t, s), X in S.items() if c in X['roster']} | {'%s club (level unknown)' % s for (t, s), X in S.items() if t == 'club' and any(x == c for x, _ in X['club'])})
    jer = sorted({X['roster'][c]['jersey'] for (t, s), X in S.items() if c in X['roster'] and X['roster'][c]['jersey']})
    p = PL.get(c, {})
    reg.append(OrderedDict(id=c, name=DISPLAY.get(c, c), alternates=sorted(ALTS[c] - {DISPLAY.get(c, c)}), identity_status=FLAGS.get(c, {}).get('spelling_status') or p.get('identity_status') or ('site only' if c.startswith('site-') else ''),
                           merged_from=[i for i, x in CANON.items() if x == c and i != c], numbers=jer, alternate_numbers=ROSTER_ALT.get(c, []), seasons=seasons,
                           graduation=p.get('graduation_year_candidates', ''), note=FLAGS.get(c, {}).get('merge_reason', '')))
json.dump(reg, open(os.path.join(H, 'players.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)

os.makedirs(os.path.join(H, 'audit'), exist_ok=True)
csv.writer(open(os.path.join(H, 'audit/career_accounting.csv'), 'w', newline='', encoding='utf-8')).writerows(acct)
w = csv.writer(open(os.path.join(H, 'audit/coverage.csv'), 'w', newline='', encoding='utf-8'))
w.writerow(['season', 'team', 'roster', 'games', 'scored_games', 'games_with_box', 'stat_rows', 'record', 'other_schedule_entries', 'v29_coverage_note'])
for y in range(FIRST, LAST + 1):
    s = sk(y)
    for t in ('varsity', 'jv'):
        X = S.get((t, s))
        if not X: continue
        Sm = INDEX['hist'][t].get(s, {}); tm = Sm.get('team', {})
        w.writerow([s, t, len(X['roster']), len(X['games']), sum(1 for g in X['games'] if g['r']), sum(1 for g in X['games'] if g['hsk'] or g['hg']),
                    sum(1 for r in Sm.get('sk', []) if r[4] is not None or r[5] is not None) + sum(1 for r in Sm.get('gl', []) if r[4] is not None),
                    '%s-%s-%s' % (tm.get('w'), tm.get('l'), tm.get('t')), len(X['other']), (COV.get((s, t)) or {}).get('coverage_note', '')])
w = csv.writer(open(os.path.join(H, 'audit/identity_decisions.csv'), 'w', newline='', encoding='utf-8'))
w.writerow(['display_name', 'merged_ids', 'alternates', 'spelling_status', 'reason'])
for m in DEC['merges']: w.writerow([m['name'], ' '.join(m['ids']), '; '.join(m['alternates']), m['spelling_status'], m['reason']])
for a, b, why in DEC['not_merged']: w.writerow(['%s / %s' % (a, b), '', '', 'kept separate', why])
w = csv.writer(open(os.path.join(H, 'audit/source_conflicts.csv'), 'w', newline='', encoding='utf-8'))
w.writerow(['kind', 'season', 'date', 'subject', 'field', 'value_shown', 'other_value', 'note', 'source'])
for r in V['statistical_correction_audit']: w.writerow(['correction review', r['season'], r['game_date'], r['player'], r['field'], r['preferred_value'], r['alternate_value'], r['decision'] + ': ' + r['reason'], r['source']])
for r in V['varsity_newspaper_conflicts_final']: w.writerow(['newspaper vs box score', r['season'], r['game_date'], r['name'], r['field'], r['stl_value'], r['newspaper_value'], r['comparison'], r['source']])
for r in V['player_graduation_conflicts']: w.writerow(['graduation year', r['season'], '', r['player_display_name'], 'graduation_year', '', r['year_raw'], r['resolution'], r['source']])
for k, v in DEC['primary_records'].items(): w.writerow(['team record', k.split('|')[1], '', k.split('|')[0], 'record', v['primary'], v['conflict'], v['finding'], ''])
for r in V['unidentified_roster_records']: w.writerow(['unidentified roster record', r['season'], '', r['name'], '', '', '', 'unresolved', r['source']])
for r in V['varsity_newspaper_unlinked_evidence']: w.writerow(['unlinked newspaper evidence', '', r['game_date'], r['opponent'], '', r['score'], '', r['reason'], r['source']])
w = csv.writer(open(os.path.join(H, 'audit/scope_conflicts.csv'), 'w', newline='', encoding='utf-8'))
w.writerow(['season', 'team', 'player', 'field', 'other_value', 'value_shown', 'note']); w.writerows(SCOPE)
print('wrote %d season files; index %d+%d seasons; %d players; carried-forward workbook totals: %d skaters, %d goalies' % (
    len(written), len(INDEX['hist']['varsity']), len(INDEX['hist']['jv']), len(reg), len(ADJ_NEW['sk']), len(ADJ_NEW['gl'])))

# sources & coverage for every season (all years), used by the season pages
import subprocess, sys
subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'build_provenance.py')], check=True)
