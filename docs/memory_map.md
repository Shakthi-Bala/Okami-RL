# Memory Map (Sekiro v1.06)

Verified values only. See [game_version.md](game_version.md) for the pinned build.

## Stable pointer path to the player ✅

Verified across a death + respawn (both objects reallocated; chain followed with no rescan).
`sekiro.exe` loads at `0x140000000`.

```
WorldChrMan = [sekiro.exe + 0x3D7A1E0]
PlayerIns   = [WorldChrMan + 0x88]        # 0 while loading / no player
ModuleBag   = [PlayerIns + 0x1FF8]
DataModule  = [ModuleBag + 0x18]          # vtable at +0x0 == 0x142A8BE18 (validity check)
PhysModule  = [ModuleBag + 0x68]
```

Observed during death → respawn: `PlayerIns` read 0 for ~1 s of loading, then pointed to the new
object with full HP. Treat `PlayerIns == 0` or a wrong `DataModule` vtable as "not in game".

TODO: replace the static `0x3D7A1E0` with an AOB signature so it survives any exe change.

## Player data module (`DataModule`)

Offsets taken from `sekiro.CT` ("enable .6" → `pPlayer`) and verified by live 20 Hz logging.

| Offset | Type | Value | Verified |
|---|---|---|---|
| `+0x130` | int32 | HP | ✅ drops on hit, rises on gourd heal, 0 on death |
| `+0x134` | int32 | max HP (320 at time of logging) | ✅ |
| `+0x148` | int32 | posture **remaining** | ✅ see below |
| `+0x14C` | int32 | max posture (120 at time of logging) | ✅ |

Position (x, y, z floats): `PhysModule + 0x80/0x84/0x88`. y is likely height (unverified).

## Observed behavior (2026-10-12, vs. Yamauchi, player HP max 320)

**Posture counts down.** 120 = no posture damage; it decreases on hits and regenerates up to max.
On-screen bar is the inverse. Posture damage taken = `max(0, prev - curr)`.

| Event | HP | Posture |
|---|---|---|
| Hit (unguarded) | 224 → 144 | 120 → 84 |
| Hit (guarded) | — | 120 → 85 |
| Hit (guarded) | — | 97 → 83 |
| Hit (unguarded) | 144 → 96 | 83 → 41 |
| Healing gourd | 96 → 224 (+128) | — |

**Posture regeneration:** starts ~2.6–3.2 s after a hit, then +1 per 50–100 ms.
Rate was ~15/s at HP 144 and ~11/s at HP 96 (regen slows at low HP, matching game mechanics).
Regen is continuous, so rewards must use only decreases (damage), never increases.

**Death:** HP reads 0 immediately. About 10 s later the object is freed and the old address reads
garbage (e.g. hp = -1516326856, max = 32756). Treat `max_hp <= 0` or `hp < 0` as "object invalid /
loading" and re-resolve the pointer.

**Mirror copy:** a second structure (e.g. at a different heap address) holds HP at the same layout
but posture shifted by 4 bytes. Ignore it; use the object above.
