"""Optional system-output loopback worker. Never opens a microphone device."""
import json
import sys
import time
import wave
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'.deps'))
import numpy as np
import soundcard as sc

out, stop = Path(sys.argv[1]), Path(sys.argv[2])
speaker = sc.default_speaker()
device = sc.get_microphone(id=speaker.id, include_loopback=True)
if not device.isloopback:
    raise SystemExit("Refusing a non-loopback audio device")
out.parent.mkdir(parents=True, exist_ok=True)
print(f"System output: {speaker.name}", flush=True)
total = 0
with out.open('wb') as raw, wave.open(raw, 'wb') as wav, device.recorder(samplerate=48000, channels=2) as rec:
    wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(48000)
    while not stop.exists():
        data = rec.record(numframes=None)
        if not len(data):
            time.sleep(0.01)
            continue
        wav.writeframes((np.clip(data,-1,1)*32767).astype('<i2').tobytes())
        raw.flush()
        total += len(data)
        status = {'frames':total, 'end_time':time.time(), 'device':speaker.name, 'loopback':True}
        tmp = out.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(status))
        tmp.replace(out.with_suffix('.json'))
