"""Read Sekiro game state from process memory.

Offsets are for Sekiro v1.06 (see docs/game_version.md) and documented in docs/memory_map.md.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
from dataclasses import dataclass

PROCESS_NAME = "sekiro.exe"
MODULE_BASE = 0x140000000

# Pointer chain: [[[[MODULE_BASE + WORLD_CHR_MAN] + PLAYER_INS] + MODULE_BAG] + DATA_MODULE]
WORLD_CHR_MAN = 0x3D7A1E0
PLAYER_INS = 0x88
MODULE_BAG = 0x1FF8
DATA_MODULE = 0x18
PHYS_MODULE = 0x68

DATA_MODULE_VTABLE = 0x142A8BE18

# Offsets inside the data module
HP, HP_MAX = 0x130, 0x134
POSTURE, POSTURE_MAX = 0x148, 0x14C  # posture counts DOWN from max as damage is taken

# Offset inside the physics module
POSITION = 0x80  # 3 floats: x, y, z

_PROCESS_VM_READ = 0x0010
_PROCESS_QUERY_INFORMATION = 0x0400

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.OpenProcess.restype = wt.HANDLE
_k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
_k32.ReadProcessMemory.restype = wt.BOOL
_k32.CloseHandle.argtypes = [wt.HANDLE]
_k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
_STILL_ACTIVE = 259


def find_pid(name: str = PROCESS_NAME) -> int | None:
    out = subprocess.run(
        ["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
        capture_output=True, text=True,
    ).stdout
    for line in out.splitlines():
        fields = [f.strip('"') for f in line.split(",")]
        if len(fields) > 1 and fields[0].lower() == name.lower():
            return int(fields[1])
    return None


class ProcessMemory:
    """Read-only access to another process's memory."""

    def __init__(self, pid: int):
        self.pid = pid
        self.handle = _k32.OpenProcess(_PROCESS_VM_READ | _PROCESS_QUERY_INFORMATION, False, pid)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), f"OpenProcess failed for pid {pid}")

    def close(self) -> None:
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None

    def is_alive(self) -> bool:
        code = wt.DWORD()
        return bool(_k32.GetExitCodeProcess(self.handle, ctypes.byref(code))) and code.value == _STILL_ACTIVE

    def read(self, addr: int, size: int) -> bytes | None:
        if not addr:
            return None
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        if not _k32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)) or got.value != size:
            return None
        return buf.raw

    def u64(self, addr: int) -> int | None:
        b = self.read(addr, 8)
        return struct.unpack("<Q", b)[0] if b else None


@dataclass(frozen=True)
class PlayerState:
    hp: int
    hp_max: int
    posture: int      # remaining posture; decreases when hit, 0 = posture broken
    posture_max: int
    x: float
    y: float
    z: float

    @property
    def dead(self) -> bool:
        return self.hp <= 0


class SekiroMemory:
    """Attach to a running Sekiro and read player state.

    Pointers are re-resolved on every read, so the player object moving on death/reload is handled.
    `read_player()` returns None whenever there is no valid player (main menu, loading screen).
    """

    def __init__(self, pid: int | None = None):
        pid = pid or find_pid()
        if pid is None:
            raise RuntimeError(f"{PROCESS_NAME} is not running")
        self.mem = ProcessMemory(pid)

    def close(self) -> None:
        self.mem.close()

    def __enter__(self) -> "SekiroMemory":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _modules(self) -> tuple[int, int] | None:
        m = self.mem
        world = m.u64(MODULE_BASE + WORLD_CHR_MAN)
        player = m.u64(world + PLAYER_INS) if world else None
        bag = m.u64(player + MODULE_BAG) if player else None
        if not bag:
            return None
        data, phys = m.u64(bag + DATA_MODULE), m.u64(bag + PHYS_MODULE)
        if not data or not phys or m.u64(data) != DATA_MODULE_VTABLE:
            return None
        return data, phys

    def read_player(self) -> PlayerState | None:
        mods = self._modules()
        if mods is None:
            return None
        data, phys = mods
        stats = self.mem.read(data + HP, POSTURE_MAX + 4 - HP)
        pos = self.mem.read(phys + POSITION, 12)
        if stats is None or pos is None:
            return None
        hp, hp_max = struct.unpack_from("<ii", stats, 0)
        posture, posture_max = struct.unpack_from("<ii", stats, POSTURE - HP)
        if hp_max <= 0 or posture_max <= 0 or not (0 <= hp <= hp_max):
            return None
        return PlayerState(hp, hp_max, posture, posture_max, *struct.unpack("<fff", pos))

    def in_game(self) -> bool:
        return self.read_player() is not None
