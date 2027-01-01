"""Record DraftKings best ball ADP once a day in adp.csv.

ADP comes from The Fantasy Fellowship: https://thefantasyfellowship.com/draftkings-adp/

- One page read per run. A new date column is added only when the numbers changed.
- The list left over from last season is kept in scripts/adp-last-season.csv and ignored.
  adp.csv starts once at least half of its top 150 players have moved by a pick or more.
- A missing, short or broken table stops the run with an error and leaves adp.csv alone.

Usage: python3 scripts/adp.py            (run from the top of the repository)
"""
import csv, os, re, sys, urllib.request
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

PAGE = os.environ.get("ADP_PAGE", "https://thefantasyfellowship.com/draftkings-adp/")
AGENT = "bestball-tracker (once a day; +https://austinbies2.github.io/Bestball/)"
OUT, LAST_SEASON = "adp.csv", "scripts/adp-last-season.csv"
MIN_PLAYERS = 100
HEAD = ["Player", "Position", "Team"]


class Tables(HTMLParser):
    """Collects every table as rows of cell text."""

    def __init__(self):
        super().__init__()
        self.tables, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in ("td", "th") and self.tables and self.tables[-1]:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.tables[-1][-1].append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None


def parse(html):
    """-> {(name, position): (team, adp)}"""
    t = Tables()
    t.feed(html)
    for table in t.tables:
        rows = [r for r in table if r]
        if not rows:
            continue
        head = [h.lower().strip(". ") for h in rows[0]]
        if not {"player", "pos", "adp", "team"} <= set(head):
            continue
        name, pos, adp, team = (head.index(h) for h in ("player", "pos", "adp", "team"))
        found = {}
        for r in rows[1:]:
            if len(r) < len(head):
                continue
            m = re.match(r"(QB|RB|WR|TE)\b", r[pos].upper())
            try:
                value = float(r[adp])
            except ValueError:
                continue
            if r[name] and m and 0 < value <= 500:
                found.setdefault((r[name].replace("\u2019", "'"), m[1]), (r[team].upper(), value))
        return found
    return {}


def load(path):
    """-> (dates, {(name, position): [team, {date: adp}]})"""
    if not os.path.exists(path):
        return [], {}
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    dates = rows[0][3:]
    return dates, {(r[0], r[1]): [r[2], {d: float(v) for d, v in zip(dates, r[3:]) if v}] for r in rows[1:]}


def save(path, dates, players):
    last = dates[-1]
    order = sorted(players.items(), key=lambda kv: (kv[1][1].get(last, 9999), kv[0]))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEAD + dates)
        for (name, pos), (team, v) in order:
            w.writerow([name, pos, team] + [f"{v[d]:g}" if d in v else "" for d in dates])


def column(players, date):
    return {k: v[1][date] for k, v in players.items() if date in v[1]}


def is_new_season(now, before):
    top = sorted(before, key=before.get)[:150]
    moved = sum(k not in now or abs(now[k] - before[k]) >= 1 for k in top)
    print(f"{moved} of last season's top {len(top)} have moved")
    return moved * 2 >= len(top)


def main():
    today = os.environ.get("ADP_DATE") or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    req = urllib.request.Request(PAGE, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        page = parse(r.read().decode("utf-8", "replace"))
    print(f"Read {len(page)} players")
    if len(page) < MIN_PLAYERS:
        sys.exit("Too few players: the page may have changed. Nothing was saved.")
    now = {k: adp for k, (_, adp) in page.items()}

    dates, players = load(OUT)
    if not dates:
        old_dates, old = load(LAST_SEASON)
        if not old_dates:
            save(LAST_SEASON, [today], {k: [t, {today: a}] for k, (t, a) in page.items()})
            return print("Saved this list as last season's. Waiting for it to change.")
        if not is_new_season(now, column(old, old_dates[-1])):
            return print("Still last season's list. Nothing to save.")
    else:
        latest = column(players, dates[-1])
        if now == latest:
            return print(f"No change since {dates[-1]}")
        if len(now) < len(latest) * 0.6:
            sys.exit(f"Only {len(now)} players, down from {len(latest)}. Nothing was saved.")

    if today not in dates:
        dates.append(today)
    for _, v in players.values():
        v.pop(today, None)  # a second run on one day replaces the first
    for k, (team, adp) in page.items():
        row = players.setdefault(k, [team, {}])
        row[0] = team or row[0]
        row[1][today] = adp
    save(OUT, dates, {k: v for k, v in players.items() if v[1]})
    print(f"Saved ADP for {today}")


if __name__ == "__main__":
    main()
