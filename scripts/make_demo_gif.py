"""Turn a record_demo.py recording into a README GIF with a live memory-readout HUD.

    python scripts/make_demo_gif.py recordings/demo1 27.5 40.0 docs/media/demo.gif
"""
import os
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # pickled states reference sekirogym classes

W, H, GIF_FPS = 800, 450, 10
OUT_W = int(sys.argv[5]) if len(sys.argv) > 5 else 640  # final GIF width
FONT_DIR = Path(os.environ["SYSTEMROOT"]) / "Fonts"
BOLD = ImageFont.truetype(str(FONT_DIR / "segoeuib.ttf"), 15)
REG = ImageFont.truetype(str(FONT_DIR / "segoeui.ttf"), 13)
MONO = ImageFont.truetype(str(FONT_DIR / "consola.ttf"), 13)
INK, MUTED, PANEL = (240, 239, 236), (195, 194, 183), (20, 20, 19, 190)
HP_C, POSTURE_C, ATTACK_C = (57, 135, 229), (235, 161, 0), (227, 73, 72)


def bar(d, x, y, w, frac, color, label, value):
    d.text((x, y - 1), label, font=REG, fill=MUTED)
    bx = x + 92
    d.rounded_rectangle((bx, y + 3, bx + w, y + 13), radius=4, fill=(60, 60, 57))
    if frac > 0:
        d.rounded_rectangle((bx, y + 3, bx + max(8, int(w * min(frac, 1.0))), y + 13), radius=4, fill=color)
    d.text((bx + w + 8, y - 1), value, font=MONO, fill=INK)


def hud(img, s):
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle((10, 10, 352, 168), radius=10, fill=PANEL)
    d.text((22, 18), "Live game memory (what the agent sees)", font=BOLD, fill=INK)
    me, tg = s["me"], s["target"]
    y = 46
    d.text((22, y), "Bot", font=BOLD, fill=INK); y += 20
    if me:
        bar(d, 22, y, 150, me.hp / me.hp_max, HP_C, "HP", f"{me.hp}/{me.hp_max}"); y += 18
        bar(d, 22, y, 150, 1 - me.posture / me.posture_max, POSTURE_C, "Posture dmg", f"{me.posture_max - me.posture}/{me.posture_max}")
    y = 106
    d.text((22, y), f"Lock-on target  {tg.handle:#x}" if tg else "Lock-on target  none", font=BOLD, fill=INK); y += 20
    if tg:
        bar(d, 22, y, 150, tg.hp / tg.hp_max, HP_C, "HP", f"{tg.hp}/{tg.hp_max}"); y += 18
        bar(d, 22, y, 150, 1 - tg.posture / tg.posture_max, POSTURE_C, "Posture dmg", f"{tg.posture_max - tg.posture}/{tg.posture_max}")
    if s["attack"] is not None:
        d.rounded_rectangle((W - 262, 10, W - 10, 46), radius=10, fill=(*ATTACK_C, 220))
        d.text((W - 250, 18), f"ENEMY ATTACK  action_id {s['attack']}", font=BOLD, fill=(255, 255, 255))
    elif tg and tg.dead:
        d.rounded_rectangle((W - 150, 10, W - 10, 46), radius=10, fill=(12, 163, 12, 220))
        d.text((W - 136, 18), "DEATHBLOW", font=BOLD, fill=(255, 255, 255))
    d.rounded_rectangle((10, H - 34, 520, H - 10), radius=8, fill=PANEL)
    d.text((20, H - 31), "Autonomous scripted bot  ·  Python -> virtual Xbox pad  ·  no screen parsing", font=REG, fill=MUTED)


def main():
    if len(sys.argv) < 5 or sys.argv[1] in ("-h", "--help"):
        sys.exit(f"usage: python {Path(__file__).name} RECORDING START_S END_S OUT.gif [WIDTH]")
    rec, t0, t1, out = Path(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4])
    with open(rec.with_suffix(".pkl"), "rb") as f:
        meta = pickle.load(f)
    fps, states = meta["fps"], meta["states"]
    cap = cv2.VideoCapture(str(rec.with_suffix(".mp4")))
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        n = 0
        t = t0
        while t < t1:
            i = int(round(t * fps))
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = cap.read()
            if not ok:
                break
            img = Image.fromarray(cv2.cvtColor(cv2.resize(frame, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
            hud(img, states[min(i, len(states) - 1)])
            img.save(f"{tmp}/f{n:04d}.png")
            n += 1
            t += 1 / GIF_FPS
        palette = f"{tmp}/palette.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(GIF_FPS), "-i", f"{tmp}/f%04d.png",
                        "-vf", f"scale={OUT_W}:-1:flags=lanczos,hqdn3d=3:3:8:8,palettegen=max_colors=96:stats_mode=diff", palette], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(GIF_FPS), "-i", f"{tmp}/f%04d.png",
                        "-i", palette, "-lavfi", f"[0:v]scale={OUT_W}:-1:flags=lanczos,hqdn3d=3:3:8:8[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle",
                        "-loop", "0", str(out)], check=True)
    print(f"{n} frames -> {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
