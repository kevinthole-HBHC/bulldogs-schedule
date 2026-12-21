"""Add or update one game's line in scores.csv.

Run by the "Add game score or video" workflow (Actions tab > Add game score or video > Run workflow).
Inputs come from environment variables so the form fields are never pasted into a shell command.

  DATE      game date, like 2026-12-17 or 12/17/2026
  TEAM      Varsity or JV
  HIGHLAND  Highland's score (leave blank to keep the score already there)
  OPPONENT  opponent's score
  ENDING    regulation, OT, SO, postponed or canceled
  VIDEO     YouTube link (leave blank to keep the one already there)
  NEWS      news post link: for a postponed or canceled game, or the recap post for a game with no video
"""
import os, re, sys, datetime

PATH = "scores.csv"


def fail(msg):
    print("::error::" + msg)
    sys.exit(1)


def env(name):
    return (os.environ.get(name) or "").strip()


def parse_date(s):
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y"):
        try:
            return datetime.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    fail("Date '%s' isn't a date. Use the form 2026-12-17 or 12/17/2026." % s)


def main():
    date = parse_date(env("DATE"))
    team = env("TEAM")
    if team.lower() not in ("varsity", "jv"):
        fail("Team must be Varsity or JV.")
    team = "Varsity" if team.lower() == "varsity" else "JV"
    hs, os_ = env("HIGHLAND"), env("OPPONENT")
    ending = env("ENDING").lower() or "regulation"
    video, news = env("VIDEO"), env("NEWS")

    if (hs == "") != (os_ == ""):
        fail("Fill in both scores, or leave both blank to only add a video.")
    for v in (hs, os_):
        if v and not re.fullmatch(r"\d{1,2}", v):
            fail("Scores must be numbers, like 4.")
    if video and not re.match(r"^https://(www\.)?(youtu\.be/|youtube\.com/)", video):
        fail("The video link should be a YouTube link starting with https://youtu.be/ or https://www.youtube.com/.")
    if news and not news.startswith("https://"):
        fail("The news link should start with https://.")

    lines = open(PATH, encoding="utf-8").read().splitlines()
    idx, old = None, []
    for i, line in enumerate(lines):
        if line.startswith("#") or not line.strip():
            continue
        c = [x.strip() for x in line.split(",")]
        if len(c) >= 2 and c[0] == date and c[1].lower() == team.lower():
            idx, old = i, c
            break

    # what the line already says
    o_hs = o_os = o_note = o_video = o_status = o_news = ""
    if old:
        rest = old[2:]
        if rest and rest[0].lower() in ("canceled", "cancelled", "postponed", "ppd"):
            o_status = rest[0].lower()
            o_news = rest[1] if len(rest) > 1 else ""
        else:
            if len(rest) >= 2:
                o_hs, o_os = rest[0], rest[1]
            for x in rest[2:]:
                if x.upper() in ("OT", "SO"):
                    o_note = x.upper()
                elif re.match(r"^https?://(www\.|m\.)?(youtu\.be|youtube\.com)/", x):
                    o_video = x
                elif x.startswith("http"):
                    o_news = x

    if ending in ("postponed", "canceled", "cancelled"):
        status = "canceled" if ending.startswith("cancel") else "postponed"
        new = [date, team, status] + ([news or o_news] if (news or o_news) else [])
    else:
        hs, os_ = (hs, os_) if hs else (o_hs, o_os)
        if not hs and not (video or o_video or news or o_news):
            fail("Nothing to save: add the scores, a video link, or both.")
        if ending in ("ot", "so"):
            note = ending.upper()
        elif env("HIGHLAND"):
            note = ""  # new score that ended in regulation
        else:
            note = o_note  # only adding a video: keep what was there
        # a video with no score yet keeps the score columns empty so the line still reads correctly
        new = [date, team, hs, os_]
        if note:
            new.append(note)
        if video or o_video:
            new.append(video or o_video)
        elif news or o_news:
            new.append(news or o_news)  # no video: the schedule bar links the game to its recap post

    out = ",".join(new)
    if idx is None:
        # keep game lines in date order
        pos = len(lines)
        for i, line in enumerate(lines):
            if line and not line.startswith("#") and re.match(r"\d{4}-\d\d-\d\d", line) and line[:10] > date:
                pos = i
                break
        lines.insert(pos, out)
        print("Added: " + out)
    else:
        print("Was:   " + lines[idx])
        lines[idx] = out
        print("Now:   " + out)
    open(PATH, "w", encoding="utf-8").write("\n".join(lines) + "\n")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### Saved\n`%s`\n\nThe site updates in about 2 minutes.\n" % out)


if __name__ == "__main__":
    main()
