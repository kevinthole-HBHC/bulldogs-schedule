# Highland Bulldogs game strip

`index.html` shows the game strip for Varsity and JV. `games.ics` is refreshed every hour
by `.github/workflows/update.yml`, which downloads each team's TeamSnap feed and keeps only games.

Feed links are stored as repository secrets: `TEAMSNAP_FEED_VARSITY` and `TEAMSNAP_FEED_JV`
(Settings > Secrets and variables > Actions). The links come from a personal TeamSnap account.
When the person who set this up leaves the club, the new webmaster should get their own team
calendar links in TeamSnap and replace both secrets. Nothing else needs to change.

Show one team only by adding `?team=varsity` or `?team=jv` to the page address.

## Print and Excel export (`history-tools.js`)

Adds the print and spreadsheet buttons on the site: player profiles on the HBHC History page
(Print profile, Print games, Export to Excel), each season page, the all-time stats pages, a
"Download Stats" section on the History home, and a download link on the /varsity and /jv Stats and Results tabs.

It is loaded by one line at the end of the header Custom HTML block in the TeamSnap site editor,
and reads its data from `window.HBHC`, which the main site script sets at the top of `mount()`.
It uses the same `seasons/*.json` files as the History page, so new games show up in every
printout and spreadsheet automatically. Spreadsheets are built in the visitor's browser with SheetJS.
