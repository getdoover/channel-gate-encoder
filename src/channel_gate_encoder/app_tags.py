from pydoover.tags import Tag, Tags


class ChannelGateEncoderTags(Tags):
    """Encoder outputs.

    Everything marked ``live=True`` is published for other apps to consume --
    read from a peer app with, e.g.::

        height = self.get_tag("Height", app_key="channel_gate_encoder_1")  # mm

    ``Height`` (mm) is the headline output; the rest give percent-open, movement,
    homing status and diagnostics. ``Heartbeat`` updates every loop so consumers
    can tell a live feed from a frozen one, and ``Homed`` tells them whether the
    absolute height can be trusted yet.
    """

    Height = Tag("number", default=0.0, live=True)          # gate height, mm
    PercentOpen = Tag("number", default=0.0, live=True)     # % of gate travel
    RawCount = Tag("integer", default=0, live=True)         # signed edges (4x)
    Homed = Tag("boolean", default=False, live=True)        # zeroed vs reference
    Direction = Tag("string", default="stopped", live=True) # opening/closing/stopped
    Speed = Tag("number", default=0.0, live=True)           # mm/min
    HomeSwitch = Tag("boolean", default=False, live=True)   # limit switch asserted
    MissedEdges = Tag("integer", default=0, live=True)      # diagnostic
    Heartbeat = Tag("number", default=0.0, live=True)       # epoch secs, freshness
