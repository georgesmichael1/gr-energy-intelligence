"""Shared helpers for the Greece energy intelligence pipeline."""
import csv, json, os, time, urllib.request, urllib.error
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ATHENS = ZoneInfo("Europe/Athens")
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
API = "https://api.energy-charts.info"


def get_json(url, retries=3, timeout=60):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 gr-energy-intelligence"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"fetch failed after {retries} tries: {url}: {last}")


def read_csv(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(name, rows, fields):
    p = os.path.join(DATA, name)
    os.makedirs(DATA, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator=chr(10))
        w.writeheader()
        for r in rows:
            w.writerow(r)


def iso_utc(sec):
    return datetime.fromtimestamp(int(sec), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_athens():
    return datetime.now(ATHENS).date()
