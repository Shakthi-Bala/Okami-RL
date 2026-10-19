"""Optional separate-process audio, avoiding DirectX/COM mixing in video capture."""
import json
import subprocess
import sys
import time
import wave
from pathlib import Path

class LoopbackAudio:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder/f"system_audio_{time.time_ns()}.wav"
        self.stop = self.path.with_suffix('.stop')
        self.log = self.path.with_suffix('.log').open('w')
        script = Path(__file__).resolve().parents[2]/'scripts/capture_audio.py'
        self.process = subprocess.Popen([sys.executable,'-u',str(script),str(self.path),str(self.stop)],
                                        stdout=self.log, stderr=subprocess.STDOUT,
                                        creationflags=subprocess.CREATE_NO_WINDOW)

    def snapshot(self, destination, seconds):
        try:
            status = json.loads(self.path.with_suffix('.json').read_text())
            if not status['loopback'] or time.time()-status['end_time'] > 3:
                return None
            with wave.open(str(self.path),'rb') as source:
                count = min(source.getnframes(), int(seconds*source.getframerate()))
                source.setpos(source.getnframes()-count)
                frames = source.readframes(count)
                with wave.open(str(destination),'wb') as target:
                    target.setparams(source.getparams())
                    target.writeframes(frames)
            return Path(destination)
        except (OSError, ValueError, KeyError, wave.Error, json.JSONDecodeError):
            return None

    def close(self):
        self.stop.touch()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=3)
        self.log.close()
