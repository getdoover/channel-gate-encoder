import logging
import time
from functools import partial

from pydoover import ui
from pydoover.docker import Application

from .app_config import ChannelGateEncoderConfig
from .app_tags import ChannelGateEncoderTags
from .app_ui import ChannelGateEncoderUI
from .quadrature import QuadratureDecoder

log = logging.getLogger(__name__)

# Below this speed the gate is treated as stopped (mm/min).
_STOPPED_THRESHOLD = 1.0


class ChannelGateEncoderApplication(Application):
    config_cls = ChannelGateEncoderConfig
    tags_cls = ChannelGateEncoderTags
    ui_cls = ChannelGateEncoderUI

    config: ChannelGateEncoderConfig
    tags: ChannelGateEncoderTags
    ui: ChannelGateEncoderUI

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.decoder: QuadratureDecoder | None = None
        self._homed: bool = False
        self._home_active: bool = False
        # Movement tracking for the speed / direction readout.
        self._last_height: float = 0.0
        self._last_time: float = time.time()
        # Pulse listeners kept referenced so they aren't garbage-collected.
        self._counters: dict = {}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def setup(self):
        cfg = self.config
        self.loop_target_period = float(cfg.display_refresh_period.value or 0.5)

        self.decoder = QuadratureDecoder(invert=bool(cfg.invert_direction.value))

        a_pin = int(cfg.channel_a_pin.value)
        b_pin = int(cfg.channel_b_pin.value)

        # Push hardware debounce onto both channel pins (keep it small).
        debounce = int(cfg.debounce_ms.value or 0)
        for pin in (a_pin, b_pin):
            try:
                await self.platform_iface.set_di_config(pin, debounce_ms=debounce)
            except Exception as e:
                log.debug("set_di_config(%s) failed: %s", pin, e)

        # Seed the decoder with the true current A/B levels so the first edge
        # decodes against reality rather than an assumed 0,0.
        try:
            a_level, b_level = await self.platform_iface.fetch_di(a_pin, b_pin)
            self.decoder.seed(a_level, b_level)
        except Exception as e:
            log.warning("Could not seed encoder state from DI: %s", e)

        # Restore a persisted count across a brief restart. Only trustworthy if
        # the gate didn't move while the app was down; the home switch re-zeros
        # it on the next pass regardless.
        persisted = self.tags.RawCount.value
        if persisted:
            self.decoder.count = int(persisted)
        self._homed = bool(self.tags.Homed.value)

        # Channels A and B: listen on BOTH edges of each -> 4x quadrature.
        self._counters["A"] = self.platform_iface.get_new_pulse_counter(
            a_pin, edge="both", callback=partial(self._on_edge, "A")
        )
        self._counters["B"] = self.platform_iface.get_new_pulse_counter(
            b_pin, edge="both", callback=partial(self._on_edge, "B")
        )
        log.info("Quadrature listeners started on A=DI%s, B=DI%s", a_pin, b_pin)

        # Home / limit switch (optional).
        if cfg.homing_enabled:
            home_pin = int(cfg.home_switch_pin.value)
            try:
                await self.platform_iface.set_di_config(home_pin, debounce_ms=20)
            except Exception as e:
                log.debug("set_di_config(home %s) failed: %s", home_pin, e)
            self._counters["home"] = self.platform_iface.get_new_pulse_counter(
                home_pin, edge="both", callback=self._on_home
            )
            log.info("Home switch listener started on DI%s", home_pin)

            # A gate parked ON the switch at boot never produces an edge, so
            # read the current level and home immediately if it's asserted.
            try:
                level = await self.platform_iface.fetch_di(home_pin)
                active_level = 0 if bool(cfg.home_switch_active_low.value) else 1
                self._home_active = int(level) == active_level
                if self._home_active:
                    self._do_home()
            except Exception as e:
                log.warning("Could not read initial home switch level: %s", e)
        else:
            log.info("No home switch configured - homing is manual only")

        # Baseline the movement tracking on the restored height, so the first
        # loop after a restart doesn't read a huge phantom speed/direction.
        self._last_height = self._height_mm()
        self._last_time = time.time()

    # ------------------------------------------------------------------
    # Pulse callbacks (kept fast; the critical section is synchronous)
    # ------------------------------------------------------------------
    async def _on_edge(self, channel, di, di_value, dt_secs, count, edge):
        # decoder.edge() is synchronous and atomic under asyncio, so interleaving
        # A/B callbacks can't corrupt the state.
        self.decoder.edge(channel, bool(di_value))

    async def _on_home(self, di, di_value, dt_secs, count, edge):
        active_level = 0 if bool(self.config.home_switch_active_low.value) else 1
        new_active = int(di_value) == active_level
        if new_active and not self._home_active:
            self._do_home()
        self._home_active = new_active

    def _do_home(self):
        """Re-zero the encoder against the limit switch (or manual button)."""
        self.decoder.zero()
        self._homed = True
        log.info("Homed: count zeroed at home height %.1f mm", self._home_height())

    # ------------------------------------------------------------------
    # Derived values
    # ------------------------------------------------------------------
    def _home_height(self) -> float:
        return float(self.config.home_height_mm.value or 0.0)

    def _height_mm(self) -> float:
        return self._home_height() + self.decoder.count * float(
            self.config.mm_per_count.value or 0.0
        )

    def _percent_open(self, height_mm: float) -> float:
        travel = float(self.config.gate_travel_mm.value or 0.0)
        if travel <= 0:
            return 0.0
        return max(0.0, min(100.0, height_mm / travel * 100.0))

    # ------------------------------------------------------------------
    # Main loop: publish height + status (tags other apps consume)
    # ------------------------------------------------------------------
    async def main_loop(self):
        height = self._height_mm()
        percent = self._percent_open(height)

        # Speed + direction from height change since the last loop.
        now = time.time()
        dt = now - self._last_time
        speed = (height - self._last_height) / dt * 60.0 if dt > 0 else 0.0
        self._last_height, self._last_time = height, now

        if speed > _STOPPED_THRESHOLD:
            direction = "opening"
        elif speed < -_STOPPED_THRESHOLD:
            direction = "closing"
        else:
            direction = "stopped"

        await self.tags.Height.set(round(height, 2))
        await self.tags.PercentOpen.set(round(percent, 2))
        await self.tags.RawCount.set(self.decoder.count)
        await self.tags.Homed.set(self._homed)
        await self.tags.Direction.set(direction)
        await self.tags.Speed.set(round(abs(speed), 1))
        await self.tags.HomeSwitch.set(self._home_active)
        await self.tags.MissedEdges.set(self.decoder.missed)
        await self.tags.Heartbeat.set(round(now, 1))

        # Warn until the encoder has been homed (height is unverified before then).
        self.ui.not_homed_warning.hidden = self._homed

    # ------------------------------------------------------------------
    # Field actions (button name == handler name)
    # ------------------------------------------------------------------
    @ui.handler("set_home", auto_update=False)
    async def on_set_home(self, ctx, value):
        """Manually zero the encoder at the configured home height."""
        self._do_home()
        return {"homed": True, "home_height_mm": self._home_height()}

    @ui.handler("reset_missed", auto_update=False)
    async def on_reset_missed(self, ctx, value):
        self.decoder.missed = 0
        return {"missed_edges": 0}
