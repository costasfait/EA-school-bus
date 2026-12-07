"""Schedule-aware polling coordinator.

Reads today's table (1st row = pick-up at home, 2nd row = delivery at home) and
only talks to the portal inside the windows around those times. While the portal
shows the bus driving, polls the position every `poll_seconds`.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, time as dtime

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import EAAuthError, EAClient, EAPortalError, parse_ts
from .const import (
    CONF_DELIVERY_AFTER, CONF_DELIVERY_BEFORE, CONF_PICKUP_AFTER, CONF_PICKUP_BEFORE,
    CONF_POLL, DEFAULTS, DOMAIN, IDLE_SECONDS, WAITING_SECONDS,
)

_LOGGER = logging.getLogger(__name__)
MAX_SOFT_FAILURES = 10   # keep last data (no 'unavailable' flapping) for this many failed polls


class EABusCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: EAClient) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=IDLE_SECONDS))
        self.client = client
        self._day = None
        self._schedule_checked: datetime | None = None
        self._windows: list[tuple[datetime, datetime, str]] = []
        self._failures = 0
        self._last_window: str | None = None
        self._state: dict = {
            "last_success": None,
            "routes": [], "active": None, "vehicle": None, "pickup": None, "delivery": None,
            "latitude": None, "longitude": None, "gps_time": None, "gps_raw": None,
            "stale": False, "window": None,
        }

    def _opt(self, key: str) -> int:
        return int(self.config_entry.options.get(key, DEFAULTS[key]))

    def _build_windows(self, routes: list[dict], now: datetime) -> None:
        self._windows = []
        self._state["pickup"] = self._state["delivery"] = None
        for i, r in enumerate(sorted(routes, key=lambda r: r["time"])[:2]):
            h, m = map(int, r["time"].split(":"))
            t = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if i == 0:
                self._state["pickup"] = t
                self._windows.append((t - timedelta(minutes=self._opt(CONF_PICKUP_BEFORE)),
                                      t + timedelta(minutes=self._opt(CONF_PICKUP_AFTER)), "pickup"))
            else:
                self._state["delivery"] = t
                self._windows.append((t - timedelta(minutes=self._opt(CONF_DELIVERY_BEFORE)),
                                      t + timedelta(minutes=self._opt(CONF_DELIVERY_AFTER)), "delivery"))

    def _current_window(self, now: datetime) -> str | None:
        return next((k for a, b, k in self._windows if a <= now <= b), None)

    async def _async_update_data(self) -> dict:
        try:
            data = await self._update()
            self._failures = 0
            return data
        except EAAuthError as err:
            raise UpdateFailed(f"Login failed, check the credentials: {err}") from err
        except Exception as err:  # noqa: BLE001 - never let polling stall
            self._failures += 1
            self.client.reset()       # next attempt starts with a fresh login
            if not isinstance(err, (aiohttp.ClientError, TimeoutError, EAPortalError)):
                _LOGGER.exception("Unexpected error in EA School Bus update")
            if self.data is not None and self._failures <= MAX_SOFT_FAILURES:
                _LOGGER.warning("EA portal error (%s/%s), keeping last data: %s",
                                self._failures, MAX_SOFT_FAILURES, err)
                self.update_interval = timedelta(seconds=WAITING_SECONDS)
                return self.data
            raise UpdateFailed(f"EA portal unreachable: {err}") from err

    async def _update(self) -> dict:
        now = dt_util.now()
        st = self._state
        active = None

        # Daily schedule: on a new day, and hourly until noon if the table is still empty
        need_schedule = self._day != now.date() or (
            not st["routes"] and now.hour < 12
            and (self._schedule_checked is None or now - self._schedule_checked > timedelta(hours=1)))
        if need_schedule:
            routes, active = await self.client.route_page()
            st["last_success"] = now
            self._day, self._schedule_checked = now.date(), now
            st["routes"] = routes
            self._build_windows(routes, now)
            _LOGGER.debug("EA routes for %s: %s", now.date(), routes)

        window = self._current_window(now)
        st["window"] = window
        if window and window != self._last_window:
            # entering a watch window: always start with a fresh portal session
            _LOGGER.debug("EA entering %s window, fresh login", window)
            self.client.reset()
            await self.client.login()
        self._last_window = window
        if window is None and active is None:
            st["active"] = st["vehicle"] = None
            self.update_interval = timedelta(seconds=IDLE_SECONDS)
            return dict(st)

        if not need_schedule:
            routes, active = await self.client.route_page()
            if routes:
                st["routes"] = routes
        st["last_success"] = now

        st["active"] = active["route"] if active else None
        st["vehicle"] = active["vehicle"] if active else None
        if not active:
            self.update_interval = timedelta(seconds=WAITING_SECONDS)
            return dict(st)

        if pos := await self.client.position(active):
            lat, lon, raw = pos
            ts = parse_ts(raw)
            ts = ts.replace(tzinfo=dt_util.get_default_time_zone()) if ts else None
            st["stale"] = ts is not None and ts == st["gps_time"]
            st.update(latitude=lat, longitude=lon, gps_time=ts, gps_raw=raw, last_success=dt_util.now())
        self.update_interval = timedelta(seconds=self._opt(CONF_POLL))
        return dict(st)
