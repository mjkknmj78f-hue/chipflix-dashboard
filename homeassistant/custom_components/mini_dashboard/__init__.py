"""The home dashboard at /mini as plain HTML, for computers too old for scripts (iMac G4).

Pages are built here from Home Assistant's own states, so the old browser needs no
JavaScript. It signs in with its built-in password box (HTTP Basic), checked against the
normal Home Assistant users, and buttons are ordinary forms.
"""
import base64
import hashlib
import json
import logging
import os
import time
from urllib.parse import urlsplit

from aiohttp import web

from homeassistant.auth.providers.homeassistant import InvalidAuth
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.ban import process_wrong_login
from homeassistant.core import Context
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from . import pages

_LOGGER = logging.getLogger(__name__)
DOMAIN = "mini_dashboard"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)

LOGIN_KEPT = 3600  # seconds before a password is checked again
HOOVER = {
    "start": ("vacuum", "start", pages.HOOVER),
    "pause": ("vacuum", "pause", pages.HOOVER),
    "home": ("vacuum", "return_to_base", pages.HOOVER),
    "find": ("switch", "turn_on", pages.HOOVER_FIND),
    "found": ("switch", "turn_off", pages.HOOVER_FIND),
}


async def async_setup(hass, config):
    for view in (DashboardView, DoView, MeterView, DoorView, DoorPictureView, DoorVideoView):
        hass.http.register_view(view(hass))
    return True


class MiniView(HomeAssistantView):
    """A page behind the browser's own password box."""

    requires_auth = False  # Home Assistant only knows tokens; _user() below does the checking
    _salt = os.urandom(16)
    _logins = {}  # shared by all the pages: hash of the login header -> (user id, time checked)

    def __init__(self, hass):
        self.hass = hass

    async def _user(self, request):
        kind, _, coded = request.headers.get("Authorization", "").partition(" ")
        if kind.lower() != "basic":
            return None
        key = hashlib.sha256(self._salt + coded.encode()).digest()
        known = self._logins.get(key)
        if known and time.monotonic() - known[1] < LOGIN_KEPT:
            user = await self.hass.auth.async_get_user(known[0])
            return user if user and user.is_active else None
        try:
            raw = base64.b64decode(coded, validate=True)
        except ValueError:
            return None
        try:
            text = raw.decode()
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        name, _, password = text.partition(":")
        provider = self.hass.auth.get_auth_provider("homeassistant", None)
        try:
            await provider.async_validate_login(name, password)
        except InvalidAuth:
            await process_wrong_login(request)
            return None
        credentials = await provider.async_get_or_create_credentials({"username": name})
        user = await self.hass.auth.async_get_user_by_credentials(credentials)
        # This box cannot ask for a second code, so never let it skip one
        if not user or not user.is_active or await self.hass.auth.async_get_enabled_mfa(user):
            return None
        if len(self._logins) > 50:
            self._logins.clear()
        self._logins[key] = (user.id, time.monotonic())
        return user

    async def _enter(self, request):
        user = await self._user(request)
        if user is None:
            raise web.HTTPUnauthorized(headers={"WWW-Authenticate": 'Basic realm="Home"'}, text="Please log in.")
        # Browsers resend the password by themselves, so other sites must not be able to press buttons
        if request.method == "POST":
            sender = request.headers.get("Origin") or request.headers.get("Referer")
            if sender and urlsplit(sender).hostname != urlsplit(f"//{request.host}").hostname:
                raise web.HTTPForbidden(text="Wrong sender.")
        return user

    def _states(self):
        return {s.entity_id: s for s in self.hass.states.async_all()}

    @staticmethod
    def _html(text, status=200):
        return web.Response(text=text, status=status, content_type="text/html", charset="utf-8", headers={"Cache-Control": "no-store"})

    @staticmethod
    def _back():
        return web.Response(status=302, headers={"Location": "/mini", "Cache-Control": "no-store"})


class DashboardView(MiniView):
    url = "/mini"
    name = "mini:dashboard"

    async def get(self, request):
        user = await self._enter(request)
        forecast = []
        try:
            answer = await self.hass.services.async_call(
                "weather", "get_forecasts", {"entity_id": pages.WEATHER, "type": "daily"},
                blocking=True, return_response=True, context=Context(user_id=user.id),
            )
            forecast = answer[pages.WEATHER]["forecast"]
        except Exception:  # noqa: BLE001 - the page is still useful without a forecast
            _LOGGER.debug("No forecast", exc_info=True)
        return self._html(pages.dashboard(self._states(), forecast, dt_util.now()))


class DoView(MiniView):
    url = "/mini/do"
    name = "mini:do"

    async def post(self, request):
        user = await self._enter(request)
        form = await request.post()
        action, eid = form.get("action", ""), form.get("eid", "")
        if action in HOOVER:
            domain, service, eid = HOOVER[action]
        elif action == "tap" and eid in pages.devices(self._states()):
            domain = eid.split(".")[0]
            service = "turn_on" if domain == "scene" else "toggle"
        else:
            raise web.HTTPBadRequest(text="Unknown button.")
        try:
            await self.hass.services.async_call(domain, service, {"entity_id": eid}, blocking=True, context=Context(user_id=user.id))
        except Exception as err:  # noqa: BLE001 - say it on the page, whatever the device complained about
            _LOGGER.warning("%s.%s failed: %s", domain, service, err)
            return self._html(pages.message("That did not work", str(err)), 502)
        return self._back()


class MeterView(MiniView):
    url = "/mini/meter"
    name = "mini:meter"

    async def get(self, request):
        await self._enter(request)
        return self._page(request.query.get("m", ""))

    def _page(self, meter, error=""):
        if meter not in pages.METERS:
            raise web.HTTPNotFound(text="Unknown meter.")
        return self._html(pages.meter(self._states(), meter, error))

    async def post(self, request):
        user = await self._enter(request)
        form = await request.post()
        meter = form.get("m", "")
        if meter not in pages.METERS:
            raise web.HTTPNotFound(text="Unknown meter.")
        data = {"action": "undo", "meter": meter}
        if form.get("action") != "undo":
            # This ends up in a command line: pass on a clean number and nothing else
            number = pages.number(form.get("value", ""))
            if number is None:
                return self._page(meter, "Type the number shown on the meter.")
            data = {"action": "add", "meter": meter, "value": number}
        try:
            answer = await self.hass.services.async_call(
                "script", "meter_reading", data, blocking=True, return_response=True, context=Context(user_id=user.id),
            )
            result = json.loads(answer["stdout"])
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Meter reading failed")
            return self._page(meter, "No answer. Check the last reading before trying again.")
        return self._back() if result.get("ok") else self._page(meter, result.get("error") or "Could not save it.")


class DoorView(MiniView):
    url = "/mini/door"
    name = "mini:door"

    async def get(self, request):
        await self._enter(request)
        return self._html(pages.door_live(int(time.time())))


class DoorPictureView(MiniView):
    url = "/mini/door.jpg"
    name = "mini:door-picture"

    async def get(self, request):
        await self._enter(request)
        images = self.hass.data.get("image")
        entity = images.get_entity(pages.DOOR_PIC) if images else None
        picture = await entity.async_image() if entity else None
        if not picture:
            raise web.HTTPNotFound(text="No picture.")
        return web.Response(body=picture, content_type=entity.content_type, headers={"Cache-Control": "private, max-age=86400"})


class DoorVideoView(MiniView):
    """Live video. The doorbell_live camera ends it after a minute, to save the doorbell's battery."""

    url = "/mini/door.mjpeg"
    name = "mini:door-video"

    async def get(self, request):
        await self._enter(request)
        cameras = self.hass.data.get("camera")
        entity = cameras.get_entity(pages.DOOR_LIVE) if cameras else None
        if not entity:
            raise web.HTTPNotFound(text="No video.")
        return await entity.handle_async_mjpeg_stream(request)
