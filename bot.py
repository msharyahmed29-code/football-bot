import os, json, html, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, timedelta

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL = os.environ["TELEGRAM_CHANNEL"]
FD_KEY = os.environ.get("FOOTBALL_DATA_KEY", "")

FEEDS = [
    "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "https://www.skysports.com/rss/12040",
    "https://www.espn.com/espn/rss/soccer/news",
]
COMPETITIONS = "PL,PD,SA,BL1,FL1,CL"
MAX_NEWS_PER_RUN = 5
STATE_FILE = "seen.json"


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f), False
    except FileNotFoundError:
        return {"news": [], "matches": []}, True


def save_state(s):
    s["news"] = s["news"][-1000:]
    s["matches"] = s["matches"][-1000:]
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False)


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def send(text):
    data = urllib.parse.urlencode({
        "chat_id": CHANNEL, "text": text, "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=30)


def fetch_news():
    items = []
    for url in FEEDS:
        try:
            root = ET.fromstring(get(url))
        except Exception as e:
            print("feed error", url, e)
            continue
        for it in root.iter("item"):
            link = (it.findtext("link") or "").strip()
            title = (it.findtext("title") or "").strip()
            if link and title:
                items.append((link, title))
    return items


def fetch_results():
    if not FD_KEY:
        return []
    today = date.today()
    q = urllib.parse.urlencode({
        "dateFrom": (today - timedelta(days=1)).isoformat(),
        "dateTo": today.isoformat(),
        "competitions": COMPETITIONS,
        "status": "FINISHED",
    })
    try:
        data = json.loads(get(f"https://api.football-data.org/v4/matches?{q}", {"X-Auth-Token": FD_KEY}))
    except Exception as e:
        print("results error", e)
        return []
    return data.get("matches", [])


def main():
    state, first_run = load_state()
    seen_news, seen_matches = set(state["news"]), set(state["matches"])

    new_items = [(l, t) for l, t in fetch_news() if l not in seen_news]
    for link, title in new_items:
        state["news"].append(link)
    if not first_run:
        for link, title in new_items[:MAX_NEWS_PER_RUN]:
            send(f"⚽ <b>{html.escape(title)}</b>\n\n🔗 <a href=\"{html.escape(link)}\">المصدر</a>")

    for m in fetch_results():
        mid = str(m["id"])
        if mid in seen_matches:
            continue
        state["matches"].append(mid)
        if first_run:
            continue
        ft = m["score"]["fullTime"]
        send(
            f"🏁 <b>نهاية المباراة</b>\n"
            f"🏆 {html.escape(m['competition']['name'])}\n\n"
            f"{html.escape(m['homeTeam']['name'])}  <b>{ft['home']} - {ft['away']}</b>  "
            f"{html.escape(m['awayTeam']['name'])}"
        )

    save_state(state)


if __name__ == "__main__":
    main()
