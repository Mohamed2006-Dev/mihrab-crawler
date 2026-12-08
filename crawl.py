"""Updates months.json: for each country, the announced start of the coming Hijri month.

Runs every few hours (GitHub Actions); outside the month's turn (Umm al-Qura day 27 to day 3 of the next month)
it does nothing. For each country it reads its official sources (sources.json), keeps a start only when the
sources that speak agree, and records the evidence (url and the sentence) next to it. A country that follows
another's announcement copies it. Nothing is written for a country whose sources say nothing: the app then
stays on Umm al-Qura.

  python crawl.py            # the real run
  python crawl.py --today 2027-02-07 --dry
"""
import argparse
import html
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import announce
import ummalqura

ROOT = Path(__file__).parent
KEEP_MONTHS = 24


def fetch_raw(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "mihrab-hijri/1.0 (+moon sighting announcements)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        charset = r.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace")


def to_text(text: str) -> str:
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", "\n", text)
    return html.unescape(text)


def fetch(url: str) -> str:
    return to_text(fetch_raw(url))


def published(raw: str) -> date | None:
    m = re.search(r'"datePublished"\s*(?:content=|:)\s*"(\d{4}-\d{2}-\d{2})', raw) or re.search(
        r'article:published_time"\s+content="(\d{4}-\d{2}-\d{2})', raw)
    return date.fromisoformat(m.group(1)) if m else None


def pages(src, today: date):
    """The texts to read for one source: the page itself, or the newest announcements linked from a listing
    (a source {"list", "link", "base", "take"}). A page with a publication date older than 5 days is skipped:
    last year's announcement of the same month must not count."""
    if isinstance(src, str):
        yield src, fetch(src)
        return
    raw = fetch_raw(src["list"])
    links = sorted(set(re.findall(src["link"], raw)), key=lambda l: [int(n) for n in re.findall(r"\d+", l)], reverse=True)
    for link in links[: src.get("take", 12)]:
        url = src.get("base", "") + link
        try:
            raw = fetch_raw(url)
        except Exception as e:
            print(f"! {url}: {e}", file=sys.stderr)
            continue
        p = published(raw)
        if p is not None and (today - p).days > 5:
            continue
        text = to_text(raw)
        if "هلال" in text:
            yield url, text


def target(today: date) -> tuple[int, int] | None:
    """The month whose start is being decided: from Umm al-Qura's day 27 until day 3 of the new month."""
    y, m = ummalqura.month_of(today)
    day = (today - ummalqura.start(y, m)).days + 1
    if day <= 3:
        return y, m
    if day >= 27:
        i = y * 12 + m
        return i // 12, i % 12 + 1
    return None


def sentence(text: str, d: date) -> str:
    for line in re.split(r"[\n.؛]", text):
        if any(w in line for w in announce.WEEKDAYS) and any(n in line for ns in announce.MONTHS.values() for n in ns):
            return re.sub(r"\s+", " ", line).strip()[:240]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
    t = target(today)
    if t is None:
        print("not the month's turn")
        return 0
    year, month = t
    key = f"{year}-{month:02d}"
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    out_path = ROOT / "months.json"
    data = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"countries": {}, "evidence": {}}
    changed = False

    decided: dict[str, tuple[date, list]] = {}
    for country, entry in sources["countries"].items():
        if not entry.get("verified"):
            continue
        votes: dict[date, list] = {}
        for src in entry.get("sources", []):
            try:
                for url, text in pages(src, today):
                    if d := announce.read(text, year, month):
                        votes.setdefault(d, []).append({"url": url, "quote": sentence(text, d)})
            except Exception as e:  # a failing site is reported, never guessed
                print(f"! {country} {src}: {e}", file=sys.stderr)
        if len(votes) == 1:
            decided[country] = next(iter(votes.items()))
        elif len(votes) > 1:
            print(f"! {country} {key}: sources disagree {sorted(votes)}", file=sys.stderr)
    for country, leader in sources.get("follows", {}).items():
        if country not in decided and leader in decided:
            d, ev = decided[leader]
            decided[country] = (d, [{"follows": leader}, *ev])

    for country, (d, ev) in decided.items():
        months = data["countries"].setdefault(country, {})
        if months.get(key) != d.isoformat():
            months[key] = d.isoformat()
            data["evidence"].setdefault(country, {})[key] = ev
            changed = True
            print(f"{country} {key} = {d}")
        for k in sorted(months)[:-KEEP_MONTHS]:
            months.pop(k)
            data["evidence"].get(country, {}).pop(k, None)

    if changed and not args.dry:
        data["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
