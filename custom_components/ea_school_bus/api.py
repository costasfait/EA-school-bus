"""Small async client for parents.ea.gr (Ελληνογερμανική Αγωγή parent portal)."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime

import aiohttp

BASE = "https://parents.ea.gr/"
TIMEOUT = aiohttp.ClientTimeout(total=20)

_ROW_RE = re.compile(
    r'<td class="NormalOrange">(\d+)</td>\s*<td class="NormalOrange">(.*?)</td>\s*'
    r'<td class="NormalOrange">(\d{1,2}:\d{2})</td>', re.S)
_POS_RE = re.compile(r"get_position\.asp\?sGpsInfo=(\d+)&sVehicleId=(\d+)&iRouteId=(\d+)")
_CSRF_RE = re.compile(r'name="csrfToken"\s+value="([^"]+)"')


class EAAuthError(Exception):
    """Wrong credentials."""


class EAPortalError(Exception):
    """Portal returned something unexpected (e.g. an expired-session page)."""


def _is_route_page(text: str) -> bool:
    return "routeInfo" in text or "Θέσης Σχολικού" in text or "mapid" in text


def _is_login_page(url: str, text: str) -> bool:
    return "index.asp" in url or ('id="frmLogin"' in text and "strPassword" in text)


def parse_routes(html: str) -> tuple[list[dict], dict | None]:
    """Return (today's routes, active route or None).

    The position call only exists in the page while the bus is driving."""
    routes = []
    for rid, addr, hhmm in _ROW_RE.findall(html):
        addr = re.sub(r"<[^>]+>", "", addr.replace("&nbsp;", " "))
        routes.append({"route": rid, "address": re.sub(r"\s+", " ", addr).strip(), "time": hhmm})
    m = _POS_RE.search(html)
    active = {"gps_info": m.group(1), "vehicle": m.group(2), "route": m.group(3)} if m else None
    return routes, active


def parse_ts(value: str) -> datetime | None:
    """'1/12/2026 3:19:23 μμ' / '01/12/2026 15:19' -> naive local datetime."""
    s = (value or "").strip()
    pm, am = "μμ" in s, "πμ" in s
    s = s.replace("μμ", "").replace("πμ", "").strip()
    for fmt in ("%d/%m/%Y %I:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            dt = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if pm and dt.hour < 12:
            dt = dt.replace(hour=dt.hour + 12)
        if am and dt.hour == 12:
            dt = dt.replace(hour=0)
        return dt
    return None


class EAClient:
    def __init__(self, session: aiohttp.ClientSession, email: str, password: str, sst_id: str = ""):
        self._s = session
        self._email = email
        self._password = password
        self._sst_id = sst_id

    def reset(self) -> None:
        """Forget the current portal session (fresh login on next request)."""
        self._s.cookie_jar.clear()

    async def login(self) -> None:
        async with self._s.get(BASE + "index.asp", timeout=TIMEOUT) as r:
            text = await r.text(errors="replace")
        data = {"strLogin": self._email, "strPassword": self._password}
        if m := _CSRF_RE.search(text):
            data["csrfToken"] = m.group(1)
        async with self._s.post(BASE + "xt_signIn.asp", data=data, timeout=TIMEOUT) as r:
            text = await r.text(errors="replace")
            url = str(r.url)
        if _is_login_page(url, text):
            raise EAAuthError("Login rejected")

    async def _get(self, path: str, params: dict | None = None) -> str:
        for attempt in (0, 1):
            async with self._s.get(BASE + path, params=params, timeout=TIMEOUT) as r:
                text = await r.text(errors="replace")
                url = str(r.url)
            if not _is_login_page(url, text):
                return text
            if attempt == 0:          # session expired -> log in again once
                await self.login()
        raise EAAuthError("Still on the login page after re-login")

    async def route_page(self) -> tuple[list[dict], dict | None]:
        params = {"sstId": self._sst_id} if self._sst_id else None
        text = await self._get("routeSel.asp", params)
        if not _is_route_page(text):
            # session silently invalid (not the login page, but not our page either):
            # start a brand-new session and try once more
            self.reset()
            await self.login()
            text = await self._get("routeSel.asp", params)
            if not _is_route_page(text):
                raise EAPortalError("routeSel.asp did not return the bus page")
        return parse_routes(text)

    async def position(self, active: dict) -> tuple[float, float, str] | None:
        text = await self._get("get_position.asp", {
            "sGpsInfo": active["gps_info"], "sVehicleId": active["vehicle"],
            "iRouteId": active["route"], "_": str(int(time.time() * 1000))})
        try:
            d = json.loads(text)
            return float(d["lat"]), float(d["lon"]), d.get("timestamp", "")
        except (ValueError, KeyError, TypeError):
            return None
