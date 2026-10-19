"""Capture the game window to a local media file; no inputs or memory writes."""
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cv2
import dxcam
from sekirogym.capture.recorder import sekiro_region

region = sekiro_region()
if not region:
    raise SystemExit("Sekiro window is not visible")
camera = dxcam.create(output_color="BGR")
for _ in range(30):
    frame = camera.grab(region=region)
    if frame is not None:
        out = Path(sys.argv[1])
        out.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out), frame)
        print(str(out), flush=True)
        break
    time.sleep(0.1)
else:
    raise SystemExit("No game frame captured")
