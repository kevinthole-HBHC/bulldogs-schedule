"""Read each team's win-loss-tie record from the GameSheet standings and write records.json.

The schedule bar (index.html) shows these records next to the teams in upcoming games.
Run by .github/workflows/records.yml a few times a day. If GameSheet can't be read, or the
numbers don't look right, nothing is written and the bar keeps the last good records.

NEW SEASON: change SEASON and the two team ids below. They are in the GameSheet address of
each Highland team page: gamesheetstats.com/seasons/<SEASON>/teams/<TEAM ID>/standings
"""
import json, os, re, sys, urllib.request

SEASON = "15701"  # MVCHA 2026-27
TEAMS = {"varsity": "547795", "jv": "547811"}
PATH = "records.json"
MIN_TEAMS = 8  # fewer than this means the page didn't load properly


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "HBHC schedule bar (highlandbulldogshockeyclub.com)"})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")


def team_key(title):
    """'Highland JV' -> 'highland', matching the names in logos.json."""
    return re.sub(r"\s+", " ", re.sub(r"\s+(jv|varsity)$", "", title.strip(), flags=re.I)).lower()


def parse(html):
    text = html.replace('\\"', '"')
    rows = re.findall(r'"stats":\{([^{}]*)\},"team":\{([^{}]*)\}', text)
    # The page belongs to Highland, and GameSheet stores the page's own team once under
    # "teamStandings"; its row in the table only points there.
    own = re.search(r'"teamStandings":\{.*?"stats":\{([^{}]*)\}', text, re.S)
    if own:
        rows.append((own.group(1), '"title":"Highland"'))
    out = {}
    for stats, team in rows:
        n = {k: int(v) for k, v in re.findall(r'"(GP|W|L|T|OTL|SOL)":(\d+)', stats)}
        title = re.search(r'"title":"([^"]+)"', team)
        if not title or not {"GP", "W", "L", "T"} <= n.keys():
            continue
        losses = n["L"]
        if n["W"] + losses + n["T"] != n["GP"]:  # overtime/shootout losses listed separately
            losses += n.get("OTL", 0) + n.get("SOL", 0)
        if n["W"] + losses + n["T"] != n["GP"]:
            raise ValueError(f"{title.group(1)}: record doesn't add up to games played ({n})")
        out[team_key(title.group(1))] = f'{n["W"]}-{losses}-{n["T"]}'
    if len(out) < MIN_TEAMS or "highland" not in out:
        raise ValueError(f"standings incomplete: found {len(out)} teams: {sorted(out)}")
    return dict(sorted(out.items()))


def main():
    records = {}
    for level, team_id in TEAMS.items():
        url = f"https://gamesheetstats.com/seasons/{SEASON}/teams/{team_id}/standings"
        try:
            records[level] = parse(fetch(url))
        except Exception as e:
            sys.exit(f"::error::Records not updated. {level}: {e}")
        print(level, records[level])
    data = {"source": "GameSheet standings (gamesheetstats.com). Written by scripts/update_records.py; don't edit by hand.", **records}
    new = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    old = open(PATH, encoding="utf-8").read() if os.path.exists(PATH) else ""
    if new == old:
        print("No changes.")
        return
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(new)
    print("records.json updated.")


if __name__ == "__main__":
    main()
