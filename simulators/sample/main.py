"""Quadrature gate simulator.

Walks two DI pins (channels A and B) through the Gray-code sequence to emulate
the two proximity sensors, oscillating the "gate" up and down between the closed
and open limits. At the closed limit it pulses the home-switch DI so the app's
homing path can be exercised on the bench.

Drive it live by setting tags on this simulator app:
  - ``sim_step_hz``   steps per second (default 20)
  - ``sim_running``   True to move, False to hold position (default True)
"""

import asyncio
import logging
import os

import aiohttp

from pydoover.docker import Application, run_app
from pydoover.config import Schema

log = logging.getLogger()

# state index -> (A, B). Forward = index increasing (00 -> 01 -> 11 -> 10).
_GRAY = [(0, 0), (0, 1), (1, 1), (1, 0)]


class PlatformInterfaceSim:
    def __init__(self, endpoint: str = "http://localhost:8080"):
        self.endpoint = endpoint
        self.session = aiohttp.ClientSession()

    async def request(self, method, path, data: dict):
        return await self.session.request(method, self.endpoint + path, json=data)

    async def set_di(self, di, enabled: bool):
        await self.request("POST", f"/di/{di}", {"value": enabled})


class GateQuadratureSimulator(Application):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.platform_sim: PlatformInterfaceSim = None

        self.a_pin = int(os.environ.get("CHANNEL_A_PIN", 0))
        self.b_pin = int(os.environ.get("CHANNEL_B_PIN", 1))
        self.home_pin = int(os.environ.get("HOME_SWITCH_PIN", 2))
        # Steps of travel between the closed and open limits (4 steps/tooth).
        self.travel_steps = int(os.environ.get("TRAVEL_STEPS", 200))

        self.phase = 0          # index into _GRAY
        self.position = 0       # steps from the closed (home) limit
        self.direction = 1      # +1 opening, -1 closing
        self.step_task = None

    async def setup(self):
        log.info("Setting up Gate Quadrature Simulator")
        self.platform_sim = PlatformInterfaceSim()
        # Establish initial line states + home switch asserted at the bottom.
        await self._write_channels()
        await self.platform_sim.set_di(self.home_pin, True)
        self.step_task = asyncio.create_task(self._run())

    async def main_loop(self):
        # nothing periodic needed; movement runs in its own task
        await asyncio.sleep(1)

    async def _write_channels(self):
        a, b = _GRAY[self.phase]
        await self.platform_sim.set_di(self.a_pin, bool(a))
        await self.platform_sim.set_di(self.b_pin, bool(b))

    async def _run(self):
        while True:
            if not self._running():
                await asyncio.sleep(0.2)
                continue

            interval = 1.0 / max(0.1, self._step_hz())
            await asyncio.sleep(interval)

            # Advance the gate one quadrature step in the current direction.
            self.phase = (self.phase + self.direction) % 4
            self.position += self.direction
            await self._write_channels()

            # Bounce off the limits; assert the home switch at the closed end.
            if self.position <= 0:
                self.position = 0
                await self.platform_sim.set_di(self.home_pin, True)
                self.direction = 1
            elif self.position >= self.travel_steps:
                self.position = self.travel_steps
                self.direction = -1
            elif self.position == 5:
                # release the home switch shortly after leaving the bottom
                await self.platform_sim.set_di(self.home_pin, False)

    def _running(self) -> bool:
        val = self.get_tag("sim_running")
        return True if val is None else bool(val)

    def _step_hz(self) -> float:
        val = self.get_tag("sim_step_hz")
        try:
            return float(val)
        except (TypeError, ValueError):
            return 20.0


def main():
    c = Schema()
    setattr(c, "_Schema__element_map", {})
    run_app(GateQuadratureSimulator(config=c))


if __name__ == "__main__":
    main()
