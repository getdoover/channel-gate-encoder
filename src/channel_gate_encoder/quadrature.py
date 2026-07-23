"""Pure quadrature-decode logic for the channel gate encoder.

Two proximity sensors watch a toothed target, mounted a quarter-pitch apart so
their outputs are ~90 deg out of phase -- a classic incremental quadrature
encoder (channels A and B). We decode direction *and* distance in software by
tracking the 2-bit (A, B) state and applying the standard Gray-code transition
table on every edge of either channel. Listening to both edges of both channels
gives 4x resolution: 4 counts per full target-tooth cycle.

This module is deliberately free of any pydoover / hardware dependency so it can
be unit-tested in isolation (see tests/test_quadrature.py). The application layer
feeds it edges from the platform pulse listeners and reads back a signed count.
"""

from __future__ import annotations

# A quadrature state is a 2-bit number: (A << 1) | B, so 0b00..0b11.
# Between two valid samples exactly one bit changes (a single edge). The legal
# forward sequence is 00 -> 01 -> 11 -> 10 -> 00; reverse is the mirror.
_FORWARD = {(0, 1), (1, 3), (3, 2), (2, 0)}
_REVERSE = {(0, 2), (2, 3), (3, 1), (1, 0)}


def _build_transition_table() -> dict[int, int]:
    """Map (prev_state << 2) | new_state -> +1 / -1 / 0.

    0 covers both "no change" and the illegal both-bits-flipped case (which
    means an edge was missed and direction can't be inferred for that step).
    """
    table: dict[int, int] = {}
    for prev in range(4):
        for new in range(4):
            key = (prev << 2) | new
            if (prev, new) in _FORWARD:
                table[key] = 1
            elif (prev, new) in _REVERSE:
                table[key] = -1
            else:
                table[key] = 0
    return table


_TRANSITION_TABLE = _build_transition_table()


class QuadratureDecoder:
    """Incremental 4x quadrature decoder.

    Feed it edges as they arrive from the two channels; it maintains a signed
    ``count`` (position, in edges) relative to wherever it was last zeroed.
    Because it is *incremental*, the count is only meaningful once the gate has
    been homed against a known reference (limit switch or manual zero).

    Parameters
    ----------
    invert : bool
        Flip the sign of every step. Use this to make "gate rising" read as an
        increasing count without physically re-wiring the two sensors.
    """

    def __init__(self, invert: bool = False):
        self.a: int = 0
        self.b: int = 0
        self.count: int = 0
        self.invert: bool = invert
        # Count of illegal transitions (both bits changed between samples): a
        # dropped edge, usually a sign the gate outran the sample rate or a
        # sensor is glitching. Surfaced as a diagnostic tag.
        self.missed: int = 0

    def seed(self, a_level: bool, b_level: bool) -> None:
        """Prime the decoder with the current physical A/B levels.

        Call once at startup after reading the two inputs, so the first real
        edge is decoded against the true state rather than a presumed 0,0.
        """
        self.a = 1 if a_level else 0
        self.b = 1 if b_level else 0

    def _state(self) -> int:
        return (self.a << 1) | self.b

    def edge(self, channel: str, level: bool) -> int:
        """Register one edge and return the applied step (+1 / -1 / 0).

        ``channel`` is "A" or "B"; ``level`` is that channel's new logic level.
        Kept fully synchronous (no awaits) so it is atomic under asyncio and safe
        to call from interleaving pulse callbacks.

        Each callback carries a single channel's new level, so a genuine edge
        flips exactly one bit of the 2-bit state -- and every single-bit
        transition is unambiguously forward or reverse. The one anomaly we *can*
        detect here is the same channel reporting the same level twice, which
        means we lost its intervening opposite edge; we count that as a missed
        edge and skip the step. (A lost edge on the *other* channel can't be
        detected without simultaneous sampling -- acceptable for a slow gate with
        debounced inputs, and the home switch re-zeros any accumulated drift.)
        """
        lvl = 1 if level else 0
        current = self.a if channel == "A" else self.b
        if lvl == current:
            self.missed += 1
            return 0

        prev = self._state()
        if channel == "A":
            self.a = lvl
        else:
            self.b = lvl
        new = self._state()

        delta = _TRANSITION_TABLE[(prev << 2) | new]
        if self.invert:
            delta = -delta
        self.count += delta
        return delta

    def zero(self) -> None:
        """Reset the count to 0 (called on homing / manual zero)."""
        self.count = 0
