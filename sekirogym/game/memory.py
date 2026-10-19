"""Read Sekiro game state from process memory.

Offsets are for Sekiro v1.06 (see docs/game_version.md) and documented in docs/memory_map.md.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import struct
from dataclasses import dataclass

PROCESS_NAME = "sekiro.exe"
MODULE_BASE = 0x140000000

# Pointer chain: [[[[MODULE_BASE + WORLD_CHR_MAN] + PLAYER_INS] + MODULE_BAG] + DATA_MODULE]
WORLD_CHR_MAN = 0x3D7A1E0
PLAYER_INS = 0x88
MODULE_BAG = 0x1FF8
DATA_MODULE = 0x18
PHYS_MODULE = 0x68
ACTION_MODULE = 0x80
ACTION_ID = 0xC8  # int32 in the action module. Enemies: current action/animation ID, held for the whole
                  # move (3000-series = attacks). Player: a fast-cycling event slot, not a stable ID.

DATA_MODULE_VTABLE = 0x142A8BE18
PLAYER_INS_VTABLE = 0x142A2B338
ENEMY_INS_VTABLE = 0x142A27F28

# Offsets inside a ChrIns (player or enemy)
CHR_HANDLE = 0x08  # uint32, stable per character (e.g. player 0x10050000, Leader Yamauchi 0x1000C01F)

# Lock-on: [[MODULE_BASE + LOCK_ON_MAN] + LOCK_TARGET] = uint32 handle of the locked-on character
LOCK_ON_MAN = 0x3D78058
LOCK_ON_MAN_VTABLE = 0x142A1D678
LOCK_TARGET = 0x28
NO_TARGET = 0xFFFFFFFF

# Character list, relative to WorldChrMan
CHR_SET = 0x31B0            # pointer to a block holding ChrIns pointers for all loaded characters
CHR_SET_BYTES = 0x4000      # block size to scan; entries are irregularly spaced (seen up to +0x2060)

# Offsets inside the data module
HP, HP_MAX = 0x130, 0x134
POSTURE, POSTURE_MAX = 0x148, 0x14C  # posture counts DOWN from max as damage is taken

# Offset inside the physics module
POSITION = 0x80  # 3 floats: x, y, z

_PROCESS_VM_OPERATION = 0x0008
_PROCESS_VM_READ = 0x0010
_PROCESS_VM_WRITE = 0x0020
_PROCESS_QUERY_INFORMATION = 0x0400

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.OpenProcess.restype = wt.HANDLE
_k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
_k32.ReadProcessMemory.restype = wt.BOOL
_k32.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
_k32.WriteProcessMemory.restype = wt.BOOL
_k32.CloseHandle.argtypes = [wt.HANDLE]
_k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
_STILL_ACTIVE = 259

class _MemoryRegion(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("allocation", ctypes.c_void_p),
                ("allocation_protect", wt.DWORD), ("partition", wt.WORD),
                ("size", ctypes.c_size_t), ("state", wt.DWORD),
                ("protect", wt.DWORD), ("kind", wt.DWORD)]

_k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(_MemoryRegion), ctypes.c_size_t]
_k32.VirtualQueryEx.restype = ctypes.c_size_t


def find_pid(name: str = PROCESS_NAME) -> int | None:
    """Enumerate processes directly; does not depend on tasklist/PATH/localization."""
    class Entry(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("usage", wt.DWORD), ("pid", wt.DWORD),
                    ("heap", ctypes.c_size_t), ("module", wt.DWORD), ("threads", wt.DWORD),
                    ("parent", wt.DWORD), ("priority", wt.LONG), ("flags", wt.DWORD),
                    ("exe", wt.WCHAR * 260)]

    _k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    _k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    _k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(Entry)]
    _k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(Entry)]
    snapshot = _k32.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        entry = Entry()
        entry.size = ctypes.sizeof(entry)
        found = _k32.Process32FirstW(snapshot, ctypes.byref(entry))
        while found:
            if entry.exe.casefold() == name.casefold():
                return int(entry.pid)
            found = _k32.Process32NextW(snapshot, ctypes.byref(entry))
        return None
    finally:
        _k32.CloseHandle(snapshot)


class ProcessMemory:
    """Access to another process's memory. Read-only unless writable=True."""

    def __init__(self, pid: int, writable: bool = False):
        self.pid = pid
        self.writable = writable
        access = _PROCESS_VM_READ | _PROCESS_QUERY_INFORMATION
        if writable:
            access |= _PROCESS_VM_WRITE | _PROCESS_VM_OPERATION
        self.handle = _k32.OpenProcess(access, False, pid)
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

    def write(self, addr: int, data: bytes) -> bool:
        if not self.writable:
            raise PermissionError("ProcessMemory opened read-only; pass writable=True")
        if not addr:
            return False
        done = ctypes.c_size_t()
        return bool(_k32.WriteProcessMemory(self.handle, ctypes.c_void_p(addr), data, len(data), ctypes.byref(done))) \
            and done.value == len(data)


@dataclass(frozen=True)
class CharacterState:
    handle: int
    hp: int
    hp_max: int
    posture: int      # remaining posture; decreases when hit, 0 = posture broken
    posture_max: int
    x: float
    y: float
    z: float
    action_id: int = -1  # see ACTION_ID; meaningful for enemies

    @property
    def dead(self) -> bool:
        return self.hp <= 0

    @property
    def attacking(self) -> bool:
        """Enemy is in a 3000-series (attack) action. A 1e8 prefix marks a variant of the same move."""
        return 3000 <= self.action_id % 100_000_000 < 4000


PlayerState = CharacterState


class SekiroMemory:
    """Attach to a running Sekiro and read player and lock-on target state.

    Pointers are re-resolved on every read, so objects moving on death/reload are handled.
    `read_player()` returns None whenever there is no valid player (main menu, loading screen);
    `read_target()` returns None when nothing is locked on.
    """

    def __init__(self, pid: int | None = None, writable: bool = False):
        pid = pid or find_pid()
        if pid is None:
            raise RuntimeError(f"{PROCESS_NAME} is not running")
        self.mem = ProcessMemory(pid, writable=writable)
        self._chr_cache: dict[int, int] = {}  # handle -> ChrIns address

    def close(self) -> None:
        self.mem.close()

    def __enter__(self) -> "SekiroMemory":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _world(self) -> int | None:
        return self.mem.u64(MODULE_BASE + WORLD_CHR_MAN)

    def _chr_header(self, chr_ins: int) -> tuple[int, int] | None:
        """(vtable, handle) of a ChrIns, or None if unreadable."""
        b = self.mem.read(chr_ins, CHR_HANDLE + 4)
        return (struct.unpack_from("<Q", b, 0)[0], struct.unpack_from("<I", b, CHR_HANDLE)[0]) if b else None

    def _read_chr(self, chr_ins: int | None) -> CharacterState | None:
        m = self.mem
        if not chr_ins:
            return None
        header = self._chr_header(chr_ins)
        bag = m.u64(chr_ins + MODULE_BAG)
        if header is None or not bag:
            return None
        data, phys = m.u64(bag + DATA_MODULE), m.u64(bag + PHYS_MODULE)
        if not data or not phys or m.u64(data) != DATA_MODULE_VTABLE:
            return None
        stats = m.read(data + HP, POSTURE_MAX + 4 - HP)
        pos = m.read(phys + POSITION, 12)
        if stats is None or pos is None:
            return None
        hp, hp_max = struct.unpack_from("<ii", stats, 0)
        posture, posture_max = struct.unpack_from("<ii", stats, POSTURE - HP)
        if hp_max <= 0 or posture_max <= 0 or not (0 <= hp <= hp_max):
            return None
        action = m.u64(bag + ACTION_MODULE)
        raw = m.read(action + ACTION_ID, 4) if action else None
        action_id = struct.unpack("<i", raw)[0] if raw else -1
        return CharacterState(header[1], hp, hp_max, posture, posture_max, *struct.unpack("<fff", pos), action_id)

    def read_player(self) -> CharacterState | None:
        world = self._world()
        return self._read_chr(self.mem.u64(world + PLAYER_INS)) if world else None

    def target_handle(self) -> int | None:
        """Handle of the locked-on character, or None when not locked on."""
        lock = self.mem.u64(MODULE_BASE + LOCK_ON_MAN)
        if not lock or self.mem.u64(lock) != LOCK_ON_MAN_VTABLE:
            return None
        b = self.mem.read(lock + LOCK_TARGET, 4)
        h = struct.unpack("<I", b)[0] if b else NO_TARGET
        return None if h == NO_TARGET else h

    def find_chr(self, handle: int) -> int | None:
        """Resolve a character handle to its ChrIns address via the WorldChrMan character set."""
        cached = self._chr_cache.get(handle)
        if cached and self._chr_header(cached) in ((ENEMY_INS_VTABLE, handle), (PLAYER_INS_VTABLE, handle)):
            return cached
        self._chr_cache.pop(handle, None)
        world = self._world()
        arr = self.mem.u64(world + CHR_SET) if world else None
        block = self.mem.read(arr, CHR_SET_BYTES) if arr else None
        block = block or b""
        candidates = {q for (q,) in struct.iter_unpack("<Q", block) if 0x10000 < q < 0x7FFFFFFFFFFF}
        for chr_ins in candidates:
            header = self._chr_header(chr_ins)
            if header and header[0] in (ENEMY_INS_VTABLE, PLAYER_INS_VTABLE) and header[1] == handle:
                self._chr_cache[handle] = chr_ins
                return chr_ins
        # Pause-menu allocations can leave the short legacy character block incomplete.
        # Cold lookup fallback: inspect readable private memory near the live player,
        # matching both the character vtable and handle, then validate the stats module.
        player = self.player_ins()
        if not player:
            return None
        signature = struct.pack("<QI", ENEMY_INS_VTABLE, handle)
        cursor, limit = max(0x10000, player-0x4000000), player+0x4000000
        matches = []
        while cursor < limit:
            region = _MemoryRegion()
            if not _k32.VirtualQueryEx(self.mem.handle, ctypes.c_void_p(cursor), ctypes.byref(region), ctypes.sizeof(region)):
                break
            end = min(limit, region.base+region.size)
            if end <= cursor:
                break
            if region.state == 0x1000 and region.kind == 0x20000 and not region.protect & 0x101:
                for start in range(cursor, end, 0x100000):
                    raw = self.mem.read(start, min(0x100000+16, end-start))
                    if not raw:
                        continue
                    offset = raw.find(signature)
                    while offset >= 0:
                        address = start+offset
                        state = self._read_chr(address)
                        if state and state.handle == handle:
                            matches.append((state.action_id < 0, address))
                        offset = raw.find(signature, offset+1)
            cursor = end
        if matches:
            address = min(matches)[1]
            self._chr_cache[handle] = address
            return address
        return None

    def read_chr_by_handle(self, handle: int) -> CharacterState | None:
        return self._read_chr(self.find_chr(handle))

    def read_target(self) -> CharacterState | None:
        """State of the locked-on character (e.g. the boss), or None when not locked on."""
        handle = self.target_handle()
        return self.read_chr_by_handle(handle) if handle is not None else None

    def in_game(self) -> bool:
        return self.read_player() is not None

    def player_ins(self) -> int | None:
        world = self._world()
        return self.mem.u64(world + PLAYER_INS) if world else None

    def _module(self, chr_ins: int | None, offset: int) -> int | None:
        bag = self.mem.u64(chr_ins + MODULE_BAG) if chr_ins else None
        return self.mem.u64(bag + offset) if bag else None

    def enemies(self) -> list[int]:
        """ChrIns addresses of all loaded enemy characters."""
        world = self._world()
        arr = self.mem.u64(world + CHR_SET) if world else None
        block = self.mem.read(arr, CHR_SET_BYTES) if arr else None
        if not block:
            return []
        out = []
        for q in {q for (q,) in struct.iter_unpack("<Q", block) if 0x10000 < q < 0x7FFFFFFFFFFF}:
            header = self._chr_header(q)
            if header and header[0] == ENEMY_INS_VTABLE:
                self._chr_cache[header[1]] = q
                out.append(q)
        return out

    def set_hp_posture(self, chr_ins: int | None, hp: int | None = None, posture: int | None = None) -> bool:
        """Overwrite a character's HP and/or remaining posture (requires writable=True)."""
        data = self._module(chr_ins, DATA_MODULE)
        if not data or self.mem.u64(data) != DATA_MODULE_VTABLE:
            return False
        ok = True
        if hp is not None:
            ok &= self.mem.write(data + HP, struct.pack("<i", hp))
        if posture is not None:
            ok &= self.mem.write(data + POSTURE, struct.pack("<i", posture))
        return ok

    def set_position(self, chr_ins: int | None, x: float, y: float, z: float) -> bool:
        """Teleport a character (requires writable=True). Use positions on known ground."""
        phys = self._module(chr_ins, PHYS_MODULE)
        return self.mem.write(phys + POSITION, struct.pack("<fff", x, y, z)) if phys else False

    def set_player_position(self, x: float, y: float, z: float) -> bool:
        """Teleport the player (requires writable=True). Use a position the player has stood on before."""
        return self.set_position(self.player_ins(), x, y, z)
