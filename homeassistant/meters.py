"""Weekly meter readings for the dashboard, kept in meters.json next to this file.

  meters.py show
  meters.py add  <meter> <value> <YYYY-MM-DD>
  meters.py undo <meter>

Always prints one JSON object. Adding twice on one day replaces that day's reading.
"""
import datetime
import fcntl
import json
import os
import sys

METERS = ("electricity", "gas", "water", "garden")
STORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meters.json")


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
        out["count"] = sum(len(data[m]) for m in METERS)
        print(json.dumps(out))
        return
    with open(STORE + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        error = change(args)
    print(json.dumps({"ok": error is None, "error": error}))


if __name__ == "__main__":
    main(sys.argv[1:])
