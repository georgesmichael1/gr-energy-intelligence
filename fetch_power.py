"""Greek hourly generation/load by type (MW) from the public power feed. Merged by timestamp.
Battery columns: battery_discharge_mw (generation), battery_charge_mw (consumption, shown positive)."""
from datetime import timedelta
from common import *

FILE = "gr_power_hourly.csv"
MAP = {
    "Solar": "solar_mw", "Wind onshore": "wind_mw", "Fossil gas": "gas_mw",
    "Fossil brown coal / lignite": "lignite_mw", "Hydro water reservoir": "hydro_mw",
    "Hydro pumped storage": "pumped_gen_mw", "Hydro pumped storage consumption": "pumped_cons_mw",
    "Battery": "battery_discharge_mw", "Battery Consumption": "battery_charge_mw",
    "Cross border electricity trading": "net_import_mw", "Load": "load_mw", "Residual load": "residual_load_mw",
}
FIELDS = ["ts_utc"] + list(MAP.values())


def main():
    old = {r["ts_utc"]: r for r in read_csv(FILE)}
    start = "2025-09-01" if not old else str(today_athens() - timedelta(days=10))
    end = str(today_athens() + timedelta(days=2))
    d = get_json(f"{API}/public_power?country=gr&start={start}&end={end}")
    ts = d["unix_seconds"]
    new = 0
    for pt in d["production_types"]:
        col = MAP.get(pt["name"])
        if not col:
            continue
        for t, v in zip(ts, pt["data"]):
            if v is None:
                continue
            if col == "battery_charge_mw" or col == "pumped_cons_mw":
                v = abs(v)
            k = iso_utc(t)
            r = old.setdefault(k, {"ts_utc": k})
            s = f"{v:.1f}"
            if r.get(col) != s:
                r[col] = s
                new += 1
    out = [{f: old[k].get(f, "") for f in FIELDS} for k in sorted(old)]
    write_csv(FILE, out, FIELDS)
    print(f"power: {len(out)} rows, {new} cell updates, last {out[-1]['ts_utc']}")


if __name__ == "__main__":
    main()
