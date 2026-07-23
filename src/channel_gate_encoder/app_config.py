from pathlib import Path

from pydoover import config


class ChannelGateEncoderConfig(config.Schema):
    """Config for the channel gate quadrature encoder.

    Two proximity sensors (channels A and B) act as a quadrature encoder on a
    toothed target driven by the gate. The app decodes direction + distance and
    publishes the gate height. Because a quadrature encoder is *incremental*,
    the height is only trustworthy once homed against the limit switch (or a
    manual zero), so the app re-zeros every time the home switch is seen.
    """

    # --- Encoder inputs -----------------------------------------------------
    channel_a_pin = config.Integer(
        "Channel A Pin",
        description="Digital input wired to proximity sensor A.",
        minimum=0,
    )
    channel_b_pin = config.Integer(
        "Channel B Pin",
        description="Digital input wired to proximity sensor B (mounted a "
        "quarter target-pitch from A so it lags/leads A by ~90 degrees).",
        minimum=0,
    )
    mm_per_count = config.Number(
        "mm per Count",
        description="Gate travel per decoded edge. Decoding is 4x (4 counts per "
        "full target-tooth cycle), so this is target pitch / 4. "
        "e.g. a 20 mm tooth pitch -> 5.0.",
        default=1.0,
        minimum=0,
    )
    invert_direction = config.Boolean(
        "Invert Direction",
        description="Flip the counting direction so the gate rising reads as an "
        "increasing height. Toggle this instead of swapping the sensors.",
        default=False,
    )
    debounce_ms = config.Integer(
        "Debounce (ms)",
        description="Hardware debounce pushed to both channel DI pins. Keep "
        "small -- too high drops counts when the gate moves quickly.",
        default=2,
        minimum=0,
    )

    # --- Homing / zero reference -------------------------------------------
    home_switch_pin = config.Integer(
        "Home Switch Pin",
        description="Digital input for the end-of-travel limit switch that "
        "establishes the zero. Leave unset to home only via the button.",
        default=None,
        minimum=0,
    )
    home_switch_active_low = config.Boolean(
        "Home Switch Active Low",
        description="Set if the limit switch reads LOW when the gate is at the "
        "home position (falling edge triggers homing).",
        default=False,
    )
    home_height_mm = config.Number(
        "Home Height (mm)",
        description="The gate height when the home switch is active. Usually 0 "
        "for a switch at fully closed, or the full travel for one at fully open.",
        default=0.0,
    )

    # --- Gate geometry / display -------------------------------------------
    gate_travel_mm = config.Number(
        "Gate Travel (mm)",
        description="Full travel of the gate, used for the percent-open readout "
        "and range colouring.",
        default=1000.0,
        minimum=0,
    )
    display_refresh_period = config.Number(
        "Display Refresh Period (s)",
        description="How often the height/status readouts refresh. Counting is "
        "event-driven and unaffected by this.",
        default=0.5,
        minimum=0.1,
    )

    @property
    def homing_enabled(self) -> bool:
        try:
            return self.home_switch_pin.value is not None
        except Exception:
            return False


def export():
    ChannelGateEncoderConfig.export(
        Path(__file__).parents[2] / "doover_config.json", "channel_gate_encoder"
    )


if __name__ == "__main__":
    export()
