"""Optional system-output loopback worker. Never opens a microphone device."""
import json
import collections
import faulthandler
import sys
import time
import wave
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'.deps'))
import numpy as np
import soundcard as sc
faulthandler.enable()

out, stop = Path(sys.argv[1]), Path(sys.argv[2])
speaker = sc.default_speaker()
device = sc.get_microphone(id=speaker.id, include_loopback=True)
if not device.isloopback:
    raise SystemExit("Refusing a non-loopback audio device")
out.parent.mkdir(parents=True, exist_ok=True)
print(f"System output: {speaker.name}", flush=True)
total = 0
chunks = collections.deque()
buffered = 0
last_write = 0
with device.recorder(samplerate=48000, channels=2) as rec:
    while not stop.exists():
        data = rec.record(numframes=None)
        if not len(data):
            time.sleep(0.01)
            continue
        data = data[-12*48000:]
        chunks.append(data)
        buffered += len(data)
        while len(chunks)>1 and buffered-len(chunks[0])>=12*48000:
            buffered -= len(chunks.popleft())
        total += len(data)
        if time.monotonic()-last_write<1:
            continue
        last_write = time.monotonic()
        # Only the recent twelve seconds are retained, regardless of run length.
        pcm = (np.clip(np.concatenate(chunks)[-12*48000:],-1,1)*32767).astype('<i2')
        wav_tmp = out.with_suffix('.wav.tmp')
        with wave.open(str(wav_tmp), 'wb') as wav:
            wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(48000)
            wav.writeframes(pcm.tobytes())
        try:
            wav_tmp.replace(out)
        except PermissionError:
            continue  # An MP4 worker is briefly reading the previous snapshot.
        status = {'frames':total, 'end_time':time.time(), 'device':speaker.name, 'loopback':True}
        tmp = out.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(status))
        tmp.replace(out.with_suffix('.json'))
