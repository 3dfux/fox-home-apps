# Observation-only pilot
1. Install the app from the FOX Apps repository; leave boot manual.
2. Enter the private release repository and an installation-specific,
   expiring, Contents: Read-only GitHub token. The app uses Supervisor's
   token internally for HA REST reads; no HA token needs to be entered.
3. Map four distinct sensors: grid import, grid export, actual battery
   discharge power (W/kW), battery SOC (%). Confirm their directional
   semantics, common grid scope, and actual device freshness. HA report
   time is only a freshness proxy; missing or stale data blocks allocation.
4. Adjust explicitly hypothetical demand, reserve, EV minimum (>0), start
   margin, dwell, max age and gap. These are simulation settings, not
   hardware limits or absolute device targets. Leave demanded watts at zero
   until you intentionally want to simulate them.
5. Set enabled true and start manually. Read the app Log. Stop to exit.
   A restart resets the EV gate; validated package cache can be reused.
   Logs are local and include measured power and hypothetical allocations.
No device service calls or API actions. Optional publish_status (default false) writes only the synthetic sensor.fox_energy_manager_shadow state; it never sends a hardware action. Do not attach automations to that state. If the entity already exists without the FOX owner marker, publication is refused. Stop the app to stop publication; old state expires in FOX dashboard and may remain in HA until restart. The Supervisor token
has API privileges beyond read-only; the application's observation path is
GET-only; optional status publication is confined to the synthetic entity. Do not configure device automation from the outputs. HA app
build/install and real sensor behavior require a manual site pilot.

Version 0.1.1: Enable publish_status only if you want the dashboard's
optional manager status. This writes a synthetic UI status, not a sensor
reading or hardware state. In FOX Home enable Energy planning (simulation)
and select sensor.fox_energy_manager_shadow under Controls. If Supervisor
rejects synthetic state publication, see the log; observations still work.


## 0.1.2 — report age by sensor
The four new `*_max_age_seconds` options override the legacy global
`max_age_seconds` fallback; defaults: grid import 30, export 120, battery
discharge 30, SOC 300 seconds. Existing entity mappings and credentials stay
unchanged. These are provisional simulation settings only. Validate each
sensor's real update cadence and outage behavior before any future control.
The log and optional synthetic status now include value (valid only), status,
report age at evaluation and configured age limit. No substitution of stale
or missing data, no additional device or service calls.

## 0.1.6 — combined simulation and optional history
- `history_enabled`: false by default; local SQLite in /data, retention
  `history_retention_hours` (1–168, default 24), 50,000 samples maximum.
  Status summarizes at most 24 h in six bins; sample means, not energy.
  Disable to stop recording; existing database is not erased automatically.
- `battery_target_enabled`: false by default. Target percentage must be no
  lower than reserve. Battery demand is hypothetical incremental charging.
- `export_buffer_w`: default 0; reserve part of observed grid export before
  allocating the remaining hypothetical budget.
- `ev_model_enabled`: false by default. Select exactly 1 or 3 fixed phases,
  nominal voltage (default 230 V), min/max integer current (default 6/16 A).
  Current is calculated conservatively by rounding down; it is an equivalent
  estimate, not a command, measured current or permission to charge.
  Existing minimum, start margin, dwell and freshness remain applicable.
- No changes to existing tokens or sensor mappings are required. Leave both
  demand values at zero until explicitly testing hypothetical allocation.
  Do not connect any automations to these simulated outputs.

## 0.1.8 — grouped Web UI and strategy
After starting the app, select **Open Web UI** in Home Assistant. The local
read-only interface shows the applied simulation settings, sensor report ages,
allocation and history status, in DE or EN. There is no host port or external
service; only the Supervisor ingress peer is accepted. Edit settings in the
native HA Configuration tab and restart the app. No token or entity ID is
shown on the Web UI.
- `strategy_mode: manual` (default): unchanged behavior using `priority`
  and configured hypothetical demand.
- `battery_first` or `ev_first`: overrides `priority`, still subject to
  the existing sensor freshness, SOC target/reserve and EV gate.
- `off`: continue observations/history, with no allocation or EV eligibility.
  This is **not** a command to stop the physical EV or battery.
No active control, no phase switching, no new permissions beyond the local
HA ingress interface. HA deployment needs an on-site smoke test.

## 0.1.10 — optional forecast and EV availability
Forecast simulation is disabled by default. To enable it, first configure a
fixed SOC target, and then:
- `forecast_remaining_entity`: explicitly map a sensor for **remaining
  production today** (kWh or Wh), not instantaneous W or full-day production.
- `forecast_battery_capacity_kwh`: nominal modeled battery capacity.
- `forecast_floor_pct`: lowest simulated target; must be between reserve
  and fixed SOC target (ceiling).
- `forecast_house_remaining_kwh`: manually estimated remaining household
  use for the same day. This is not a measured or automatically forecast load.
- `forecast_confidence_pct`: conservative percentage of predicted remaining
  energy. The estimated surplus may lower simulated target, never create
  instantaneous power or force discharge.
- `forecast_max_age_seconds`: maximum HA report age (default 3600).
  Missing/stale/invalid forecast falls back to the fixed SOC target.
Optional availability roles (blank = not configured):
- `vehicle_connected_entity`: binary sensor on only when physically plugged in.
- `wallbox_available_entity`: binary sensor on when charger available for
  charging, including if charging is already ongoing. Confirm actual semantics.
- `ev_charging_entity`: optional observational binary charging state only.
- `ev_status_max_age_seconds`: max HA report age (default 120).
Each configured gate must be fresh and on, otherwise simulated EV allocation
is zero and start dwell resets. No device action, no charging authorization.
Configuration changes still use native HA app settings followed by restart.
