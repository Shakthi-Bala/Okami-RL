"""Optional WASAPI system-output loopback worker; no microphone capture."""
import collections
import json
from pathlib import Path
import sys
import time
import wave

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.deps'))
import pyaudiowpatch as pyaudio

out,stop=Path(sys.argv[1]),Path(sys.argv[2])
out.parent.mkdir(parents=True,exist_ok=True)
chunks=collections.deque()
buffered=0
last_write=0
total=0
with pyaudio.PyAudio() as engine:
    device=engine.get_default_wasapi_loopback()
    if not device.get('isLoopbackDevice'):
        raise SystemExit('Refusing a non-loopback device')
    rate=int(device['defaultSampleRate'])
    channels=min(2,int(device['maxInputChannels']))
    print(f"System output loopback: {device['name']}; {rate} Hz, {channels} channels",flush=True)
    with engine.open(format=pyaudio.paInt16,channels=channels,rate=rate,input=True,
                     input_device_index=device['index'],frames_per_buffer=1024) as stream:
        while not stop.exists():
            data=stream.read(1024,exception_on_overflow=False)
            chunks.append(data)
            buffered+=len(data)
            total+=len(data)//(2*channels)
            capacity=12*rate*channels*2
            while len(chunks)>1 and buffered-len(chunks[0])>=capacity:
                buffered-=len(chunks.popleft())
            if time.monotonic()-last_write<1:
                continue
            last_write=time.monotonic()
            temporary=out.with_suffix('.wav.tmp')
            with wave.open(str(temporary),'wb') as wav:
                wav.setnchannels(channels);wav.setsampwidth(2);wav.setframerate(rate)
                wav.writeframes(b''.join(chunks)[-capacity:])
            try:
                temporary.replace(out)
            except PermissionError:
                continue
            status=dict(frames=total,end_time=time.time(),device=device['name'],loopback=True,
                        backend='PyAudioWPatch',rate=rate,channels=channels)
            temporary=out.with_suffix('.json.tmp')
            temporary.write_text(json.dumps(status))
            temporary.replace(out.with_suffix('.json'))
