# Channel Gate Encoder

A Doover device app that reads **two proximity sensors as a quadrature encoder**
and publishes the **height of a channel gate**.

The two sensors watch a toothed target driven by the gate. Mounted a quarter
target-pitch apart, their outputs are ~90° out of phase — channels **A** and
**B** of an incremental quadrature encoder. The app decodes both direction and
distance in software (4× decoding — 4 counts per target-tooth cycle), converts
counts to millimetres, and homes against an end-of-travel limit switch so the
absolute height stays true.

## How it works

- **Counting** is event-driven. Each channel is a platform pulse listener
  (`platform_iface.get_new_pulse_counter(pin, edge="both", …)`) so no edges are
  missed to a slow poll loop. Every edge feeds the pure decoder in
  [`quadrature.py`](src/channel_gate_encoder/quadrature.py), which tracks the
  2-bit (A, B) state and applies the standard Gray-code transition table.
- **Direction** comes from which channel leads — handled entirely by the
  decoder. Wired backwards? Flip **Invert Direction** in config instead of
  re-wiring.
- **Homing.** A quadrature encoder is *incremental*: the count only becomes an
  absolute height once zeroed against a known reference. The limit switch
  re-zeros the encoder every time it's seen, so any accumulated drift is
  corrected on each pass. There's also a **Set Home Here** button for manual
  zeroing during commissioning. The count is persisted across brief restarts,
  but is only trusted once homed (a warning shows until then).

## Published tags (for other apps)

Other apps read these with `get_tag(name, app_key="channel_gate_encoder-1")`:

| Tag | Type | Meaning |
|-----|------|---------|
| `height_mm` | number | **Gate height in mm** (the headline output) |
| `percent_open` | number | Height as % of `gate_travel_mm` |
| `raw_count` | number | Signed edge count (4× resolution) |
| `homed` | boolean | True once zeroed against home/limit |
| `direction` | string | `opening` / `closing` / `stopped` |
| `speed_mm_min` | number | Current gate speed |
| `home_switch` | boolean | Limit switch currently asserted |
| `missed_edges` | number | Diagnostic: dropped-edge count |

## Configuration

| Field | Default | Notes |
|-------|---------|-------|
| Channel A Pin | — | DI for proximity sensor A |
| Channel B Pin | — | DI for proximity sensor B (¼-pitch from A) |
| mm per Count | 1.0 | Target pitch ÷ 4 (4× decoding) |
| Invert Direction | false | Flip so *gate rising* = increasing height |
| Debounce (ms) | 2 | Keep small — high values drop counts at speed |
| Home Switch Pin | unset | Limit switch DI; unset ⇒ manual homing only |
| Home Switch Active Low | false | Switch reads LOW at home |
| Home Height (mm) | 0.0 | Gate height when the switch is active |
| Gate Travel (mm) | 1000 | Full travel — used for %-open and colouring |
| Display Refresh Period (s) | 0.5 | Readout cadence (counting is unaffected) |

## Local testing

```bash
doover app run   # runs simulators/docker-compose.yml
```

The simulator ([`simulators/sample/main.py`](simulators/sample/main.py)) walks
DI 0/1 through the quadrature sequence to emulate the two sensors, oscillating
the gate up and down between the closed and open limits and pulsing the home
switch (DI 2) at the bottom. Drive it live via the sim's `sim_step_hz` and
`sim_running` tags.

## Tests

```bash
doover app test          # or: uv run pytest
```

`tests/test_quadrature.py` covers the decode core (direction, 4× counting,
invert, homing/zero, missed-edge detection) with no hardware needed.
