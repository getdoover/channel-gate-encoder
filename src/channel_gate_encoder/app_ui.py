from pathlib import Path

from pydoover import ui

from .app_tags import ChannelGateEncoderTags as T


class ChannelGateEncoderUI(ui.UI):
    """Cloud view of the gate encoder.

    The headline is the gate height; below it sit percent-open, movement
    direction/speed, homing status and diagnostics. All readouts are bound to the
    live tags, so setting the tag updates the display. Two buttons let an operator
    zero the encoder in the field.
    """

    height = ui.NumericVariable(
        "Gate Height (mm)",
        precision=1,
        value=ui.bind_tag(T.Height),
        name="height",
    )
    percent_open = ui.NumericVariable(
        "Percent Open (%)",
        precision=1,
        value=ui.bind_tag(T.PercentOpen),
        name="percent_open",
    )
    direction = ui.TextVariable(
        "Movement",
        value=ui.bind_tag(T.Direction),
        name="direction",
    )
    speed = ui.NumericVariable(
        "Speed (mm/min)",
        precision=0,
        value=ui.bind_tag(T.Speed),
        name="speed",
    )
    homed = ui.BooleanVariable(
        "Homed",
        value=ui.bind_tag(T.Homed),
        name="homed",
    )
    not_homed_warning = ui.WarningIndicator(
        "Not homed - height unverified",
        name="not_homed",
        hidden=True,
        can_cancel=False,
    )
    home_switch = ui.BooleanVariable(
        "At Home Switch",
        value=ui.bind_tag(T.HomeSwitch),
        name="home_switch",
    )

    # Diagnostics
    raw_count = ui.NumericVariable(
        "Raw Count",
        precision=0,
        value=ui.bind_tag(T.RawCount),
        name="raw_count",
    )
    missed_edges = ui.NumericVariable(
        "Missed Edges",
        precision=0,
        value=ui.bind_tag(T.MissedEdges),
        name="missed_edges",
    )

    # Field actions (interaction names == RPC handler names)
    set_home = ui.Button(
        "Set Home Here",
        colour=ui.Colour.blue,
        name="set_home",
    )
    reset_missed = ui.Button(
        "Clear Missed Count",
        name="reset_missed",
    )

    async def setup(self):
        travel = float(self.config.gate_travel_mm.value or 1000.0)
        self.height.ranges = [
            ui.Range("Closed", 0, travel * 0.05, ui.Colour.blue),
            ui.Range("Part Open", travel * 0.05, travel * 0.95, ui.Colour.green),
            ui.Range("Open", travel * 0.95, travel, ui.Colour.yellow),
        ]


def export():
    ChannelGateEncoderUI(None, None, None).export(
        Path(__file__).parents[2] / "doover_config.json",
        "channel_gate_encoder",
    )
