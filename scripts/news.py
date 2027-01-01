"""Add new items from RotoWire's NFL news feed to news.json.

The feed only holds its 5 newest items, so each run adds what is new and keeps 30 days.
Usage: python3 scripts/news.py news.json
"""
import json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

FEED = os.environ.get("NEWS_FEED", "https://www.rotowire.com/rss/news.php?sport=NFL")
KEEP_DAYS, KEEP_ITEMS = 30, 1000
ZONES = {"PST": -8, "PDT": -7, "MST": -7, "MDT": -6, "CST": -6, "CDT": -5, "EST": -5, "EDT": -4, "UTC": 0, "GMT": 0}


def when(text):
    """'Fri, 01 Jan 2027 2:15:00 PM PST' -> '2027-01-01T22:15:00Z'"""
    stamp, zone = text.strip().rsplit(" ", 1)
    local = datetime.strptime(stamp, "%a, %d %b %Y %I:%M:%S %p")
    return (local - timedelta(hours=ZONES[zone])).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def read_feed():
    req = urllib.request.Request(FEED, headers={"User-Agent": "bestball-tracker (personal site)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    for item in root.iter("item"):
        get = lambda tag: clean(item.findtext(tag))
        name, _, head = get("title").partition(": ")
        try:
            time = when(get("pubDate"))
        except (KeyError, ValueError) as e:
            print("Skipped an item with an unreadable date:", get("pubDate"), e)
            continue
        if get("guid") and name and head:
            yield {
                "id": get("guid"), "time": time, "name": name, "head": head,
                "text": re.sub(r"\s*Visit RotoWire\.com for more analysis.*$", "", get("description")),
                "url": re.sub(r"(?<!:)//+", "/", get("link")),
            }


def main(path):
    old = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f)["items"]
    items = {i["id"]: i for i in old}
    before = len(items)
    for i in read_feed():
        items[i["id"]] = i  # an edited item replaces the earlier one
    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    kept = sorted((i for i in items.values() if i["time"] >= cutoff), key=lambda i: (i["time"], i["id"]), reverse=True)[:KEEP_ITEMS]
    print(f"{len(items) - before} new, {len(kept)} kept")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"source": "RotoWire", "items": kept}, f, ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main(sys.argv[1])
