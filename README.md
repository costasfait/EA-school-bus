# EA School Bus — Home Assistant integration

Tracks the **Ελληνογερμανική Αγωγή** school bus in Home Assistant, using the live
position the parent portal ([parents.ea.gr](https://parents.ea.gr/routeSel.asp))
shows while the bus is on its route.

- 🚌 `device_tracker.ea_school_bus`: the bus on the HA map, so zones work for arrival and departure
- 🟢 `binary_sensor.ea_school_bus_driving`: on only while the portal shows the bus driving
- 🕒 `sensor.ea_school_bus_pickup` / `sensor.ea_school_bus_delivery`: today's scheduled times
- 🧭 `sensor.ea_school_bus_route`: active route id; its attributes hold today's table
- 📡 `sensor.ea_school_bus_gps_time`: time of the last GPS fix

Runs inside Home Assistant (any install type: OS, Container, Core). No add-on, MQTT or Docker needed.

## Install (HACS)

1. HACS → ⋮ → **Custom repositories** → `https://github.com/costasfait/EA-school-bus`, category **Integration**.
2. Download **EA School Bus** and restart Home Assistant.
3. Settings → Devices & services → **Add integration** → *EA School Bus*. Enter your parent-portal email and password.
   If you have more than one child, also give the student id (`sstId` from the portal's student selector). Add the integration once per child.

Manual install: copy `custom_components/ea_school_bus` into `/config/custom_components/` and restart.

## How it polls (being polite to the portal)

The route table shows two rows a day. The **1st row is the pick-up time** at your stop and the **2nd row is the delivery time**.
The integration reads it once a day and only contacts the portal inside these windows:

| window | default |
|---|---|
| pick-up | 45 min before → 75 min after |
| delivery | 90 min before → 45 min after |

Inside a window it checks every minute whether the route is live. The portal only shows the map while the bus is driving.
While the route is live it polls the position every 30 s. Outside the windows, and on days with no routes, it sends no requests.
You can change all of these under the integration's **Configure** button.

Short network errors keep the last known data instead of flipping entities to `unavailable`,
so zone automations don't fire falsely.

## Arrival / departure automations

[`examples/ea_school_bus.yaml`](examples/ea_school_bus.yaml) is a ready-made HA package. It sets up:
zones for school / home stop / "approaching" (1.5 km), plus notifications for
*left school*, *approaching home*, *arrived at stop*, *morning pick-up* and *running late (10 min after the scheduled delivery)*.
Copy it to `/config/packages/`, set your stop's coordinates and your `notify.mobile_app_…` service.

## How it works

| step | request |
|---|---|
| login | `GET index.asp` (CSRF token) → `POST xt_signIn.asp` (`strLogin`, `strPassword`, `csrfToken`), ASP session cookie |
| schedule / live check | `GET routeSel.asp[?sstId=…]`: route table, plus `get_position.asp?sGpsInfo=…&sVehicleId=…&iRouteId=…` in the page only while driving |
| position | `GET get_position.asp?...` → `{"lat":"37.99","lon":"23.89","timestamp":"1/12/2026 3:19:23 μμ"}` |

The integration logs in again by itself when the session expires. If the password changes, HA asks you to re-authenticate.

*Unofficial. It is not affiliated with Ελληνογερμανική Αγωγή, and it uses only your own parent account.*
