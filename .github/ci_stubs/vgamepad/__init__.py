"""CI stand-in for vgamepad: no ViGEmBus driver on CI runners."""
class _Flags:
    def __getattr__(self, name): return abs(hash(name)) % 65536
XUSB_BUTTON = _Flags()
class VX360Gamepad:
    def __init__(self, *a, **k): raise RuntimeError('No virtual controller on CI')
