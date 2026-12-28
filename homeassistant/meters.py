"""Weekly meter readings for the dashboard, kept in meters.json next to this file.

  meters.py show
  meters.py add  <meter> <value> <YYYY-MM-DD>
  meters.py undo <meter>

Prices come from tariffs.json next to this file (kept out of the public repo):
  {"prices": {"<meter>": [["YYYY-MM-DD", EUR per unit], ...]}, "monthly": EUR of fixed fees}
Each price counts from its date until the next one. Without the file no costs are shown.
Always prints one JSON object. Adding twice on one day replaces that day's reading.
"""
import datetime
import fcntl
import json
import os
import sys

METERS = ("electricity", "night", "gas", "water", "garden")  # "electricity" is the day register
STORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meters.json")
TARIFFS = os.path.join(os.path.dirname(STORE), "tariffs.json")
MONTH = 365.25 / 12  # days


def load():
    try:
        with open(STORE) as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {}
    return {m: data.get(m, []) for m in METERS}


def save(data):
    tmp = STORE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, STORE)


def price_on(prices, day):
    """EUR per unit on that ISO day. Days before the first price use the first price."""
    now = prices[0][1]
    for start, price in prices:
        if start <= day:
            now = price
    return now


def rates():
    """The day and night electricity prices with their start dates, for the rate card."""
    try:
        with open(TARIFFS) as f:
            prices = json.load(f)["prices"]
        return {"day": prices["electricity"], "night": prices["night"]}
    except (FileNotFoundError, ValueError, KeyError):
        return {}


def costs(data, today):
    """Cost since the first reading, and what a week and a month cost at today's prices."""
    try:
        with open(TARIFFS) as f:
            tariffs = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    out, first, last = {}, None, None
    for m in METERS:
        rows, prices = data[m], tariffs["prices"].get(m)
        if len(rows) < 2 or not prices:
            continue
        total = 0
        for (d0, v0), (d1, v1) in zip(rows, rows[1:]):
            start = datetime.date.fromisoformat(d0)
            days = max(1, (datetime.date.fromisoformat(d1) - start).days)
            # Spread the use evenly over the days, so a price change in between is counted right
            for i in range(days):
                total += (v1 - v0) / days * price_on(prices, (start + datetime.timedelta(i)).isoformat())
        price = price_on(prices, today.isoformat())
        out[m] = {"week": round((v1 - v0) / days * 7 * price, 2), "total": round(total, 2), "price": price}
        first, last = min(first or rows[0][0], rows[0][0]), max(last or d1, d1)
    if out:
        span = (datetime.date.fromisoformat(last) - datetime.date.fromisoformat(first)).days
        fixed = tariffs.get("monthly", 0)
        out["all"] = {
            "month": round(sum(c["week"] for c in out.values()) / 7 * MONTH + fixed, 2),
            "total": round(sum(c["total"] for c in out.values()) + fixed * span / MONTH, 2),
            "since": first,
        }
    return out


def change(args):
    """Return an error message, or None when the change was saved."""
    if len(args) < 2 or args[1] not in METERS:
        return "Unknown meter."
    data = load()
    rows = data[args[1]]
    if args[0] == "undo" and len(args) == 2:
        if not rows:
            return "Nothing to undo."
        rows.pop()
    elif args[0] == "add" and len(args) == 4:
        try:
            value = round(float(args[2]), 3)
            day = datetime.date.fromisoformat(args[3]).isoformat()
        except ValueError:
            return "That is not a number."
        if not 0 <= value < 10_000_000:
            return "That number is not possible."
        if rows and rows[-1][0] == day:
            rows.pop()
        if rows and day < rows[-1][0]:
            return "There is already a newer reading."
        if rows and value < rows[-1][1]:
            return "Lower than the last reading (%g)." % rows[-1][1]
        rows.append([day, value])
    else:
        return "Bad request."
    save(data)
    return None


def main(args):
    if args == ["show"]:
        data = load()
        out = {m: data[m][-60:] for m in METERS}
        out["costs"] = costs(data, datetime.date.today())
        out["rates"] = rates()
        out["count"] = sum(len(data[m]) for m in METERS)
        print(json.dumps(out))
        return
    with open(STORE + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        error = change(args)
    print(json.dumps({"ok": error is None, "error": error}))


if __name__ == "__main__":
    main(sys.argv[1:])
