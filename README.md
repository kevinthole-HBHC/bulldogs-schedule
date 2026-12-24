# Highland Bulldogs game strip

`index.html` shows the game strip for Varsity and JV. `games.ics` is refreshed every hour
by `.github/workflows/update.yml`, which downloads each team's TeamSnap feed and keeps only games.

Feed links are stored as repository secrets: `TEAMSNAP_FEED_VARSITY` and `TEAMSNAP_FEED_JV`
(Settings > Secrets and variables > Actions). The links come from a personal TeamSnap account.
When the person who set this up leaves the club, the new webmaster should get their own team
calendar links in TeamSnap and replace both secrets. Nothing else needs to change.

Show one team only by adding `?team=varsity` or `?team=jv` to the page address.

To mark a game canceled or postponed, add a line to `scores.csv`: `2026-12-14,Varsity,postponed` (or `canceled`).
The strip then shows "Postponed" (or "Canceled") and skips it when picking the next game.

`index.html`, `calendar.html` and `print.html` load `games.js?v=...`. After editing `games.js`, change that
`v=` value in all three so browsers pick up the new copy right away instead of after their 10-minute cache.

## Print and Excel export (`history-tools.js`)

Adds the print and spreadsheet buttons on the site: player profiles on the HBHC History page
(Print profile, Print games, Export to Excel), each season page, the all-time stats pages, a
"Download Stats" section on the History home, and a download link on the /varsity and /jv Stats and Results tabs.

It is loaded by one line at the end of the header Custom HTML block in the TeamSnap site editor,
and reads its data from `window.HBHC`, which the main site script sets at the top of `mount()`.
It uses the same `seasons/*.json` files as the History page, so new games show up in every
printout and spreadsheet automatically. Spreadsheets are built in the visitor's browser with SheetJS.

## Team pages and HBHC History (`team-pages.js`, `seasons/`, `history/`)

`team-pages.js` is the main site script for /varsity, /jv, /hbhc-history and /hbhc-photos
(rosters, season pages, box scores, player profiles, leaderboards, all-time stats). It used to sit
inline in the header Custom HTML block in the TeamSnap site editor; that block now has one short
loader line that pulls the newest `team-pages.js` from this repo (refreshed every minute), the same
way `history-tools.js` is loaded. Edit `team-pages.js` here, not in TeamSnap.

On the History page it first reads `history/index.json` (season records and stat lines for
1998-99 to 2014-15, titles, division finishes, remaining all-time-sheet totals) and then the
`seasons/<team>-<season>.json` file for any season that is opened.

The 1998-99 to 2014-15 seasons are built from the V29 historical reconstruction by
`scripts/build_history.py`. Do not hand-edit those season files or `history/index.json`:
change the inputs and rerun the build (it takes about a second):

    python3 scripts/build_history.py
    python3 scripts/audit_history.py    # writes history/audit/post_import_audit.csv

Inputs: `history/sources/v29/` (the reconstruction), `history/baseline/` (what the site showed
before the import), `history/decisions.json` (approved identity merges, record choices, titles,
photo decisions) and `history/additions/*.csv` (new records, such as Coach Hawkins' MVCHA
secretary documents). `history/README.md` explains each file and how to add new records.
Seasons from 2015-16 on are not touched by the build.

Every season page, from 1998-99 to the current season, ends with the same **Sources & Coverage**
section: whether the season is an official league record (GameSheet from 2026-27, MVCHA 2015-16 to
2025-26) or reconstructed by HBHC, what is on file for roster, coaches, schedule and scores, box scores,
player stats and record, and every source document behind it. It comes from `history/provenance.json`,
built by `scripts/build_provenance.py` (run automatically by `build_history.py`). Every box score links
to its own source (MVCHA box score, GameSheet game sheet, STL box score, newspaper). MVCHA and GameSheet
data are shown exactly as the league recorded it; where a league box score contradicts itself, the game
carries a note instead of a correction.

A dash on the site means "not on file". Most pre-2015 sources list only players who scored, so
games played and penalty minutes are left blank instead of being undercounted, and a season whose
full record isn't known is labeled "Documented games" with an asterisk in the season table.

Newspaper and yearbook photos are kept out of this public repo until republication permission is
confirmed; their captions and source links are in the season files (`extra.archive`).

## Game recap score header and box score (`history-tools.js` + `recaps.csv`)

Recap posts get a score header under the date line and a box score (line score, goalies, Highland skaters)
above "Watch the Replay". Everything comes from `seasons/*.json` and `scores.csv`; nothing is typed into the post.

A new recap is matched to its game automatically when its first line is the game date
(for example "December 13, 2026 · R.P. Lumber Center") and its title says JV or Varsity.
For a post covering two games, or one that isn't found, add a line to `recaps.csv`:
post address, team, and the GameSheet game id(s).

### Goals video on a recap (`goals.csv`)
A recap can show a **Goals** section above the box score: one YouTube video with every HBHC goal, and a list of scorers with a
play button that jumps to each goal. Scorers, assists and times come from the season file. To add one:
1. Upload the goals video to the HBHC YouTube channel (public or unlisted, embedding allowed, not made for kids).
2. Add one line to `goals.csv`: the GameSheet game id, the YouTube link, and the time each HBHC goal starts in the video, in order and separated by spaces.
   For example `3143441,https://youtu.be/Dgia3NInn5c,0:12 0:25 0:38`. The game id is the number at the end of the game's GameSheet address.
The last two columns are optional: clock corrections (`3=12:42`) and a short note under the video. If the number of start times doesn't
match the number of HBHC goals, the video still shows without the list.

## Team logos (`logos.json`, `logos/`)

The strip shows each team's logo instead of the lettered circle. The logos are hosted here in `logos/`
(128px transparent PNGs, trimmed and centered so they sit on the strip's dark background without white boxes).
`logos/original/` keeps the files as downloaded from GameSheet; `scripts/make_logos.py` rebuilds `logos/`
from them (run it from the repo root). `logos.json` maps team (varsity / jv) and name to a logo file, plus the
short names TeamSnap uses (EAWR, FBWTL). A team with no entry, or a missing image, falls back to the lettered circle.
To add a team: save its logo in `logos/original/`, add a line for it in `make_logos.py`, rerun, and add it to `logos.json`.

## Watch Live button and menu links (`history-tools.js`)
- A white **Watch Live** button appears in the header on any day with an HBHC game in the TeamSnap feed, until 3 hours after the start. It links to the HBHC Facebook page. Games marked canceled/postponed in `scores.csv` don't show it. Nothing to update by hand. To preview it on a non-game day, add `?hbtestlive=1` to any page address.
- Team page tabs can be opened from a link: `/varsity#stats`, `/jv#standings`, `/varsity#roster`, `#results`, `#photos`. The site menu's Stats and Standings folders use these.

## Special games (`specials.csv`)
Senior Night, the Alumni Game, appreciation nights and so on get a gold star and their name on the schedule bar and calendar.
Add one line to `specials.csv`: `2027-01-07,Varsity,Senior Night,https://...` (date, team, name, optional link to its page or news post).
Leave the team blank for club events like the Alumni Game. A game can also have a free-admission note in `promos.csv`.

## Team records on the schedule bar (`records.json`)
Upcoming games show each team's win-loss-tie record. The **Update team records** job reads the GameSheet standings
three times a day (about 11 PM, 6 AM and noon) and saves them in `records.json`. Nothing to update by hand.
To refresh right away: **Actions** > **Update team records** > **Run workflow**. If GameSheet can't be read, the bar keeps the last good records.
At the start of a new season, change `SEASON` and the two team ids at the top of `scripts/update_records.py`.

## Instagram icon (`history-tools.js`)
The Instagram icon in the site's header and footer is added by the last section of `history-tools.js`, which holds the account address.

## Schedule not updating?
The schedule bar reads TeamSnap through the "Update game schedule" job, which checks every 15 minutes. GitHub doesn't guarantee scheduled runs and sometimes skips them for hours. If a TeamSnap change hasn't shown up, open the repo's **Actions** tab > **Update game schedule** > **Run workflow** > **Run workflow**. It finishes in about 10 seconds, and the site updates a minute or two later.

## After a game: the score/video form (no file editing)
1. Open the repo's **Actions** tab and click **Add game score or video** (left side).
2. Click **Run workflow**, then fill in the date, team, both scores, how it ended (regulation, OT, SO) and the YouTube link if you have it.
3. Click the green **Run workflow**. The site updates about 2 minutes later.

Run it again at any time to add a video later (leave the scores blank), fix a score, or mark a game **postponed** or **canceled** (add the news post link to point the game there). If a game wasn't videoed, put its recap post's address in the news link box: the schedule bar and calendar then link the game to the recap ("Read the recap ›") until a video is added. It saves one line in `scores.csv`, which drives the schedule bar, the calendar and the video on the game's recap post. Works from a phone browser or the GitHub mobile app.

## Program books (`programs/`)
Older program books live here as flipbooks: `programs/<season>/index.html` plus `programs/<season>/pages/page-01.jpg`, `page-02.jpg`, … (2000-01 and 2001-02 so far; 2025-26 and 2026-27 are on Netlify).
To add a season: copy one season's folder, replace the page images (keep the names page-01.jpg, page-02.jpg, …), then in its `index.html` change the season in the title and subtitle and list the pages in `const PAGES`. Then add the season to the switcher on the site's /program-book page and to `PB` in `history-tools.js`.
