"""Unit tests for the pure quadrature-decode core (no hardware needed)."""

from channel_gate_encoder.quadrature import QuadratureDecoder


def _cycle_forward(dec: QuadratureDecoder):
    """Drive one full forward tooth cycle: 00 -> 01 -> 11 -> 10 -> 00 (4 edges)."""
    dec.edge("B", True)   # 00 -> 01
    dec.edge("A", True)   # 01 -> 11
    dec.edge("B", False)  # 11 -> 10
    dec.edge("A", False)  # 10 -> 00


def _cycle_reverse(dec: QuadratureDecoder):
    """Drive one full reverse cycle: 00 -> 10 -> 11 -> 01 -> 00 (4 edges)."""
    dec.edge("A", True)   # 00 -> 10
    dec.edge("B", True)   # 10 -> 11
    dec.edge("A", False)  # 11 -> 01
    dec.edge("B", False)  # 01 -> 00


class TestDirection:
    def test_forward_cycle_is_plus_four(self):
        dec = QuadratureDecoder()
        _cycle_forward(dec)
        assert dec.count == 4  # 4x decoding

    def test_reverse_cycle_is_minus_four(self):
        dec = QuadratureDecoder()
        _cycle_reverse(dec)
        assert dec.count == -4

    def test_forward_then_reverse_returns_to_zero(self):
        dec = QuadratureDecoder()
        _cycle_forward(dec)
        _cycle_reverse(dec)
        assert dec.count == 0

    def test_each_forward_edge_is_plus_one(self):
        dec = QuadratureDecoder()
        assert dec.edge("B", True) == 1
        assert dec.edge("A", True) == 1
        assert dec.edge("B", False) == 1
        assert dec.edge("A", False) == 1


class TestInvert:
    def test_invert_flips_sign(self):
        dec = QuadratureDecoder(invert=True)
        _cycle_forward(dec)
        assert dec.count == -4


class TestSeed:
    def test_seed_avoids_spurious_first_step(self):
        # Gate sitting with A high, B low (state 10). A genuine forward step
        # takes it to 00. Without seeding, the decoder assumes it started at 00
        # and would misread the very first edge.
        dec = QuadratureDecoder()
        dec.seed(a_level=True, b_level=False)  # state 10
        assert dec.edge("A", False) == 1  # 10 -> 00 is a valid forward step
        assert dec.missed == 0


class TestMissedEdges:
    def test_same_level_twice_is_a_missed_edge(self):
        dec = QuadratureDecoder()
        dec.seed(a_level=False, b_level=False)  # 00
        # 00 -> 10 (A rising, B low) is a valid *reverse* step.
        assert dec.edge("A", True) == -1
        # A reports high again without an intervening falling edge -> we lost one.
        assert dec.edge("A", True) == 0
        assert dec.missed == 1
        assert dec.count == -1  # count is not corrupted by the dropped report

    def test_clean_run_reports_no_missed(self):
        dec = QuadratureDecoder()
        _cycle_forward(dec)
        _cycle_reverse(dec)
        assert dec.missed == 0


class TestZero:
    def test_zero_resets_count_not_missed(self):
        dec = QuadratureDecoder()
        _cycle_forward(dec)
        dec.missed = 3
        dec.zero()
        assert dec.count == 0
        assert dec.missed == 3
