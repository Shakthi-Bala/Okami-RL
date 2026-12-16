"""Keep the PC and display awake until a Unix-epoch deadline (Windows SetThreadExecutionState).

Usage: python scripts/keep_awake.py <deadline-epoch>
Useful for standalone evaluations; supervise_tutorial.py already prevents sleep during its own budget.
"""
import ctypes, sys, time
deadline = float(sys.argv[1])
ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
k32 = ctypes.WinDLL("kernel32")
while time.time() < deadline:
    k32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
    time.sleep(60)
k32.SetThreadExecutionState(ES_CONTINUOUS)
