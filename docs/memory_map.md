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

Position (x, y, z floats): `PhysModule + 0x80/0x84/0x88`. y is height (verified: rises on jump).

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

### Lock-on target ✅ (2026-10-17)

```
LockOnMan = [sekiro.exe + 0x3D78058]          # vtable 0x142A1D678; object moves on death/reload
handle    = (uint32)[LockOnMan + 0x28]        # 0xFFFFFFFF when not locked on
ChrSet    = [WorldChrMan + 0x31B0]            # block holding ChrIns pointers for all loaded characters
ChrIns    = the pointer in ChrSet[0:0x4000] whose ChrIns+0x08 == handle (entries irregularly spaced)
```

- **Character handle** = uint32 at `ChrIns + 0x08`. Stable per character across area reloads.
  Format `0x1000GGII`-ish: middle digits are a group (`0x8xxx` area enemies, `0xCxxx` incl. Yamauchi,
  `0x50000` player). Player `0x10050000`, Leader Yamauchi `0x1000C01F`.
- ⚠️ An earlier version read the handle at `WorldChrMan + 0xC978`. That worked for one session only:
  after a death, WorldChrMan was reallocated (new address, different layout) and `+0xC978` held
  garbage. The static `LockOnMan` pointer survived two death/reload cycles. Verified on Yamauchi and
  on 6 different soldiers (`0x1000C018`/`19`/`1A`/`1B`/`1C`/`17`).
- `WorldChrMan + 0xAEA8` / `+0xAF38` held Yamauchi's handle while he was loaded (active-enemy list?).
- Cold handle lookup ~1.6 ms (cached afterwards); player + target read ~73 µs per step.
- Verified end to end: while locked on, a landed hit read 873 → 793 HP, 165 → 135 posture.

### Enemy action ID ✅ (2026-10-17) — "which attack is coming"

```
ActionModule = [ModuleBag + 0x80]
action_id    = (int32)[ActionModule + 0xC8]
```

From a 5-minute autonomous bot run vs. the soldier group (3,584 frames at 20 Hz, 50 hits taken):

- **3000-series values are attacks** (FromSoft TAE convention `a000_003000`...). A `1e8` prefix
  (e.g. `100003000`, `100003076`) appears to mark a variant of the same move.
- **46 / 50 hits** on the player had an enemy within 4.5 units in a 3000-series action.
- Attack ID start → hit landing: **median 729 ms** (range 100–1509 ms). Enough warning to learn deflects.
- Values hold for the whole move: `3000` ≈ 0.50 s, `3012` ≈ 0.89 s. Non-attack values seen: `405001-405010`
  (movement, ~1.2–1.5 s), `8010`/`8400`/`8501`/`8700` (guard/hit reactions), `40000` (idle, ~5 s), `710`.
- For the **player**, the same field is a fast-cycling animation-event slot (`299200` idle, flickers to
  `790010`, `201011`, `216000`… for ~10 ms). Not a usable "current animation" for the player.

Same module, other player fields found while searching:
- `ActionModule + 0x10` (uint32): **input-request bitmask**, set 12–19 ms after a virtual button press
  (jump `0x10`, dodge `0x10000020`, guard `0x4`, crouch `0x8000`). True input latency ≈ 1 frame.
- `ActionModule + 0x50/0x70/0x90/0xB0`: four begin/end/capacity vectors (allocator at the preceding
  qword) holding animation requests. Usually empty; slot 0 keeps the last request (e.g. jump phases
  `201001 → 201011 → 201050 → 201040`, crouch `216000`/`216100`).

TODO: a stable "current animation" for the player (not needed for the agent, which knows its own actions).

### Writing memory (teleport) ✅

`PhysModule + 0x80` (x, y, z) is writable: the player moves instantly and stays. Right after a respawn
the first 1–2 writes may not stick (position reads back as the idol); retry until it does.
Soldier zone stand point used by the bot: `(-197.6, -46.0, 275.5)`.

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
