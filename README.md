# ChipFlix Dashboard

iOS 12-compatible Home Assistant dashboard for the ChipFlix home server (HP 250 G6, Ubuntu 24.04).

## Problem solved

iPad Air 1 (iOS 12) cannot run modern ES module JavaScript. Homer and Home Assistant both use Vue 3 / Vite bundles that are invisible on iOS 12 — blank page or logo only.

## Solution

Two nginx reverse proxies on chipflix.local that sniff the User-Agent and route old devices to legacy/compatible versions:

| Port | Service | Modern browser | iOS ≤ 12 |
|------|---------|---------------|----------|
| 80   | Homer   | `b4bz/homer:latest` | `b4bz/homer:v22.06.1` (pre-Vite webpack build) |
| 8123 | Home Assistant | Full HA frontend (proxied to :18123) | `ios-dashboard.html` (vanilla JS) |

## Files

- **`ios-dashboard.html`** — self-contained vanilla JS dashboard (no framework, ES5-safe). Connects to HA WebSocket, shows battery bank (6-pack BMS), weather with 7-day forecast + sun hours, bin collections, electricity prices, lights, switches, climate, media, people.
- **`nginx/homer-proxy.conf`** — UA-based routing for Homer (port 80)
- **`nginx/ha-proxy.conf`** — UA-based routing for HA (port 8123), WebSocket proxy to :18123

## ChipFlix setup

- **Server:** chipflix.local (192.168.10.100), SSH: agentchipserver
- **HA internal port:** 18123 (moved from 8123 to make room for the proxy)
- **Homer assets:** `/opt/services/homer/assets/config.yml`
- **Docker compose:** `/opt/services/docker-compose.yml`

## iOS dashboard features

- BMS battery bank: SOC bar, charge/discharge watts, voltage, temp, 6 individual pack bars
- Weather: current conditions, location, sun hours estimate, 7-day forecast strip
- Bin collections: next collection, general waste, packaging, glass (highlights if due ≤1 day)
- Electricity price: day-ahead market price now, cheapest hour, hourly bars for today and tomorrow
- Lights, switches, climate, media players, covers, locks, alarm, scenes — tap to toggle
- Sensors collapsed (expandable)
- Login: HA username/password → stores refresh token in localStorage

## To do

- Solar panel output (needs MPPT/inverter sensor added to HA via MQTT or Modbus)
- Lovelace dashboard view option

## Meters and battery cells

- `homeassistant/meters.yaml` and `meters.py`: weekly gas, water and electricity readings typed in on the dashboard, stored in `/config/meters.json`. Load the YAML as a Home Assistant package.
- `homeassistant/bms_cells.yaml`: one sensor per battery pack with single-cell voltages, balancing and estimated internal resistance, published by the battery tablet app (version 1.1 or later). Also a package.
- The page uses the egg-family style of the ChipFlix homepage. It must stay ES5, without CSS variables, flex `gap` or grid, because iOS 12 and Android 4.3 tablets run it.

## Very old computers (iMac G4)

- `homeassistant/custom_components/mini_dashboard`: the same dashboard at `/mini` as plain HTML without scripts, built inside Home Assistant. Copy it to `/config/custom_components` and add `mini_dashboard:` to `configuration.yaml`.
- It uses the browser's own password box, checked against the Home Assistant users. `nginx/ha-proxy.conf` sends PowerPC browsers there.
