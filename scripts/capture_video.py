"""Record the Sekiro window to MP4 until a stop file appears. Per-frame wall-clock times go to <out>.times.npy.

    python scripts/capture_video.py recordings/fight.mp4 recordings/fight.stop [fps]
Runs as its own process so a native capture crash can't take down the caller.
"""
import sys
import time
from pathlib import Path

import cv2
import dxcam
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sekirogym.capture.recorder import sekiro_region  # noqa: E402


def main() -> None:
    out, stop = Path(sys.argv[1]), Path(sys.argv[2])
    fps = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    ready = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    out.parent.mkdir(parents=True, exist_ok=True)
    region = None
    while region is None:
        if stop.exists():
            return
        region = sekiro_region()
        time.sleep(0.5)
    w, h = region[2] - region[0], region[3] - region[1]
    cam = dxcam.create(output_color="BGR")
    cam.start(region=region, target_fps=fps)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    if not writer.isOpened():
        cam.stop()
        raise RuntimeError('Video writer could not open')
    times = []
    print(f"[capture] recording {w}x{h} @ {fps} fps -> {out}", flush=True)
    if ready:
        ready.write_text('recording')
    try:
        while not stop.exists():
            frame = cam.get_latest_frame()
            times.append(time.time())
            writer.write(frame)
    finally:
        cam.stop()
        writer.release()
        np.save(out.with_suffix(".times.npy"), np.array(times))
        print(f"[capture] stopped: {len(times)} frames", flush=True)


if __name__ == "__main__":
    main()
