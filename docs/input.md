# Input (virtual controller)

The agent presses buttons through a virtual Xbox 360 controller (`sekirogym/input/gamepad.py`).

## Setup (once)

1. `pip install vgamepad`
2. Install the ViGEmBus driver (admin). The installer ships inside the vgamepad package:
   `<site-packages>/vgamepad/win/vigem/install/x64/ViGEmBusSetup_x64.msi`
3. Check: `Get-Service ViGEmBus` shows `Running`.

## Physical controller must be disconnected

Sekiro reads only XInput **slot 0**. A physical controller plugged in first takes slot 0 and the
virtual pad lands in slot 1, where the game ignores it (verified 2026-10-17: virtual A press was
visible in slot 1, no jump in game). Unplug or turn off the physical controller before running
the agent.

## Verify

Stand still on flat ground, then:

```
python scripts/test_input.py
```

The character jumps 8 times; the script reports press → lift-off latency from memory.

## Results (2026-10-17, v1.06, 60 FPS, game speed 100%)

| Measure | Value |
|---|---|
| Jumps detected | 7/8 (first press after connecting was missed) |
| Press → height starts rising | median **215 ms** (213.7 to 216.2 ms excluding the first trial) |

The 215 ms includes Sekiro's jump wind-up animation, so it is an upper bound on input latency, not
the latency itself. True press → game-reaction latency needs a first-frame signal such as the player
animation ID (TODO). Run-to-run consistency (~1 ms spread) is the important property for timing.

**Send one throwaway input after connecting** (or wait for the first one to be dropped) before an
episode starts.

## Default Sekiro controller bindings used

| Name | Button | Notes |
|---|---|---|
| attack | RB | |
| guard | LB | tap = deflect, hold = guard |
| jump | A | verified |
| dodge | B | tap = step, hold = sprint |
| item | X | quick item (healing gourd) |
| interact | Y | |
| lock_on | R3 | |
| crouch | L3 | |
| prosthetic / grapple | RT / LT | analog triggers |

Verified in game (2026-10-17): `jump`, `dodge`, `guard`, `crouch` (all registered in the input-request
field 12–19 ms after the press, i.e. ~1 frame), `lock_on`, `attack` (soldier bot: 11 kills in 5 min).
Right stick (`Gamepad.look`) rotates the camera; used to find lock-on targets.

**True input latency ≈ 1 frame (12–19 ms)**, measured from the virtual press to the game's input-request
bitmask (`[ModuleBag + 0x80] + 0x10`). The 215 ms jump number above is press → lift-off.
