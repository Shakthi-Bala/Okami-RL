# Memory Map (Sekiro v1.06)

Verified values only. See [game_version.md](game_version.md) for the pinned build.

## Stable pointer path to the player ✅

Verified across 3 deaths + respawns (objects reallocated; chain followed with no rescan) and across a
full game restart (new process, 2026-10-17). `sekiro.exe` loaded at `0x140000000` in both sessions.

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

## Enemies / bosses

Enemies use the same data module class (vtable `0x142A8BE18`), so HP/posture offsets are identical.
Their ChrIns vtable is `0x142A27F28` (player's PlayerIns is `0x142A2B338`).
~68 characters were loaded in the Ashina Outskirts area around Yamauchi.

**Stable path from WorldChrMan to a specific enemy: TODO.** `[WorldChrMan+0x31A0]` points into a
linked structure (3-qword nodes) that contains some enemy ChrIns pointers, but Yamauchi was not in
the first entries walked. Enemy memory is reused after the player dies, so a path is required.

### Leader Yamauchi (mini-boss, 2 deathblows), 2026-10-12

| Event | HP (max 1113) | Posture (max 180) |
|---|---|---|
| Player hit lands | −80 | −30 |
| Player hit blocked by Yamauchi | — | −30 |
| Posture reaches 0 → deathblow | 793 → **1** | 0 |
| ~4 s later, second life | 1 → **1113** (full) | 0 → **180** (full) |

Phase/life transitions show up as HP jumping from ~1 back to max. Posture uses the same
countdown convention as the player.

**Mirror copy:** a second structure (e.g. at a different heap address) holds HP at the same layout
but posture shifted by 4 bytes. Ignore it; use the object above.
