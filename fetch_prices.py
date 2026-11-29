"""Greek day-ahead market price (EUR/MWh), 15-minute since Oct 2025 (hourly before).
Merges by timestamp into data/gr_dayahead_prices.csv. Missing values stay empty, never zero."""
import sys
from datetime import timedelta
from common import *

FILE = "gr_dayahead_prices.csv"
FIELDS = ["ts_utc", "price_eur_mwh"]


def main():
    rows = {r["ts_utc"]: r["price_eur_mwh"] for r in read_csv(FILE)}
    first_run = not rows
    start = "2025-09-01" if first_run else str(today_athens() - timedelta(days=10))
    end = str(today_athens() + timedelta(days=2))
    d = get_json(f"{API}/price?bzn=GR&start={start}&end={end}")
    n = 0
    for t, p in zip(d["unix_seconds"], d["price"]):
        if p is None:
            continue
        k = iso_utc(t)
        v = f"{p:.2f}"
        if rows.get(k) != v:
            rows[k] = v
            n += 1
    out = [{"ts_utc": k, "price_eur_mwh": rows[k]} for k in sorted(rows)]
    write_csv(FILE, out, FIELDS)
    print(f"prices: {len(out)} rows, {n} new/changed, last {out[-1]['ts_utc']}")


if __name__ == "__main__":
    main()
