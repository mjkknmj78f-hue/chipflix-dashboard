"""The HTML of the mini dashboard: same content and colours as ios-dashboard.html, without scripts.

HTML 4 tables and pure ASCII output, because that is what browsers from 2002 get right.
"""
import datetime
import re

WEATHER = "weather.forecast_home"
HOOVER = "vacuum.hallway_eufy_omni_c20"
HOOVER_S = "sensor.hallway_eufy_omni_c20_"
HOOVER_FIND = "switch.hallway_eufy_omni_c20_find_robot"
DOOR_PIC = "image.doorbell_last_screen"
DOOR_LIVE = "camera.doorbell_live"
RING = "event.doorbell_doorbell"
DETECTED = "event.doorbell_detection"
METER_SENSOR = "sensor.meter_readings"
METERS = {
    "electricity": ("Electricity day", "日電", "kWh", "#FFDD8C"),
    "night": ("Electricity night", "夜電", "kWh", "#D2C4F2"),
    "gas": ("Gas", "煤氣", "m³", "#FFC6C1"),
    "water": ("House water", "屋企水", "m³", "#B7D8F5"),
    "garden": ("Garden water", "花園水", "m³", "#BFE3C6"),
}
READ_EVERY = 7  # days between meter readings
PACKS = 6

NAVY, GOOD, BAD = "#2E2A50", "#8FD3A0", "#FF9DB0"
GREEN, GOLD, SKY, PINK, LILAC, CREAM = "#BFE3C6", "#FFDD8C", "#B7D8F5", "#F6C0DC", "#D2C4F2", "#FFFDF4"

COND_CN = {"sunny": "晴", "clear-night": "晴夜", "partlycloudy": "多雲間晴", "cloudy": "多雲", "rainy": "有雨", "pouring": "大雨", "snowy": "下雪",
           "snowy-rainy": "雨夾雪", "lightning": "雷電", "lightning-rainy": "雷雨", "windy": "大風", "windy-variant": "大風", "fog": "有霧", "hail": "冰雹"}
COND_EN = {"clear-night": "clear", "partlycloudy": "partly cloudy", "snowy-rainy": "sleet", "lightning": "thunder",
           "lightning-rainy": "thunderstorm", "windy-variant": "windy"}
SEEN = {"person": "Someone at the door", "package": "Package", "pet": "A pet", "vehicle": "A car", "motion": "Movement"}
HOOVER_SAYS = {"cleaning": ("Cleaning", "打掃中"), "docked": ("Resting at home", "休息中"), "returning": ("Going home", "回家中"),
               "paused": ("Paused", "暫停"), "idle": ("Waiting", "等待中"), "error": ("Needs help!", "需要幫忙")}

# Same choices as the iPad page
DEVICE_DOMAINS = {"light", "switch", "input_boolean", "fan", "cover", "lock", "scene"}
HIDE = re.compile(r"^\w+\.(doorbell|robovac|hallway_eufy_omni_c20|eufy_omni_c20)_|^\w+\.home_(info|current_mode|alarm|security_mode)$")


def esc(text):
    """HTML-safe pure ASCII: old browsers guess encodings badly but all read numeric entities."""
    return re.sub(r"[&<>\"']|[^\x20-\x7e]", lambda m: f"&#{ord(m.group())};", str(text))


def val(states, eid):
    s = states.get(eid)
    return None if s is None or s.state in ("unavailable", "unknown", "None", "") else s.state


def num(states, eid):
    try:
        return float(val(states, eid))
    except (TypeError, ValueError):
        return None


def is_on(states, eid):
    return val(states, eid) == "on"


def nice(n):
    return f"{n:.0f}" if n >= 100 else f"{n:.1f}".removesuffix(".0")


def euro(n):
    return "&#8364;" + (f"{n:.0f}" if n >= 100 else f"{n:.2f}")


def number(text):
    """A typed meter reading as a plain decimal string, or None."""
    text = str(text).strip().replace(",", ".")
    return text if re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,3})?", text) else None


def day_text(d):
    return f"{d:%a} {d.day} {d:%b}"


def when_text(iso, now):
    d = datetime.datetime.fromisoformat(iso).astimezone(now.tzinfo)
    gap = (now.date() - d.date()).days
    day = "today" if gap == 0 else "yesterday" if gap == 1 else day_text(d)
    return f"{day} {d:%H:%M}"


def devices(states):
    return [eid for eid in sorted(states) if eid.split(".")[0] in DEVICE_DOMAINS and not HIDE.match(eid) and states[eid].state != "unavailable"]


# ---- Building blocks ----

def cn(text):
    return f'<span class="cn">{esc(text)}</span>'


def tag(text, colour):
    return f'<span class="tag" style="background:{colour}">&nbsp;{esc(text)}&nbsp;</span>'


def card(title, chinese, body, right=""):
    return (f'<table class="card" width="100%" border="0" cellspacing="0" cellpadding="10"><tr><td>'
            f'<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr><td><b class="title">{esc(title)}</b> {cn(chinese)}</td>'
            f'<td align="right">{right}</td></tr></table>\n{body}</td></tr></table><br>\n')


def button(label, colour, **fields):
    hidden = "".join(f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">' for k, v in fields.items())
    return (f'<td><form action="/mini/do" method="post" style="margin:0">{hidden}'
            f'<input type="submit" value="{esc(label)}" style="background:{colour}"></form></td>')


def buttons(*cells):
    return f'<table border="0" cellspacing="0" cellpadding="3"><tr>{"".join(cells)}</tr></table>'


def bars(heights, width="100%"):
    """A bar chart from (height, colour) pairs."""
    cells = "".join(
        f'<td valign="bottom"><div style="height:{h}px;font-size:1px;line-height:1px;background:{c};border:1px solid {NAVY}">&nbsp;</div></td>' for h, c in heights)
    return f'<table width="{width}" border="0" cellspacing="1" cellpadding="0" style="table-layout:fixed"><tr>{cells}</tr></table>'


def battery(states, eid, charging):
    n = num(states, eid)
    return "" if n is None else tag(("Charging " if charging else "") + f"{n:.0f}%", BAD if n <= 20 else GOLD if n <= 40 else GREEN)


def page(title, body, refresh=False):
    again = '<meta http-equiv="refresh" content="60;url=/mini">' if refresh else ""
    return f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN">
<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8">{again}<meta name="referrer" content="same-origin"><title>{esc(title)}</title>
<style type="text/css">
body {{ margin: 0; background: #FCE85B; }}
body, td {{ color: {NAVY}; font-family: "Arial Rounded MT Bold", "Lucida Grande", Geneva, Verdana, sans-serif; font-size: 13px; }}
a {{ color: {NAVY}; }}
h1 {{ font-size: 28px; margin: 0; }}
.card {{ background: {CREAM}; border: 2px solid {NAVY}; }}
.title {{ font-size: 17px; }}
.cn {{ font-size: 12px; color: #6E6A8C; }}
.soft {{ color: #6E6A8C; }}
.big {{ font-size: 34px; }}
.mid {{ font-size: 20px; }}
.tag {{ border: 1px solid {NAVY}; font-size: 12px; }}
.box {{ border: 1px solid {NAVY}; }}
</style></head><body><table width="980" align="center" border="0" cellspacing="0" cellpadding="10"><tr><td>
{body}
</td></tr></table></body></html>"""


def message(title, text):
    return page(title, card(title, "", f'<p>{esc(text)}</p><p><a href="/mini">Back</a></p>'))


# ---- Cards ----

def weather_card(states, forecast, now):
    s = states.get(WEATHER)
    if not s:
        return ""
    a, cond, ok = s.attributes, s.state, val(states, WEATHER)
    temp = a.get("temperature")
    facts = []
    if a.get("humidity") is not None:
        facts.append(f"Humidity {a['humidity']:.0f}%")
    if a.get("wind_speed") is not None:
        facts.append(f"Wind {a['wind_speed']:.0f} {a.get('wind_speed_unit', 'km/h')}")
    sky = f"{esc(COND_EN.get(cond, cond.replace('-', ' ')).capitalize())} {cn(COND_CN.get(cond, ''))}" if ok else "No weather right now"
    body = (f'<table border="0" cellspacing="0" cellpadding="4"><tr><td class="big">{"" if not ok or temp is None else f"{round(temp)}&#176;"}</td>'
            f'<td><span class="mid">{sky}</span><br><span class="soft">{esc(", ".join(facts))}</span></td></tr></table>')
    days = ""
    for f in forecast[:7]:
        d = datetime.datetime.fromisoformat(f["datetime"]).astimezone(now.tzinfo).date()
        c = f.get("condition") or ""
        tint = (LILAC if "snow" in c else SKY if re.search("rain|pour|light|hail", c) else GOLD if re.search("sunny|partly", c) else PINK)
        hi, lo, wet = f.get("temperature"), f.get("templow"), f.get("precipitation") or 0
        days += (f'<td align="center" valign="top" class="box" width="14%" style="background:{tint}">{"Today" if d == now.date() else f"{d:%a}"}<br>'
                 f'{esc(COND_EN.get(c, c.replace("-", " ")))}<br><b class="mid">{"" if hi is None else f"{round(hi)}&#176;"}</b> {"" if lo is None else f"{round(lo)}&#176;"}'
                 f'<br>{f"{wet:g} mm" if wet else "&nbsp;"}</td>')
    if days:
        body += f'<table width="100%" border="0" cellspacing="3" cellpadding="4"><tr>{days}</tr></table>'
    return card("Weather", "天氣", body)


def bins_card(states, now):
    rows, soon, guess = "", "", False
    for eid, name, chinese in (("sensor.general_waste", "General waste", "一般垃圾"), ("sensor.packaging", "Packaging", "包裝回收"), ("sensor.glass", "Glass", "玻璃")):
        try:
            n = int(states[eid].attributes["daysTo"])
        except (KeyError, TypeError, ValueError):
            continue
        d = now.date() + datetime.timedelta(days=n)
        if n <= 1:
            soon = "Today!" if n == 0 else soon or "Put out tonight!"
        star = d.year > 2026
        guess = guess or star
        rows += (f'<tr style="background:{GOLD if n <= 1 else "#fff"}"><td class="box">{name} {cn(chinese)}</td><td class="box" align="right">'
                 f'<b>{"Today" if n == 0 else "Tomorrow" if n == 1 else f"{n} days"}</b> <span class="soft">{day_text(d)}{" *" if star else ""}</span></td></tr>')
    if not rows:
        return ""
    note = "By the road before 7:00." + (" * Expected date, 2027 calendar not out yet." if guess else "")
    return card("Bins", "倒垃圾", f'<table width="100%" border="0" cellspacing="3" cellpadding="6">{rows}</table><span class="cn">{note}</span>', tag(soon, BAD) if soon else "")


def price_bars(states, eid, label, mark):
    raw = val(states, eid)
    if not raw:
        return ""
    prices = []
    for p in raw.split(","):
        try:
            prices.append(float(p))
        except ValueError:
            prices.append(0.0)
    if len(prices) < 12:  # tomorrow's prices are not published yet
        return ""
    ranked, top = sorted(prices), max(1.0, *prices)
    cheap, dear = ranked[len(prices) // 4], ranked[len(prices) * 3 // 4]
    heights = [(max(4, round(max(0, p) / top * 55)), NAVY if i == mark else GOOD if p <= cheap else BAD if p >= dear else "#fff") for i, p in enumerate(prices)]
    hours = "".join(f'<td width="25%" class="cn">{h:02}:00</td>' for h in range(0, 24, 6))
    return f'<br>{label}{bars(heights)}<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr>{hours}</tr></table>'


def is_day_rate(t):
    """Monday to Friday 7:00-23:00, an hour later in summer: the meter clock stays on winter time."""
    summer = 1 if t.dst() else 0
    return t.weekday() < 5 and 7 + summer <= t.hour < 23 + summer


def rate_card(states, now):
    s = states.get(METER_SENSOR)
    rates = (s.attributes.get("rates") if s else None) or {}
    if not rates.get("day") or not rates.get("night"):
        return ""

    def rate(t):  # cents per kWh
        prices = rates["day" if is_day_rate(t) else "night"]
        return 100 * ([p for start, p in prices if start <= t.date().isoformat()] or [prices[0][1]])[-1]

    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    hours = [(midnight + datetime.timedelta(days=i // 24)).replace(hour=i % 24) for i in range(96)]
    day = is_day_rate(now)
    change = next(t for t in hours[now.hour + 1:] if is_day_rate(t) != day)
    top = max(rate(t) for t in hours[:48])
    axis = "".join(f'<td width="25%" class="cn">{h:02}:00</td>' for h in range(0, 24, 6))

    def chart(label, part, mark):
        heights = [(round(rate(t) / top * 55), NAVY if i == mark else BAD if is_day_rate(t) else GOOD) for i, t in enumerate(part)]
        return f'<br>{label}{bars(heights)}<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr>{axis}</tr></table>'

    when = ("" if change.date() == now.date() else f"{change:%a} ") + f"{change:%H}:00"
    body = f'<span class="big">{rate(now):.1f}</span> c/kWh &nbsp; <span class="soft">{"Cheap" if day else "Day"} rate starts {when}, {rate(change):.1f} c</span>'
    body += chart("Today", hours[:24], now.hour) + chart("Tomorrow", hours[24:48], -1)
    body += '<span class="cn">Dark is now, green is night and weekend, pink is day. With VAT. Not checked with our bill yet.</span>'
    return card("Day and night rate", "日夜電價", body, tag("Day rate now", BAD) if day else tag("Cheap now", GREEN))


def price_card(states, now):
    price = val(states, "sensor.power_price_now")
    if price is None:
        return ""
    average = val(states, "sensor.power_price_average_today")
    cheapest = val(states, "sensor.power_price_cheapest_hour_today")
    body = f'<span class="big">{esc(price)}</span> c/kWh &nbsp; <span class="soft">Average today {esc(average or "?")} c</span>'
    body += price_bars(states, "sensor.power_price_hourly_today", "Today", now.hour) + price_bars(states, "sensor.power_price_hourly_tomorrow", "Tomorrow", -1)
    body += '<span class="cn">Dark is now, green is cheap, pink is dear. Market price, before VAT and grid fees.</span>'
    return card("Market price", "市場電價", body, tag(f"Cheapest {cheapest}", GREEN) if cheapest else "")


def rang_lately(states, now):
    rang = val(states, RING)
    return rang is not None and 0 <= (now - datetime.datetime.fromisoformat(rang)).total_seconds() < 180


def door_card(states, now):
    info = states.get("sensor.doorbell_info")
    if not info:
        return ""
    right = battery(states, "sensor.doorbell_battery", is_on(states, "binary_sensor.doorbell_charging"))
    if info.state == "unavailable":
        return card("Front door", "門鐘", "Doorbell not answering right now.", right)
    body, taken = "", val(states, DOOR_PIC)
    if taken:
        # The time in the address makes the browser fetch a picture only when there is a new one
        stamp = re.sub(r"\D", "", taken)
        body += f'<img src="/mini/door.jpg?t={stamp}" width="440" alt="Front door" class="box"><br><span class="soft">Picture from {when_text(taken, now)}</span><br>'
    rang, seen = val(states, RING), val(states, DETECTED)
    if rang:
        body += f"Last ring {when_text(rang, now)}<br>"
    if seen:
        kind = states[DETECTED].attributes.get("event_type") or "motion"
        body += f'<span class="soft">{esc(SEEN.get(kind, str(kind).replace("_", " ")))}, {when_text(seen, now)}</span><br>'
    body += '<p style="margin-bottom:0"><a href="/mini/door"><b>Look outside</b></a> (live, one minute)</p>'
    return card("Front door", "門鐘", body, right)


def hoover_card(states):
    s = states.get(HOOVER)
    if not s:
        return ""
    st, known = s.state, s.state in HOOVER_SAYS
    says = HOOVER_SAYS.get(st, ("Not answering", "沒有回應"))
    oops = val(states, HOOVER_S + "error_message")
    body = f'<span class="mid">{esc(says[0])}</span> {cn(says[1])}<br>'
    if oops:
        body += f'<b style="background:{BAD}">{esc(oops.capitalize())}</b><br>'
    area, dock = num(states, HOOVER_S + "cleaning_area"), val(states, HOOVER_S + "dock_status")
    if area:
        body += f'<span class="soft">{"Done so far" if st == "cleaning" else "Last clean"}: {nice(area)} m&#178;</span><br>'
    if dock and dock != "Idle":
        body += f'<span class="soft">Dock: {esc(dock)}</span><br>'
    if known:
        cells = [button("Pause", GOLD, action="pause") if st in ("cleaning", "returning") else button("Carry on" if st == "paused" else "Start", GREEN, action="start")]
        if st not in ("docked", "returning"):
            cells.append(button("Go home", SKY, action="home"))
        cells.append(button("Found it, stop", BAD, action="found") if is_on(states, HOOVER_FIND) else button("Find me", PINK, action="find"))
        body += buttons(*cells)
    return card("Hoover", "吸塵機械人", body, battery(states, HOOVER_S + "battery", is_on(states, "binary_sensor.hallway_eufy_omni_c20_charging")))


def readings(states, meter_id):
    s = states.get(METER_SENSOR)
    return [(datetime.date.fromisoformat(d), v) for d, v in (s.attributes.get(meter_id) or [])] if s else []


def meters_card(states, now):
    if METER_SENSOR not in states:
        return ""
    rows, due = "", 0
    cost = states[METER_SENSOR].attributes.get("costs") or {}
    for m, (name, chinese, unit, tint) in METERS.items():
        got = readings(states, m)
        left = READ_EVERY - (now.date() - got[-1][0]).days if got else None
        late = left is None or left <= 0
        due += late
        # Per 7 days, so a late reading does not look like a big week
        use = [(b[1] - a[1]) / max(1, (b[0] - a[0]).days) * 7 for a, b in zip(got, got[1:])]
        if use:
            shown = use[-8:]
            top = max(0.001, *shown)
            how = f'<b>{nice(use[-1])}</b> {esc(unit)} a week' + (f', about {euro(cost[m]["week"])}' if m in cost else '') + bars([(max(3, round(u / top * 24)), tint) for u in shown], str(len(shown) * 14))
        else:
            how = '<span class="soft">Next reading shows your use</span>' if got else '<span class="soft">No reading yet</span>'
        if not got:
            next_one = "Start"
        elif left < 0:
            next_one = f"{-left} day{'s' if left < -1 else ''} late"
        else:
            next_one = "Read me today!" if left == 0 else "Tomorrow" if left == 1 else f"In {left} days"
        last = f'{got[-1][1]:g}, {got[-1][0].day} {got[-1][0]:%b}' if got else "&nbsp;"
        rows += (f'<tr style="background:{GOLD if late else "#fff"}"><td class="box">{name} {cn(chinese)}</td><td class="box">{how}</td><td class="box">{last}</td>'
                 f'<td class="box" align="right">{next_one}<br><a href="/mini/meter?m={m}">Add reading</a></td></tr>')
    if "all" in cost:
        since = datetime.date.fromisoformat(cost["all"]["since"])
        rows += (f'<tr style="background:{GREEN}"><td class="box" colspan="4"><b>{euro(cost["all"]["month"])}</b> a month at this rate, '
                 f'{euro(cost["all"]["total"])} since {since.day} {since:%b}. Monthly fees included, estimate from readings.</td></tr>')
    return card("Our meters", "錶數", f'<table width="100%" border="0" cellspacing="3" cellpadding="5">{rows}</table>', "" if due else tag("All read", GREEN))


def live(states, ids, now):
    """The broker repeats the last battery message forever. Readings count only if one changed in
    the last 2 hours, ignoring the replay in the first 2 minutes after Home Assistant starts."""
    started = min(s.last_changed for s in states.values())
    latest = max((states[i].last_changed for i in ids if val(states, i) is not None), default=None)
    return latest is not None and latest > started + datetime.timedelta(minutes=2) and now - latest < datetime.timedelta(hours=2)


def bank_card(states, now):
    packs = []
    for n in range(1, PACKS + 1):
        s = f"sensor.solar_pack_{n}_"
        p = {k: num(states, s + k) for k in ("voltage", "current", "soc", "temperature", "remaining_ah", "cell_max", "cell_min")}
        p["live"] = live(states, [s + k for k in ("voltage", "current", "soc", "cell_max", "cell_min")] + [f"sensor.bms_pack_{n}_cells"], now)
        packs.append(p)
    awake = any(p["live"] for p in packs)
    use = [p for p in packs if p["voltage"] is not None and (p["live"] or not awake)]
    body = ""
    if use:
        came, went = num(states, "sensor.bms_charge_power") or 0, num(states, "sensor.bms_discharge_power") or 0
        doing = "Old readings, from before the monitor stopped" if not awake else f"Charging {came:.0f} W" if came > 5 else f"Using {went:.0f} W" if went > 5 else "Resting"
        soc = sum(p["soc"] or 0 for p in use) / len(use)
        body = (f'<span class="big">{soc:.0f}%</span> &nbsp; {esc(val(states, "sensor.bms_bank_voltage") or "?")} V, '
                f'{nice(sum(p["remaining_ah"] or 0 for p in use))} Ah left. {doing}<br>')
    cells = ""
    for n, p in enumerate(packs, 1):
        if p["voltage"] is None:
            cells += f'<td class="box" align="center" valign="top" width="16%"><b>Pack {n}</b><br><span class="soft">No reading</span></td>'
            continue
        soc = max(0, min(100, p["soc"] or 0))
        colour = "#ddd" if not p["live"] else GOOD if soc >= 60 else "#FCE85B" if soc >= 25 else BAD
        facts = [f"{p['voltage']:.1f} V"]
        if p["current"] is not None:
            facts.append(f"{p['current']:.1f} A")
        if p["temperature"] is not None:
            facts.append(f"{p['temperature']:.0f}&#176;C")
        if p["cell_max"] is not None and p["cell_min"] is not None:
            facts.append(f"cells {(p['cell_max'] - p['cell_min']) * 1000:.0f} mV apart")
        cells += (f'<td class="box" align="center" valign="top" width="16%" style="background:{colour}"><b>Pack {n}</b><br><span class="mid">{soc:.0f}%</span><br>'
                  f'{"<br>".join(facts)}{"" if p["live"] else "<br>old reading"}</td>')
    body += f'<table width="100%" border="0" cellspacing="3" cellpadding="4"><tr>{cells}</tr></table>'
    return card("Battery nest", "電池窩", body, tag("Awake", GREEN) if awake else tag("Asleep, not reporting", LILAC))


def house_card(states):
    people = [f'{esc(s.name)} {"is home" if s.state == "home" else "is out" if s.state == "not_home" else esc(s.state)}'
              for eid, s in sorted(states.items()) if eid.startswith("person.") and s.state not in ("unavailable", "unknown")]
    rows = ""
    for eid in devices(states):
        s, scene = states[eid], eid.startswith("scene.")
        on = s.state in ("on", "open", "unlocked")
        rows += (f'<tr><td class="box" style="background:{GOLD if on else "#fff"}">{esc(s.name)} <span class="soft">{"" if scene else esc(s.state)}</span></td>'
                 f'{button("Go" if scene else "Switch", SKY, action="tap", eid=eid)}</tr>')
    if not people and not rows:
        return ""
    return card("Around the house", "家中", "<br>".join(people) + (f'<table width="100%" border="0" cellspacing="3" cellpadding="4">{rows}</table>' if rows else ""))


# ---- Pages ----

def dashboard(states, forecast, now):
    zone = states.get("zone.home")
    top = (f'<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr><td><h1>{esc(zone.name if zone else "Home")}</h1>{now:%A} {now.day} {now:%B}</td>'
           f'<td align="right"><h1>{now:%H:%M}</h1><a href="/mini">Refresh</a></td></tr></table><br>')
    if rang_lately(states, now):
        top += (f'<table width="100%" border="0" cellspacing="0" cellpadding="12" style="background:{BAD};border:2px solid {NAVY}"><tr><td align="center">'
                f'<span class="big">Ding dong!</span> {cn("有人撳門鐘")} <a href="/mini/door"><b class="mid">Look outside</b></a></td></tr></table><br>')
    left = door_card(states, now) + hoover_card(states) + house_card(states)
    right = bins_card(states, now) + rate_card(states, now) + price_card(states, now) + meters_card(states, now)
    return page("Home", f'{top}{weather_card(states, forecast, now)}<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr>'
                f'<td width="49%" valign="top">{left}</td><td width="2%">&nbsp;</td><td width="49%" valign="top">{right}</td></tr></table>{bank_card(states, now)}', refresh=True)


def meter(states, meter_id, error=""):
    name, chinese, unit, _ = METERS[meter_id]
    got = readings(states, meter_id)
    last = f"Last: {got[-1][1]:g} on {got[-1][0].day} {got[-1][0]:%b}" if got else "Type the number shown on the meter"
    form = '<form action="/mini/meter" method="post"><input type="hidden" name="m" value="' + meter_id + '">'
    body = f'<p>{last}</p>' + (f'<p><b style="background:{BAD}">{esc(error)}</b></p>' if error else "")
    body += f'{form}<input type="text" name="value" size="14"> {esc(unit)} &nbsp; <input type="submit" value="Save"></form>'
    if got:
        body += f'{form}<input type="hidden" name="action" value="undo"><input type="submit" value="Remove last reading"></form>'
    return page(f"{name} meter", card(f"{name} meter", chinese, body + '<p><a href="/mini">Back</a></p>'))


def door_live(stamp):
    return page("Front door", card("Front door", "門外", f'<img src="/mini/door.mjpeg?t={stamp}" width="900" alt="Waking the camera. If nothing shows, there is no video this time." class="box">'
                f'<p><a href="/mini"><b>Close</b></a> &nbsp; <a href="/mini/door">Look again</a> &nbsp; <span class="soft">Video ends after one minute, to save the doorbell battery.</span></p>'))
