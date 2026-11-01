"""Virtual Xbox 360 controller for sending inputs to Sekiro.

Requires the ViGEmBus driver (installed once, admin) and `pip install vgamepad`.
Button names follow Sekiro's default controller layout; verify in-game if bindings were changed.
"""
from __future__ import annotations

import threading
import time
from collections import deque

import vgamepad as vg

_B = vg.XUSB_BUTTON

# Sekiro default controller bindings (Xbox layout)
BUTTONS = {
    "attack": _B.XUSB_GAMEPAD_RIGHT_SHOULDER,    # RB
    "guard": _B.XUSB_GAMEPAD_LEFT_SHOULDER,      # LB: tap = deflect, hold = guard
    "jump": _B.XUSB_GAMEPAD_A,
    "dodge": _B.XUSB_GAMEPAD_B,                  # tap = step dodge, hold = sprint
    "item": _B.XUSB_GAMEPAD_X,                   # use quick item (e.g. healing gourd)
    "interact": _B.XUSB_GAMEPAD_Y,
    "lock_on": _B.XUSB_GAMEPAD_RIGHT_THUMB,      # R3 click
    "crouch": _B.XUSB_GAMEPAD_LEFT_THUMB,        # L3 click
    "start": _B.XUSB_GAMEPAD_START,
    "dpad_up": _B.XUSB_GAMEPAD_DPAD_UP,
    "dpad_down": _B.XUSB_GAMEPAD_DPAD_DOWN,
    "dpad_left": _B.XUSB_GAMEPAD_DPAD_LEFT,
    "dpad_right": _B.XUSB_GAMEPAD_DPAD_RIGHT,
}
TRIGGERS = {"prosthetic": "right", "grapple": "left"}  # RT, LT

DEFAULT_TAP_S = 0.05  # 3 frames at 60 FPS


class Gamepad:
    """Thread-safe wrapper around a virtual Xbox 360 controller.

    `tap()` is non-blocking: the button is pressed now and released by a timer, so a fixed-rate
    control loop is not stalled.
    """

    def __init__(self, connect_wait_s: float = 1.0):
        self._pad = vg.VX360Gamepad()
        self._lock = threading.Lock()
        self._timers: dict[str, threading.Timer] = {}
        self.trace_enabled=False
        self._events=deque(maxlen=4096)
        self.release_all()
        time.sleep(connect_wait_s)  # give Windows/the game time to see the new controller

    def _set(self, name: str, down: bool) -> None:
        if name in BUTTONS:
            (self._pad.press_button if down else self._pad.release_button)(button=BUTTONS[name])
        elif name in TRIGGERS:
            value = 1.0 if down else 0.0
            if TRIGGERS[name] == "right":
                self._pad.right_trigger_float(value_float=value)
            else:
                self._pad.left_trigger_float(value_float=value)
        else:
            raise KeyError(f"unknown input {name!r}; known: {sorted(BUTTONS) + sorted(TRIGGERS)}")

    def _cancel_timer(self, name: str) -> None:
        timer = self._timers.pop(name, None)
        if timer:
            timer.cancel()

    def press(self, name: str) -> None:
        """Hold a button until release()."""
        with self._lock:
            self._cancel_timer(name)
            self._set(name, True)
            self._pad.update()
            if self.trace_enabled:self._events.append(dict(monotonic=time.perf_counter(),button=name,down=True))

    def release(self, name: str) -> None:
        with self._lock:
            self._cancel_timer(name)
            self._set(name, False)
            self._pad.update()
            if self.trace_enabled:self._events.append(dict(monotonic=time.perf_counter(),button=name,down=False))

    def drain_events(self):
        with self._lock:
            events=list(self._events);self._events.clear()
        return events

    def tap(self, name: str, hold_s: float = DEFAULT_TAP_S) -> None:
        """Press now, release after hold_s seconds without blocking the caller."""
        with self._lock:
            self._cancel_timer(name)
            self._set(name,True);self._pad.update()
            if self.trace_enabled:self._events.append(dict(monotonic=time.perf_counter(),button=name,down=True))
            # A canceled callback can already be waiting for the lock. It must
            # not release a newer tap/hold that replaced it.
            def release_current():
                with self._lock:
                    if self._timers.get(name) is not timer:return
                    self._timers.pop(name,None)
                    self._set(name,False);self._pad.update()
                    if self.trace_enabled:self._events.append(dict(monotonic=time.perf_counter(),button=name,down=False))
            timer=threading.Timer(hold_s,release_current)
            timer.daemon=True
            self._timers[name] = timer
            timer.start()

    def move(self, x: float, y: float) -> None:
        """Left stick in [-1, 1]; y = +1 is forward. (0, 0) stops."""
        with self._lock:
            self._pad.left_joystick_float(x_value_float=max(-1.0, min(1.0, x)), y_value_float=max(-1.0, min(1.0, y)))
            self._pad.update()

    def look(self, x: float, y: float) -> None:
        """Right stick (camera) in [-1, 1]. (0, 0) stops."""
        with self._lock:
            self._pad.right_joystick_float(x_value_float=max(-1.0, min(1.0, x)), y_value_float=max(-1.0, min(1.0, y)))
            self._pad.update()

    def release_all(self) -> None:
        with self._lock:
            for name in list(self._timers):
                self._cancel_timer(name)
            self._pad.reset()
            self._pad.update()

    def close(self) -> None:
        self.release_all()

    def __enter__(self) -> "Gamepad":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
