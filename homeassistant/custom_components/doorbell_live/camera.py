"""Live doorbell video as MJPEG, which every old browser can show in a plain image.

Opening the stream wakes a battery doorbell, so each view stops by itself after a
set time, and asking for a still never wakes it.
"""
import asyncio

import voluptuous as vol
from haffmpeg.camera import CameraMjpeg

from homeassistant.components.camera import PLATFORM_SCHEMA, Camera
from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.const import CONF_NAME, CONF_URL
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_aiohttp_proxy_stream

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend({
    vol.Required(CONF_URL): cv.string,
    vol.Optional(CONF_NAME, default="Doorbell live"): cv.string,
    vol.Optional("seconds", default=60): vol.All(int, vol.Range(min=10, max=180)),
})


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    async_add_entities([DoorbellLive(config)])


class DoorbellLive(Camera):
    _attr_unique_id = "doorbell_live"
    _attr_entity_registry_visible_default = False

    def __init__(self, config):
        super().__init__()
        self._attr_name = config[CONF_NAME]
        self._url = config[CONF_URL]
        self._seconds = config["seconds"]

    async def async_camera_image(self, width=None, height=None):
        return None

    async def handle_async_mjpeg_stream(self, request):
        manager = get_ffmpeg_manager(self.hass)
        stream = CameraMjpeg(manager.binary)
        await stream.open_camera(
            f"-fflags nobuffer -probesize 32768 -f h264 -use_wallclock_as_timestamps 1 -i {self._url}",
            extra_cmd="-vf scale=960:-2 -r 8 -q:v 6 -pix_fmt yuvj420p",
        )
        # Ending ffmpeg ends the reply cleanly, and the bridge then lets the doorbell sleep
        stop = self.hass.loop.call_later(
            self._seconds, lambda: self.hass.async_create_task(stream.close())
        )
        try:
            reader = await stream.get_reader()
            return await async_aiohttp_proxy_stream(
                self.hass, request, reader, manager.ffmpeg_stream_content_type
            )
        finally:
            stop.cancel()
            if stream.is_running:
                await asyncio.shield(stream.close())
