"""Download each team's TeamSnap feed, keep only games, and write the calendar files.

Writes one file per team (varsity.ics, jv.ics) plus games.ics with every team.
These are the links families subscribe to from the Schedule page, so they only
ever contain games: practices and other team events stay inside TeamSnap.

Feed links come from repository secrets, so the private links never appear
in the public repository or website. Add or remove teams in TEAMS below.
"""
import os, re, sys, urllib.request

TEAMS = [
    # (label shown on the cards, name of the GitHub secret holding the feed link, file to write)
    ("Varsity", "TEAMSNAP_FEED_VARSITY", "varsity.ics"),
    ("JV", "TEAMSNAP_FEED_JV", "jv.ics"),
]
ALL_FILE = "games.ics"
CLUB = "Highland Bulldogs Hockey Club"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Bulldogs schedule updater)"})
    text = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    if "BEGIN:VCALENDAR" not in text:
        raise RuntimeError("TeamSnap did not return a calendar. First 200 chars:\n" + text[:200])
    return re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n"))  # unfold long lines


def write_calendar(path, name, games):
    # The name is what people see in their calendar app after subscribing;
    # the refresh hints ask calendar apps to check for changes every hour.
    out = ("BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Highland Bulldogs//Games//EN\n"
           "CALSCALE:GREGORIAN\nMETHOD:PUBLISH\n"
           f"X-WR-CALNAME:{name}\nX-WR-TIMEZONE:America/Chicago\n"
           "REFRESH-INTERVAL;VALUE=DURATION:PT1H\nX-PUBLISHED-TTL:PT1H\n")
    out += "\n".join(games) + ("\n" if games else "") + "END:VCALENDAR\n"
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(out)
    print(f"{len(games)} games written to {path}")


all_games, per_team, problems, used = [], [], [], 0
for label, secret, path in TEAMS:
    url = os.environ.get(secret, "").strip()
    if not url:
        print(f"{label}: secret {secret} not set, skipping")
        continue
    used += 1
    try:
        text = fetch(url)
    except Exception as e:
        problems.append(f"{label}: {e}")
        continue
    events = re.findall(r"BEGIN:VEVENT\n.*?END:VEVENT", text, re.S)
    games = [e for e in events if re.search(r"^SUMMARY[^:]*:.*\bgame\b", e, re.I | re.M)]
    games = [re.sub(r"\n?CATEGORIES[^\n]*", "", g).replace("\nEND:VEVENT", f"\nCATEGORIES:{label}\nEND:VEVENT")
             for g in games]
    print(f"{label}: {len(events)} events in feed, {len(games)} games kept")
    per_team.append((label, path, games))
    all_games += games

if not used:
    sys.exit("No team feed secrets are set.")
if problems:
    # keep the previous files rather than publishing a partial schedule
    sys.exit("Not updating the calendar files:\n" + "\n".join(problems))

for label, path, games in per_team:
    write_calendar(path, f"HBHC {label} Games", games)
write_calendar(ALL_FILE, "HBHC Games (Varsity + JV)", all_games)
