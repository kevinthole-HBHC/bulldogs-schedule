# HBHC historical database (1998–99 to 2014–15)

The History page's seasons before 2015–16 are built from this folder by `scripts/build_history.py`.
Nothing here needs to change for the current season or for 2015–16 onward.

## How it fits together

| Path | What it is | Edit it? |
| --- | --- | --- |
| `sources/v29/website_import.json.gz` | The V29 reconstructed database (Dec 2026): every roster, game, box score, season stat, honor, standing and source citation | Never. Replace only with a newer full reconstruction |
| `sources/v29/Website_Integration.txt` | V29's import rules | No |
| `sources/workbook_all_time_2025-02.csv` | The club's all-time stat sheet (revised Feb 2025), used as a reference | No |
| `baseline/` | What the site showed before the V29 import (2013–15 season files, old career list). The build reads it so nothing that was on the site gets lost | Never |
| `decisions.json` | Approved decisions: player merges and spellings, corrections, primary records, added titles, photos | Yes, when a new decision is approved |
| `additions/*.csv` | New evidence found after V29 (start here for Coach Hawkins' MVCHA papers) | Yes |
| `index.json`, `players.json`, `audit/*.csv`, `../seasons/*-1998-99.json` … `*-2014-15.json` | Built output | No. Rerun the build |

## Adding newly found records (for example, the MVCHA secretary papers)

1. Add one line per document to `additions/sources.csv` with a short `source_id` (for example `hawkins-001`), a title, date and where the original is kept.
2. Add what the document shows, one fact per row, citing that `source_id`:
   - `rosters.csv` — a player on a team in a season (number and position if shown)
   - `coaches.csv` — a coach on a team in a season (`role` = head or assistant). The 2000–01 and 2001–02 program books are entered this way
   - `games.csv` — a game or a score (use the existing `game_key` from the season file to add detail to a known game). For a known game it fills a missing score, time, rink or date, sets `type` (R or P) and `home` (Y or N), and notes any score or time that differs instead of changing it
   - `photos.csv` — club-owned photos hosted in this repo under `programs/<season>/photos/`: `use` = team (team photo, with caption), champ, or player (`player` must be on that season's roster). The program book team photos and 2001–02 player photos are entered this way
   - `player_season_stats.csv` — season totals. They fill blanks by default. Put `yes` in `supersedes` only when the new document is the better source, and note why. Every replaced or kept value is listed in `audit/scope_conflicts.csv`. `pim` and `gwg` are shown when given. The 2000–01 and 2001–02 program book totals replace the partial STL totals this way
   - `player_game_stats.csv`, `honors.csv`, `standings.csv`, `notes.csv` — as named
   - `players.csv` — only for a brand-new player, or extra spellings of a known one
3. Run `python3 scripts/build_history.py` from the repo root and commit the changed files.
4. Run `python3 scripts/audit_history.py` and check `audit/post_import_audit.csv` (every finding, by severity), `audit/career_accounting.csv` and `audit/coverage.csv` for anything that moved unexpectedly. Pass the folder of an old-site export (HIST.json, ADJ.json) as an argument to also check that no player's career went down.

Player names are matched through the spellings in `players.json` (`alternates`), so an old spelling still lands on the right player.
If a record conflicts with an existing value, don't overwrite it. Add it, note the conflict, and record the decision in `decisions.json`.

## Rules the build follows
- A missing value is shown as a dash, never as 0. Pre-2015 stats are documented minimums, not certified totals.
- Published season totals take precedence; box-score and newspaper evidence fills seasons and fields with no published value. They are never added together, and a game reported twice is counted once.
- A player can be on the varsity and JV rosters in the same season under one identity. Stats stay separate.
- Players whose old site totals aren't covered by season lines keep those totals as "Other pre-2015 (all-time sheet)" (see `audit/career_accounting.csv`).
- Yearbook and newspaper photos stay out of this public repository until republication permission is obtained; their captions and source links are listed on each season page.
- Games played is shown only for seasons whose box scores list full lineups; most old box scores and recaps list only scorers, so GP would really be "games with a point".
- A season whose full record isn't known shows "Documented games" instead of "Record", with an asterisk in the season table. Where an approved published record exists (`decisions.json` > `primary_records`), it is the season record and the documented games are given in the note.
