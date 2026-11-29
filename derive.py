"""Derive dashboard tables from the raw CSVs.
Outputs (all in data/):
  gr_daily_metrics.csv     one row per Athens day: price stats, 1/2/4h spreads, solar capture, battery fleet realised
  gr_hourly_profile.csv    average price and solar by hour of day per month
  gr_prices_local.csv / gr_power_local.csv   Athens-local tables read by the dashboard
  gr_status.json           run timestamp, data coverage and headline numbers for the dashboard
Spreads use hourly average prices. Top/bottom N = mean of the N highest / lowest hours of the day.
A 'full' day has 24 hourly values; partial days are kept but flagged."""
import json
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from common import *


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def local(ts_utc):
    return datetime.strptime(ts_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(ATHENS)


def hourly_prices(rows):
    """Average 15-minute (or hourly) prices to Athens-local hours -> {(date, hour): mean}."""
    acc = defaultdict(list)
    for r in rows:
        p = f(r["price_eur_mwh"])
        if p is None:
            continue
        t = local(r["ts_utc"])
        acc[(t.date(), t.hour)].append(p)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def topn(vals, n, rev=True):
    s = sorted(vals, reverse=rev)[:n]
    return sum(s) / len(s)


def main():
    pr = read_csv("gr_dayahead_prices.csv")
    pw = read_csv("gr_power_hourly.csv")
    hp = hourly_prices(pr)
    days = defaultdict(dict)
    for (d, h), p in hp.items():
        days[d][h] = p
    power = defaultdict(dict)
    for r in pw:
        t = local(r["ts_utc"])
        power[t.date()][t.hour] = r
    out = []
    for d in sorted(days):
        hrs = days[d]
        vals = list(hrs.values())
        n = len(vals)
        if n < 12:
            continue
        row = {"date": d.isoformat(), "hours_with_price": n, "full_day": int(n >= 23)}
        row["avg_price"] = round(sum(vals) / n, 2)
        row["min_price"] = round(min(vals), 2)
        row["max_price"] = round(max(vals), 2)
        row["neg_hours"] = sum(1 for v in vals if v < 0)
        row["zero_or_below_hours"] = sum(1 for v in vals if v <= 0)
        for k in (1, 2, 3, 4):
            if n >= 2 * k:
                row[f"top{k}"] = round(topn(vals, k), 2)
                row[f"bottom{k}"] = round(topn(vals, k, False), 2)
                row[f"spread_{k}h"] = round(row[f"top{k}"] - row[f"bottom{k}"], 2)
        mid = [hrs[h] for h in range(11, 15) if h in hrs]
        eve = [hrs[h] for h in range(18, 22) if h in hrs]
        row["midday_avg_11_15"] = round(sum(mid) / len(mid), 2) if mid else ""
        row["evening_avg_18_22"] = round(sum(eve) / len(eve), 2) if eve else ""
        # solar capture
        pws = power.get(d, {})
        num = den = 0.0
        sol_mwh = 0.0
        for h, r in pws.items():
            s = f(r.get("solar_mw"))
            if s is None or h not in hrs:
                continue
            num += s * hrs[h]
            den += s
            sol_mwh += s
        row['power_hours'] = len(pws)
        if den > 0 and len(pws) >= 23:
            row["solar_capture_price"] = round(num / den, 2)
            row["solar_capture_rate_pct"] = round(100 * (num / den) / (sum(vals) / n), 1) if sum(vals) > 0 else ""
            row["solar_gwh"] = round(sol_mwh / 1000, 2)
        # battery fleet realised (national, public feed)
        dis = chg = dis_rev = chg_cost = 0.0
        have = 0
        for h, r in pws.items():
            if h not in hrs:
                continue
            bd, bc = f(r.get("battery_discharge_mw")), f(r.get("battery_charge_mw"))
            if bd is None and bc is None:
                continue
            have += 1
            bd, bc = bd or 0.0, bc or 0.0
            dis += bd; dis_rev += bd * hrs[h]
            chg += bc; chg_cost += bc * hrs[h]
        if have >= 23 and (dis > 0 or chg > 0):
            row["batt_discharge_mwh"] = round(dis, 0)
            row["batt_charge_mwh"] = round(chg, 0)
            if dis > 0:
                row["batt_avg_sell_price"] = round(dis_rev / dis, 2)
            if chg > 0:
                row["batt_avg_buy_price"] = round(chg_cost / chg, 2)
            if dis > 0 and chg > 0:
                row["batt_realised_spread"] = round(dis_rev / dis - chg_cost / chg, 2)
                row["batt_net_energy_revenue_eur"] = round(dis_rev - chg_cost, 0)
        loads = [f(r.get("load_mw")) for r in pws.values() if f(r.get("load_mw")) is not None]
        row["avg_load_mw"] = round(sum(loads) / len(loads), 0) if loads else ""
        wind = [f(r.get("wind_mw")) for r in pws.values() if f(r.get("wind_mw")) is not None]
        row["wind_gwh"] = round(sum(wind) / 1000, 2) if wind else ""
        out.append(row)
    fields = ["date", "hours_with_price", "full_day", "avg_price", "min_price", "max_price", "neg_hours", "zero_or_below_hours",
              "top1", "bottom1", "spread_1h", "top2", "bottom2", "spread_2h", "top3", "bottom3", "spread_3h", "top4", "bottom4", "spread_4h",
              "midday_avg_11_15", "evening_avg_18_22", "power_hours", "solar_capture_price", "solar_capture_rate_pct", "solar_gwh", "wind_gwh", "avg_load_mw",
              "batt_discharge_mwh", "batt_charge_mwh", "batt_avg_sell_price", "batt_avg_buy_price", "batt_realised_spread", "batt_net_energy_revenue_eur"]
    write_csv("gr_daily_metrics.csv", out, fields)

    # hour-of-day profile per month (full days only)
    prof = defaultdict(lambda: defaultdict(list))
    solp = defaultdict(lambda: defaultdict(list))
    fulldays = {r["date"] for r in out if r["full_day"]}
    for d, hrs in days.items():
        if d.isoformat() not in fulldays:
            continue
        m = d.strftime("%Y-%m")
        for h, p in hrs.items():
            prof[m][h].append(p)
        for h, r in power.get(d, {}).items():
            s = f(r.get("solar_mw"))
            if s is not None:
                solp[m][h].append(s)
    rows = []
    for m in sorted(prof):
        for h in range(24):
            v = prof[m].get(h, [])
            s = solp[m].get(h, [])
            rows.append({"month": m, "hour": h, "avg_price": round(sum(v) / len(v), 2) if v else "",
                         "avg_solar_mw": round(sum(s) / len(s), 0) if s else ""})
    write_csv("gr_hourly_profile.csv", rows, ["month", "hour", "avg_price", "avg_solar_mw"])

    # local-time tables for the dashboard
    loc = []
    for r in pr:
        t = local(r["ts_utc"])
        loc.append({"date": t.strftime("%Y-%m-%d"), "hhmm": t.strftime("%H:%M"), "price": r["price_eur_mwh"]})
    write_csv("gr_prices_local.csv", loc, ["date", "hhmm", "price"])
    cols = ["solar_mw", "wind_mw", "gas_mw", "lignite_mw", "hydro_mw", "pumped_gen_mw", "pumped_cons_mw",
            "battery_discharge_mw", "battery_charge_mw", "net_import_mw", "load_mw"]
    ploc = []
    for r in pw:
        t = local(r["ts_utc"])
        row = {"date": t.strftime("%Y-%m-%d"), "hour": t.hour}
        for c in cols:
            row[c] = r.get(c, "")
        ploc.append(row)
    write_csv("gr_power_local.csv", ploc, ["date", "hour"] + cols)

    last = pr[-1]["ts_utc"] if pr else ""
    full = [r for r in out if r["full_day"]]
    status = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "price_last_ts_local": local(last).strftime("%Y-%m-%d %H:%M") if last else "",
        "power_last_ts_local": local(pw[-1]["ts_utc"]).strftime("%Y-%m-%d %H:%M") if pw else "",
        "first_day": out[0]["date"] if out else "",
        "last_full_day": full[-1]["date"] if full else "",
        "days": len(out),
        "price_rows": len(pr),
    }
    json.dump(status, open(os.path.join(DATA, "gr_status.json"), "w"), indent=1)
    print("derive:", status)


if __name__ == "__main__":
    main()
